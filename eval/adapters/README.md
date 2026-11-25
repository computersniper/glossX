# External Research-Agent Adapters (`frozen-v1`)

Adapters for running **PaperQA2** (`system="paperqa2"`) and **GPT Researcher** (`system="gpt-researcher"`, local documents only) on `eval/data/frozen-v1/frozen-v1.jsonl` under the exact unified protocol (`eval/UNIFIED_PROTOCOL.md`, frozen code `99ded17`, `protocol="answer-fields-v2"`).

## Design Guarantees

1. **Identical prompt & parsing**: Both adapters construct prompts exclusively via `glossx_eval.systems.task_prompt(task)` with `gold` stripped, parse final outputs via `glossx_eval.systems.output_from_text`, and score every row with `glossx_eval.run.score`.
2. **Same base model & transport**: Both route all model calls through `model_bridge.py` (`BRIDGE_MODEL=gpt-6.2-sol`, `BRIDGE_EFFORT=medium`, max 2 retries on transient 429/5xx/timeouts).
3. **Strict local-document scope**: PaperQA2 indexes only the per-task PDFs in an isolated temporary directory; GPT Researcher uses `ReportSource.LangChainDocuments` with `_get_initial_search_results` and `_scrape_data_by_urls` overridden to block all external web access.
4. **JSONL schema parity**: Emits `results-paperqa2.jsonl` and `results-gpt-researcher.jsonl` matching `glossx_eval.run` (including `tokens_in`, `tokens_out`, `tool_calls`, `latency_s`, `repeat`, and `scores`) so `glossx_eval.report` and `glossx_eval.analysis` consume them directly.

## Usage

1. Start the local bridge (from repo root, with `backend/` and `eval/adapters/` on `PYTHONPATH`):
   ```bash
   BRIDGE_MODEL=gpt-6.2-sol BRIDGE_EFFORT=medium \
   PYTHONPATH=backend:eval/adapters \
   uvicorn model_bridge:app --host 127.0.0.1 --port 11548
   ```
2. Run PaperQA2 (using an environment with `paper-qa==2026.8.12` and `pymupdf`):
   ```bash
   python -B eval/adapters/run_paperqa2.py \
     --tasks eval/data/frozen-v1/frozen-v1.jsonl \
     --out eval/runs/frozen-v1/gpt-6.2-sol \
     --base-url "http://127.0.0.1:11548/paperqa2/{run_key}/v1" \
     --model gpt-6.2-sol --timeout 900 --jobs 3 --variance-20 --resume
   ```
3. Run GPT Researcher (using an environment with `gpt-researcher==0.17.0` and `pymupdf`):
   ```bash
   python -B eval/adapters/run_gpt_researcher.py \
     --tasks eval/data/frozen-v1/frozen-v1.jsonl \
     --out eval/runs/frozen-v1/gpt-6.2-sol \
     --base-url "http://127.0.0.1:11548/gpt-researcher/{run_key}/v1" \
     --model gpt-6.2-sol --timeout 900 --jobs 3 --variance-20 --resume
   ```
4. Unified scoring (E4) and LaTeX fragment generation (E5):
   ```bash
   cd eval
   python -B adapters/score_frozen_v1.py \
     --runs-dir runs/frozen-v1 \
     --items-dir data/frozen-v1 \
     --route data/route100.jsonl \
     --out-dir reports/frozen-v1 \
     --bootstrap-iters 10000
   python -m glossx_eval.analysis runs/frozen-v1/*/results-*.jsonl \
     --items data/frozen-v1 --route data/route100.jsonl --out ../report/latex/generated
   ```
   Pass `--judge-citations --judge-crosspaper --judge-base-url http://127.0.0.1:11548/judge/frozen-v1/v1 --judge-model gpt-6.2-sol --write-back` to populate LLM-judged citation support and CrossPaper rubric scores.
