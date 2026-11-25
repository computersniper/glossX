"""Run GPT Researcher (local documents only) on frozen-v1 tasks in glossx_eval.run JSONL format.

Uses the exact frozen prompt from ``glossx_eval.systems.task_prompt`` (protocol
``answer-fields-v2``), blocks all web search/scraping (local LangChainDocuments
only), parses outputs via ``glossx_eval.systems.output_from_text``, and scores
every row with ``glossx_eval.run.score``.

Each (task, repeat) executes in an isolated subprocess worker so ``OPENAI_BASE_URL``
remains strictly scoped per run under concurrency.

Example:
  gptr-env/bin/python eval/adapters/run_gpt_researcher.py \
    --tasks eval/data/frozen-v1/frozen-v1.jsonl \
    --out eval/runs/frozen-v1/gpt-6.2-sol \
    --base-url "http://127.0.0.1:11548/gpt-researcher/{run_key}/v1" \
    --model gpt-6.2-sol --timeout 900 --jobs 3 --variance-20 --resume
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import sys
import tempfile
import time
import traceback
import types
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import asdict
from pathlib import Path
from typing import Any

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


def fetch_bridge_usage(base_url_template: str, run_key: str) -> dict[str, int] | None:
    try:
        root = base_url_template.split("/gpt-researcher/")[0].rstrip("/")
        with urllib.request.urlopen(f"{root}/usage/gpt-researcher/{run_key}", timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def reset_bridge_usage(base_url_template: str, run_key: str) -> None:
    try:
        root = base_url_template.split("/gpt-researcher/")[0].rstrip("/")
        req = urllib.request.Request(f"{root}/usage/gpt-researcher/{run_key}", method="DELETE")
        urllib.request.urlopen(req, timeout=5).read()
    except Exception:
        pass


def setup_gptr_env(base_url: str, model: str, max_iterations: int) -> None:
    os.environ.update(
        {
            "OPENAI_BASE_URL": base_url.rstrip("/"),
            "OPENAI_API_KEY": os.environ.get("BENCHMARK_MODEL_API_KEY", "local-benchmark"),
            "NO_PROXY": "127.0.0.1,localhost",
            "no_proxy": "127.0.0.1,localhost",
            "FAST_LLM": f"openai:{model}",
            "SMART_LLM": f"openai:{model}",
            "STRATEGIC_LLM": f"openai:{model}",
            "CONTEXT_FILTER": "keyword",
            "CURATE_SOURCES": "False",
            "TEMPERATURE": "0",
            "REPORT_SOURCE": "langchain_documents",
            "MAX_ITERATIONS": str(max_iterations),
            "IMAGE_GENERATION_ENABLED": "False",
            "MCP_STRATEGY": "disabled",
            "LANGUAGE": "english",
            "VERBOSE": "False",
            "LLM_KWARGS": json.dumps({"temperature": 0}),
        }
    )


async def run_worker(task: Task, rep: int, args: argparse.Namespace) -> dict[str, Any]:
    run_key = f"{task.id}-r{rep}"
    trace_dir = args.out / "work" / "gpt-researcher" / run_key
    row_file = trace_dir / "row.json"
    trace_dir.mkdir(parents=True, exist_ok=True)

    base_url = args.base_url.format(run_key=run_key, task_id=run_key).rstrip("/")
    setup_gptr_env(base_url, args.model, args.max_iterations)
    reset_bridge_usage(args.base_url, run_key)

    import fitz
    from gpt_researcher import GPTResearcher
    from gpt_researcher.utils.enum import ReportSource
    from langchain_core.documents import Document

    public_task = Task(
        id=task.id, suite=task.suite, kind=task.kind, question=task.question, papers=list(task.papers)
    )
    prompt = task_prompt(public_task)
    (trace_dir / "prompt.txt").write_text(prompt, encoding="utf-8")

    tmp_work = Path(tempfile.mkdtemp(prefix=f"gptr-{run_key}-"))
    try:
        t_idx = time.monotonic()
        documents = []
        source_metadata = []
        for rel in task.papers:
            src = (args.tasks.parent / rel).resolve()
            copied = tmp_work / src.name
            shutil.copy2(src, copied)
            with fitz.open(copied) as pdf:
                for page_no, page in enumerate(pdf, 1):
                    identifier = f"{src.name}#page={page_no}"
                    documents.append(
                        Document(
                            page_content=page.get_text(),
                            metadata={"title": identifier, "source": src.name, "page": page_no},
                        )
                    )
            source_metadata.append(
                {
                    "title": src.name,
                    "href": src.name,
                    "body": f"Local benchmark paper supplied for this task: {src.name}",
                }
            )
        indexing_s = time.monotonic() - t_idx

        events: list[dict[str, Any]] = []

        def observe(event, **fields):
            events.append({"event": event, **fields})

        researcher = GPTResearcher(
            query=prompt,
            report_type="research_report",
            report_source=ReportSource.LangChainDocuments.value,
            documents=documents,
            verbose=False,
            research_observer=observe,
            mcp_strategy="disabled",
        )

        # Enforce strictly local documents: never touch external web search or scraping
        async def local_initial_results(_conductor, query, query_domains=None):
            return list(source_metadata)

        async def forbid_web(_conductor, *unused, **unused_kw):
            raise RuntimeError("web search is outside this fixed-material benchmark")

        researcher.research_conductor._get_initial_search_results = types.MethodType(
            local_initial_results, researcher.research_conductor
        )
        researcher.research_conductor._scrape_data_by_urls = types.MethodType(
            forbid_web, researcher.research_conductor
        )

        t_start = time.monotonic()
        report = ""
        error = None
        phase = "conduct_research"
        log_path = trace_dir / "worker.log"
        with log_path.open("w", encoding="utf-8") as log_fh, redirect_stdout(log_fh), redirect_stderr(log_fh):
            try:
                async with asyncio.timeout(args.timeout):
                    await researcher.conduct_research()
                    phase = "write_report"
                    report = await researcher.write_report(custom_prompt=prompt)
                    phase = "complete"
            except (asyncio.TimeoutError, TimeoutError):
                error = f"timeout after {args.timeout:g}s"
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                (trace_dir / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        latency_s = time.monotonic() - t_start

        (trace_dir / "stdout.txt").write_text(report or "", encoding="utf-8")
        atomic_json(trace_dir / "events.json", events)

        out = output_from_text(report or "")
        out.latency_s = latency_s
        if error:
            out.error = error
        bu = fetch_bridge_usage(args.base_url, run_key)
        if bu:
            out.tokens_in = bu["tokens_in"] or None
            out.tokens_out = bu["tokens_out"] or None
            out.tool_calls = bu["calls"] or None
        out.raw["phase"] = phase
        out.raw["indexing_s"] = round(indexing_s, 3)

        paper_text = pdf_text_reader(args.tasks.parent)
        row = {
            "protocol": OUTPUT_PROTOCOL,
            "task": task.id,
            "suite": task.suite,
            "kind": task.kind,
            "system": "gpt-researcher",
            "model": args.model,
            "repeat": rep,
            "output": asdict(out),
            "scores": score(task, out, paper_text),
        }
        atomic_json(row_file, row)
        return row
    finally:
        shutil.rmtree(tmp_work, ignore_errors=True)


async def run_supervisor(args: argparse.Namespace) -> None:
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
    paper_text = pdf_text_reader(args.tasks.parent)
    sem = asyncio.Semaphore(args.jobs)
    done = 0

    async def dispatch(task: Task, rep: int) -> dict[str, Any]:
        nonlocal done
        run_key = f"{task.id}-r{rep}"
        trace_dir = args.out / "work" / "gpt-researcher" / run_key
        row_file = trace_dir / "row.json"
        async with sem:
            if not (args.resume and row_file.exists()):
                cmd = [
                    sys.executable,
                    "-B",
                    __file__,
                    "--worker",
                    task.id,
                    "--worker-repeat",
                    str(rep),
                    "--tasks",
                    str(args.tasks),
                    "--out",
                    str(args.out),
                    "--base-url",
                    args.base_url,
                    "--model",
                    args.model,
                    "--timeout",
                    str(args.timeout),
                    "--max-iterations",
                    str(args.max_iterations),
                ]
                t0 = time.monotonic()
                proc = await asyncio.create_subprocess_exec(*cmd)
                try:
                    await asyncio.wait_for(proc.wait(), timeout=args.timeout + 60.0)
                except (asyncio.TimeoutError, TimeoutError):
                    proc.kill()
                    await proc.wait()
                if not row_file.exists():
                    out = Output(
                        error=f"timeout/crash: worker exited {proc.returncode}",
                        latency_s=time.monotonic() - t0,
                    )
                    row = {
                        "protocol": OUTPUT_PROTOCOL,
                        "task": task.id,
                        "suite": task.suite,
                        "kind": task.kind,
                        "system": "gpt-researcher",
                        "model": args.model,
                        "repeat": rep,
                        "output": asdict(out),
                        "scores": score(task, out, paper_text),
                    }
                    atomic_json(row_file, row)
            row = json.loads(row_file.read_text(encoding="utf-8"))
            done += 1
            out_d = row["output"]
            print(
                json.dumps(
                    {
                        "progress": f"{done}/{len(schedule)}",
                        "system": "gpt-researcher",
                        "task": task.id,
                        "repeat": rep,
                        "ok": row["scores"]["execution_ok"],
                        "error": out_d.get("error"),
                        "latency_s": round(float(out_d.get("latency_s") or 0), 2),
                        "tokens": (out_d.get("tokens_in") or 0) + (out_d.get("tokens_out") or 0),
                        "cites": len(out_d.get("citations") or []),
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
            return row

    rows = await asyncio.gather(*(dispatch(t, r) for t, r in schedule))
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
    ap.add_argument("--out-name", default="results-gpt-researcher.jsonl")
    ap.add_argument("--base-url", required=True, help="OpenAI-compatible base URL template with {run_key}")
    ap.add_argument("--model", default="gpt-6.2-sol")
    ap.add_argument("--timeout", type=float, default=900.0)
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--variance-20", action="store_true", help="Also run repeat=1,2 on seed-0 20-item subset")
    ap.add_argument("--ids", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--max-iterations", type=int, default=3)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--worker", default="", help="Internal: execute one task ID in this subprocess")
    ap.add_argument("--worker-repeat", type=int, default=0)
    return ap.parse_args()


if __name__ == "__main__":
    args = parse_args()
    args.tasks = args.tasks.resolve()
    args.out = args.out.resolve()
    if args.worker:
        t = next(x for x in load_tasks(args.tasks) if x.id == args.worker)
        asyncio.run(run_worker(t, args.worker_repeat, args))
    else:
        asyncio.run(run_supervisor(args))
