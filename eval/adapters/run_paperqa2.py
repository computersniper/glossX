"""Run PaperQA2 (upstream ToolSelector) on frozen-v1 tasks in glossx_eval.run JSONL format.

Uses the exact frozen prompt from ``glossx_eval.systems.task_prompt`` (protocol
``answer-fields-v2``), parses outputs via ``glossx_eval.systems.output_from_text``,
and scores every row with ``glossx_eval.run.score``. Gold annotations are never
passed to the agent, index, or workspace.

Example:
  paperqa-env/bin/python eval/adapters/run_paperqa2.py \
    --tasks eval/data/frozen-v1/frozen-v1.jsonl \
    --out eval/runs/frozen-v1/gpt-6.2-sol \
    --base-url "http://127.0.0.1:11548/paperqa2/{run_key}/v1" \
    --model gpt-6.2-sol --timeout 900 --jobs 3 --variance-20 --resume
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import shutil
import sys
import tempfile
import time
import traceback
import urllib.request
from dataclasses import asdict
from pathlib import Path
from typing import Any

# Ensure eval/ is importable regardless of working directory
EVAL_DIR = Path(__file__).resolve().parents[1]
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

from glossx_eval.run import pdf_text_reader, score  # noqa: E402
from glossx_eval.systems import OUTPUT_PROTOCOL, Output, output_from_text, task_prompt  # noqa: E402
from glossx_eval.tasks import Task, load_tasks, sample  # noqa: E402


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    tmp.replace(path)


def make_paper_text(task_dir: Path):
    """Use PyMuPDF via glossx_eval.run.pdf_text_reader when available, else pypdf."""
    try:
        import fitz  # noqa: F401
        return pdf_text_reader(task_dir)
    except ImportError:
        from pypdf import PdfReader

        cache: dict[str, list[str]] = {}

        def pages(paper: str) -> list[str]:
            if paper not in cache:
                path = task_dir / paper
                if path.suffix.lower() == ".pdf" and path.exists():
                    reader = PdfReader(str(path))
                    cache[paper] = [(p.extract_text() or "") for p in reader.pages]
                else:
                    cache[paper] = [path.read_text(encoding="utf-8", errors="replace")] if path.exists() else []
            return cache[paper]

        def paper_text(paper: str, page: int | None) -> str:
            ps = pages(paper)
            if page is None:
                return "\n".join(ps)
            return ps[page - 1] if 1 <= page <= len(ps) else ""

        return paper_text


def serialize(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, list):
        return [serialize(v) for v in value]
    return value


def fetch_bridge_usage(base_url_template: str, run_key: str) -> dict[str, int] | None:
    """Query optional /usage/{system}/{run_key} on model_bridge for exact token counts."""
    try:
        root = base_url_template.split("/paperqa2/")[0].rstrip("/")
        with urllib.request.urlopen(f"{root}/usage/paperqa2/{run_key}", timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def reset_bridge_usage(base_url_template: str, run_key: str) -> None:
    try:
        root = base_url_template.split("/paperqa2/")[0].rstrip("/")
        req = urllib.request.Request(f"{root}/usage/paperqa2/{run_key}", method="DELETE")
        urllib.request.urlopen(req, timeout=5).read()
    except Exception:
        pass


def settings_for(args: argparse.Namespace, work: Path, run_key: str):
    import litellm
    from aviary.core import ToolSelector
    from paperqa import Settings

    class CompatibleSettings(Settings):
        """Retain upstream ToolSelector routing when LMI omits get_router()."""

        def make_aviary_tool_selector(self, agent_type):
            llm = self.get_agent_llm()
            if hasattr(llm, "get_router") or agent_type != "ToolSelector":
                return super().make_aviary_tool_selector(agent_type)
            router = litellm.Router(**self.agent.agent_llm_config)
            return ToolSelector(
                model_name=self.agent.agent_llm,
                acompletion=router.acompletion,
                **(self.agent.agent_config or {}),
            )

    model = args.model if "/" in args.model else f"openai/{args.model}"
    api_base = args.base_url.format(run_key=run_key, task_id=run_key).rstrip("/")
    route = {
        "model_list": [
            {
                "model_name": model,
                "litellm_params": {
                    "model": model,
                    "api_base": api_base,
                    "api_key": os.environ.get("PQA_MODEL_API_KEY", "local-benchmark"),
                    "timeout": min(args.timeout, 420),
                    "num_retries": 0,
                },
            }
        ],
        "num_retries": 0,
    }
    return CompatibleSettings(
        llm=model,
        llm_config=route,
        summary_llm=model,
        summary_llm_config=route,
        embedding="sparse",
        temperature=0,
        parsing={
            "use_doc_details": False,
            "multimodal": False,
            "reader_config": {"chunk_chars": 3600, "overlap": 200},
        },
        agent={
            "agent_llm": model,
            "agent_llm_config": route,
            "agent_type": "ToolSelector",
            "agent_evidence_n": args.agent_evidence_n,
            "max_timesteps": args.max_steps,
            "timeout": args.timeout,
            "rebuild_index": False,
            "index": {
                "name": "task-pdfs",
                "paper_directory": str(work / "papers"),
                "index_directory": str(work / "indexes"),
                "recurse_subdirectories": False,
                "concurrency": 1,
            },
        },
        answer={"max_concurrent_requests": args.evidence_concurrency},
    )


async def make_index(settings, papers: Path) -> dict[str, int]:
    from paperqa import Docs
    from paperqa.agents.search import SearchIndex

    index = SearchIndex(
        fields=[*SearchIndex.REQUIRED_FIELDS, "title", "year"],
        index_name=settings.agent.index.name,
        index_directory=settings.agent.index.index_directory,
    )
    counts: dict[str, int] = {}
    for file in sorted(papers.glob("*.pdf")):
        docs = Docs()
        await docs.aadd(
            file,
            citation=file.name,
            docname=file.stem,
            file_location=file.name,
            settings=settings,
        )
        if len(docs.docs) != 1 or not docs.texts:
            raise ValueError(f"Failed to index {file.name}")
        await index.add_document(
            {
                "file_location": file.name,
                "title": file.name,
                "year": "Unknown year",
                "body": "".join(text.text for text in docs.texts),
            },
            document=docs,
        )
        counts[file.name] = len(docs.texts)
    await index.save_index()
    return counts


async def run_one(task: Task, rep: int, args: argparse.Namespace, paper_text) -> dict[str, Any]:
    from paperqa.agents.main import agent_query

    run_key = f"{task.id}-r{rep}"
    trace_dir = args.out / "work" / "paperqa2" / run_key
    row_file = trace_dir / "row.json"
    if args.resume and row_file.exists():
        return json.loads(row_file.read_text(encoding="utf-8"))

    trace_dir.mkdir(parents=True, exist_ok=True)
    reset_bridge_usage(args.base_url, run_key)

    # Stage PDFs in an isolated temp directory (cleaned up after run so no duplicate PDFs remain in repo)
    tmp_work = Path(tempfile.mkdtemp(prefix=f"pqa-{run_key}-"))
    papers_dir = tmp_work / "papers"
    papers_dir.mkdir(parents=True, exist_ok=True)
    try:
        for rel in task.papers:
            src = (args.tasks.parent / rel).resolve()
            shutil.copy2(src, papers_dir / src.name)

        # Strip gold strictly before building prompt
        public_task = Task(
            id=task.id, suite=task.suite, kind=task.kind, question=task.question, papers=list(task.papers)
        )
        prompt = task_prompt(public_task)
        (trace_dir / "prompt.txt").write_text(prompt, encoding="utf-8")

        settings = settings_for(args, tmp_work, run_key)
        trajectory: list[dict[str, Any]] = []

        async def on_action(action, state):
            trajectory.append({"type": "agent_action", "at": time.time(), "action": serialize(action)})

        async def on_step(messages, reward, done, truncated):
            trajectory.append(
                {
                    "type": "tool_response",
                    "at": time.time(),
                    "reward": reward,
                    "done": done,
                    "truncated": truncated,
                }
            )

        out = Output()
        indexing_s = 0.0
        t_idx = time.monotonic()
        try:
            counts = await asyncio.wait_for(make_index(settings, papers_dir), timeout=args.timeout)
            indexing_s = time.monotonic() - t_idx
            t_start = time.monotonic()
            try:
                result = await asyncio.wait_for(
                    agent_query(
                        prompt,
                        settings,
                        agent_type="ToolSelector",
                        on_agent_action_callback=on_action,
                        on_env_step_callback=on_step,
                    ),
                    timeout=args.timeout,
                )
            finally:
                latency_s = time.monotonic() - t_start

            raw_text = (result.session.answer or "").strip() or (result.session.raw_answer or "").strip()
            (trace_dir / "stdout.txt").write_text(raw_text, encoding="utf-8")
            out = output_from_text(raw_text)
            if not out.raw.get("format_ok") and (result.session.raw_answer or "").strip():
                alt = output_from_text(result.session.raw_answer)
                if alt.raw.get("format_ok"):
                    out = alt

            out.latency_s = latency_s
            out.tool_calls = sum(
                len(ev.get("action", {}).get("tool_calls", []))
                for ev in trajectory
                if ev["type"] == "agent_action"
            )
            # Token counts: prefer PaperQA2's native token_counts, fallback to bridge usage
            tok_in = tok_out = 0
            for pair in (result.session.token_counts or {}).values():
                if isinstance(pair, (list, tuple)) and len(pair) >= 2:
                    tok_in += int(pair[0] or 0)
                    tok_out += int(pair[1] or 0)
            if tok_in == 0 and tok_out == 0:
                bu = fetch_bridge_usage(args.base_url, run_key)
                if bu:
                    tok_in, tok_out = bu["tokens_in"], bu["tokens_out"]
            out.tokens_in = tok_in or None
            out.tokens_out = tok_out or None
            out.raw["native_status"] = str(result.status)
            out.raw["indexing_s"] = round(indexing_s, 3)
            out.raw["indexed_chunks"] = counts
            if str(result.status).lower() == "fail":
                out.error = "native agent status fail"
        except (asyncio.TimeoutError, TimeoutError):
            out = Output(error=f"timeout after {args.timeout:g}s", latency_s=args.timeout)
        except Exception as exc:
            out = Output(error=f"{type(exc).__name__}: {exc}", latency_s=time.monotonic() - t_idx)
            (trace_dir / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")

        atomic_json(trace_dir / "trajectory.json", trajectory)
        row = {
            "protocol": OUTPUT_PROTOCOL,
            "task": task.id,
            "suite": task.suite,
            "kind": task.kind,
            "system": "paperqa2",
            "model": args.model,
            "repeat": rep,
            "output": asdict(out),
            "scores": score(task, out, paper_text),
        }
        atomic_json(row_file, row)
        print(
            json.dumps(
                {
                    "system": "paperqa2",
                    "task": task.id,
                    "repeat": rep,
                    "ok": row["scores"]["execution_ok"],
                    "error": out.error,
                    "latency_s": round(out.latency_s, 2),
                    "tokens": (out.tokens_in or 0) + (out.tokens_out or 0),
                    "cites": len(out.citations),
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
        return row
    finally:
        shutil.rmtree(tmp_work, ignore_errors=True)


async def main(args: argparse.Namespace) -> None:
    tasks = load_tasks(args.tasks)
    if args.ids:
        wanted = set(args.ids.split(","))
        tasks = [t for t in tasks if t.id in wanted]
        if len(tasks) != len(wanted):
            raise ValueError(f"Unknown task ids: {wanted - {t.id for t in tasks}}")
    if args.limit:
        tasks = tasks[: args.limit]

    schedule: list[tuple[Task, int]] = [(t, r) for r in range(args.repeats) for t in tasks]
    if args.variance_20:
        var_tasks = sample(load_tasks(args.tasks), 20, seed=0)
        for rep in (1, 2):
            for t in var_tasks:
                if (t.id, rep) not in {(x.id, r) for x, r in schedule}:
                    schedule.append((t, rep))

    args.out.mkdir(parents=True, exist_ok=True)
    paper_text = make_paper_text(args.tasks.parent)
    sem = asyncio.Semaphore(args.jobs)

    async def guarded(t: Task, r: int) -> dict[str, Any]:
        async with sem:
            return await run_one(t, r, args, paper_text)

    rows = await asyncio.gather(*(guarded(t, r) for t, r in schedule))
    out_jsonl = args.out / args.out_name
    out_jsonl.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    ok_n = sum(1 for r in rows if r["scores"].get("execution_ok"))
    print(f"COMPLETE: wrote {len(rows)} rows ({ok_n}/{len(rows)} ok) to {out_jsonl}", flush=True)


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tasks", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--out-name", default="results-paperqa2.jsonl")
    ap.add_argument("--base-url", required=True, help="OpenAI-compatible base URL template with {run_key}")
    ap.add_argument("--model", default="gpt-6.2-sol")
    ap.add_argument("--timeout", type=float, default=900.0)
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--variance-20", action="store_true", help="Also run repeat=1,2 on seed-0 20-item subset")
    ap.add_argument("--ids", default="", help="Comma-separated task IDs")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--max-steps", type=int, default=10)
    ap.add_argument("--evidence-concurrency", type=int, default=2)
    ap.add_argument("--agent-evidence-n", type=int, default=5)
    ap.add_argument("--resume", action="store_true")
    return ap.parse_args()


if __name__ == "__main__":
    os.environ.setdefault("PQA_INDEX_DONT_CACHE_INDEXES", "1")
    os.environ.setdefault("NO_PROXY", "127.0.0.1,localhost")
    os.environ.setdefault("no_proxy", "127.0.0.1,localhost")
    logging.basicConfig(level=logging.WARNING)
    args = parse_args()
    args.tasks = args.tasks.resolve()
    args.out = args.out.resolve()
    asyncio.run(main(args))
