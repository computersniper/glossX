"""Language-independent answer correctness for QA items.

Token F1 compares words with the English gold answers, so a correct answer
written in another language scores near zero. This module asks one judge
model, with one prompt, whether each QA answer means the same as any of the
gold answers. It is applied to every system's QA rows in the same way, and
token F1 stays in the results as a secondary metric.

    # through an OpenAI-compatible API (the key only in the environment):
    export JUDGE_API_KEY=...  JUDGE_BASE_URL=https://.../v1
    python -m glossx_eval.answer_judge runs/frozen-v1/*/results-*.jsonl \\
        --tasks data/frozen-v1/frozen-v1.jsonl --api-model <model> --execute
    # or through a CLI agent:
    python -m glossx_eval.answer_judge ... --judge-cmd "claude -p {prompt} --model claude-opus-5-5" --execute
    # blind sample for the human check:
    python -m glossx_eval.answer_judge runs/frozen-v1/*/results-*.jsonl --tasks ... --sample 30 --out audit.csv

Labels: CORRECT (1.0), PARTIAL (0.5), INCORRECT (0.0), stored as
``scores.answer_correct`` and ``scores.answer_judge``. Verdicts are cached in
``answer-judge-cache.jsonl`` next to each results file so reruns are free.
``--sample N`` exports a blind CSV for a human check of the judge.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .judge import command_judge
from .tasks import load_tasks

LABELS = {"CORRECT": 1.0, "PARTIAL": 0.5, "INCORRECT": 0.0}
BATCH = 4
MAX_ANSWER_CHARS = 1500

PROMPT = (
    "You grade answers to questions about research papers. For each item, compare the ANSWER with "
    "the GOLD answers (any one of them may be matched). The answer may be in any language, including "
    "Chinese; judge meaning, not wording or language. CORRECT: the answer's final conclusion states "
    "the same fact, number, term or yes/no as a gold answer (equivalent units, synonyms and extra "
    "explanation are fine). PARTIAL: it gets part of a multi-part gold answer right, or is right but "
    "adds a conflicting alternative. INCORRECT: wrong, missing, or says it cannot be answered when "
    "the gold gives an answer. If a gold answer is 'Unanswerable', an answer that says the question "
    "cannot be answered from the paper is CORRECT. Do not use your own knowledge of the papers. "
    'Reply with one JSON object and nothing else: {"verdicts": [{"i": 0, "label": "CORRECT"}]}\n\nITEMS:\n'
)


def _key(question: str, golds: list[str], answer: str) -> str:
    return hashlib.sha256(json.dumps([question, golds, answer], ensure_ascii=False).encode()).hexdigest()[:24]


def _item(i: int, question: str, golds: list[str], answer: str) -> str:
    return json.dumps({"i": i, "question": question[-1200:], "gold": golds[:6],
                       "answer": answer[:MAX_ANSWER_CHARS]}, ensure_ascii=False)


def _verdicts(text: str, n: int) -> dict[int, str]:
    obj: dict = {}
    decoder = json.JSONDecoder()
    for start in reversed([i for i, ch in enumerate(text or "") if ch == "{"]):
        try:
            cand, _ = decoder.raw_decode(text[start:])
        except ValueError:
            continue
        if isinstance(cand, dict) and isinstance(cand.get("verdicts"), list):
            obj = cand
            break
    out = {}
    for v in obj.get("verdicts") or []:
        try:
            i, label = int(v.get("i")), str(v.get("label") or "").upper()
        except (TypeError, ValueError, AttributeError):
            continue
        if 0 <= i < n and label in LABELS:
            out[i] = label
    return out


def judge_rows(paths: list[Path], tasks: dict, judge, workers: int = 8) -> dict[str, int]:
    files = []
    todo: dict[str, tuple[str, list[str], str]] = {}
    for path in paths:
        rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
        cache_path = path.with_name("answer-judge-cache.jsonl")
        cache = {}
        if cache_path.exists():
            for line in cache_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    c = json.loads(line)
                    cache[c["key"]] = c["label"]
        files.append((path, rows, cache_path, cache))
        for r in rows:
            t = tasks.get(r.get("task"))
            if t is None or t.kind != "qa" or not t.gold.get("answers"):
                continue
            if not (r.get("scores") or {}).get("execution_ok", True):
                continue
            answer = str((r.get("output") or {}).get("answer") or "")
            k = _key(t.question, list(t.gold["answers"]), answer)
            if k not in cache:
                todo[k] = (t.question, [str(g) for g in t.gold["answers"]], answer)
    keys = list(todo)
    batches = [keys[i:i + BATCH] for i in range(0, len(keys), BATCH)]
    results: dict[str, str] = {}

    def run(batch: list[str]) -> dict[str, str]:
        body = "\n".join(_item(i, *todo[k]) for i, k in enumerate(batch))
        for _ in range(2):
            got = _verdicts(judge(PROMPT + body), len(batch))
            if len(got) == len(batch):
                break
        return {batch[i]: label for i, label in got.items()}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for part in pool.map(run, batches):
            results.update(part)
    stats = {"judged_now": len(results), "unjudged": len(keys) - len(results), "rows": 0}
    for path, rows, cache_path, cache in files:
        cache.update({k: v for k, v in results.items()})
        for r in rows:
            t = tasks.get(r.get("task"))
            if t is None or t.kind != "qa" or not t.gold.get("answers"):
                continue
            s = r.setdefault("scores", {})
            if not s.get("execution_ok", True):
                s["answer_correct"], s["answer_judge"] = 0.0, "FAILED_RUN"
                continue
            answer = str((r.get("output") or {}).get("answer") or "")
            label = cache.get(_key(t.question, list(t.gold["answers"]), answer))
            if label:
                s["answer_correct"], s["answer_judge"] = LABELS[label], label
                stats["rows"] += 1
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        cache_path.write_text("".join(json.dumps({"key": k, "label": v}) + "\n" for k, v in sorted(cache.items())),
                              encoding="utf-8")
    return stats


def sample(paths: list[Path], tasks: dict, n: int, out: Path, seed: int = 0) -> int:
    items = []
    for path in paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line) if line.strip() else None
            if not r or "answer_judge" not in (r.get("scores") or {}) or r["scores"]["answer_judge"] == "FAILED_RUN":
                continue
            t = tasks[r["task"]]
            items.append({"id": hashlib.sha256(f"{path}{r['task']}{r['system']}{r['repeat']}".encode()).hexdigest()[:10],
                          "question": t.question, "gold": " | ".join(map(str, t.gold["answers"])),
                          "answer": str(r["output"]["answer"])[:MAX_ANSWER_CHARS],
                          "judge_label": r["scores"]["answer_judge"]})
    random.Random(seed).shuffle(items)
    items = items[:n]
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["id", "question", "gold", "answer", "human_label"])
        w.writeheader()
        for it in items:
            w.writerow({k: it[k] for k in ("id", "question", "gold", "answer")} | {"human_label": ""})
    out.with_suffix(".key.json").write_text(json.dumps({it["id"]: it["judge_label"] for it in items}, indent=1))
    return len(items)


def api_judge(model: str, base_url: str, api_key: str, timeout_s: float = 300.0):
    """A judge backed by any OpenAI-compatible chat completions endpoint (temperature 0)."""
    import urllib.request

    url = base_url.rstrip("/") + "/chat/completions"

    def call(prompt: str) -> str:
        body = {"model": model, "temperature": 0,
                "messages": [{"role": "user", "content": prompt}]}
        for attempt in range(3):
            req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                         headers={"Content-Type": "application/json",
                                                  "Authorization": f"Bearer {api_key}"})
            try:
                with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                    data = json.loads(resp.read().decode())
                return str(data["choices"][0]["message"]["content"] or "")
            except Exception:  # retried; an unparsable or failed reply leaves the batch unjudged
                if attempt == 2:
                    return ""
                import time
                time.sleep(2 * (attempt + 1))
        return ""

    return call


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="glossx_eval.answer_judge")
    ap.add_argument("results", nargs="*")
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--judge-cmd", default="claude -p {prompt} --model claude-opus-5-5",
                    help="CLI judge; ignored when --api-model is given")
    ap.add_argument("--api-model", default=os.environ.get("JUDGE_MODEL"),
                    help="judge through an OpenAI-compatible API instead of a CLI")
    ap.add_argument("--api-base", default=os.environ.get("JUDGE_BASE_URL", "https://api.openai.com/v1"))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--sample", type=int, default=0, help="export N blind items for a human check instead")
    ap.add_argument("--out", default="answer-judge-audit.csv")
    args = ap.parse_args(argv)
    tasks = {t.id: t for t in load_tasks(args.tasks)}
    paths = [Path(p) for p in args.results]
    if args.sample:
        print(sample(paths, tasks, args.sample, Path(args.out)), "items written to", args.out)
        return 0
    if not args.execute:
        print("dry run: pass --execute to call the judge")
        return 0
    if args.api_model:
        key = os.environ.get("JUDGE_API_KEY")
        if not key:
            raise SystemExit("set JUDGE_API_KEY (never pass keys on the command line or commit them)")
        judge = api_judge(args.api_model, args.api_base, key)
    else:
        judge = command_judge(args.judge_cmd)
    print(json.dumps(judge_rows(paths, tasks, judge, args.workers)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
