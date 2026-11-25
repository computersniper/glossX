"""Local OpenAI-compatible chat-completion bridge over GlossX's LocalCodexProvider.

Configuration is driven by environment variables (no secrets or personal paths):
  BRIDGE_MODEL            Fixed model name (default: gpt-6.2-sol)
  BRIDGE_EFFORT           Reasoning effort: low | medium | high (default: medium)
  BRIDGE_MAX_CONCURRENCY  Max concurrent Codex CLI calls (default: 12)
  BRIDGE_MAX_RETRIES      Retries on transient 429/5xx/timeout errors (default: 2)
  BRIDGE_CALL_TIMEOUT     Per-call timeout in seconds (default: 180)
  BRIDGE_LOG_DIR          Optional directory for request/response logs (unset = disabled)
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
import uuid
from collections import defaultdict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.providers.base import provider_runtime_options
from app.providers.local_codex import LocalCodexProvider

MODEL = os.environ.get("BRIDGE_MODEL", "gpt-6.2-sol")
EFFORT = os.environ.get("BRIDGE_EFFORT", "medium")
MAX_CONCURRENCY = int(os.environ.get("BRIDGE_MAX_CONCURRENCY", "12"))
MAX_RETRIES = int(os.environ.get("BRIDGE_MAX_RETRIES", "2"))
CALL_TIMEOUT = float(os.environ.get("BRIDGE_CALL_TIMEOUT", "180"))
LOG_DIR = Path(os.environ["BRIDGE_LOG_DIR"]) if os.environ.get("BRIDGE_LOG_DIR") else None

app = FastAPI()
LIMIT = asyncio.Semaphore(MAX_CONCURRENCY)
USAGE_BY_RUN: dict[tuple[str, str], dict[str, int]] = defaultdict(
    lambda: {"tokens_in": 0, "tokens_out": 0, "calls": 0}
)

_RETRYABLE = re.compile(r"(?:\b429\b|\b50[0234]\b|rate.?limit|overloaded|timed?\s*out|temporarily)", re.I)


def json_object(text: str) -> dict[str, Any]:
    for start, ch in enumerate(text or ""):
        if ch == "{":
            try:
                obj, _ = json.JSONDecoder().raw_decode(text[start:])
                if isinstance(obj, dict):
                    return obj
            except ValueError:
                pass
    raise ValueError("No JSON object in the tool-selection response")


def _write_log(folder: Path | None, name: str, payload: dict[str, Any]) -> None:
    if folder is None:
        return
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


@app.get("/health")
async def health() -> dict[str, Any]:
    return {
        "model": MODEL,
        "effort": EFFORT,
        "max_concurrency": MAX_CONCURRENCY,
        "max_retries": MAX_RETRIES,
        "transport": "GlossX LocalCodexProvider",
    }


@app.get("/usage/{system}/{run_key}")
async def get_usage(system: str, run_key: str) -> dict[str, int]:
    return dict(USAGE_BY_RUN.get((system, run_key), {"tokens_in": 0, "tokens_out": 0, "calls": 0}))


@app.delete("/usage/{system}/{run_key}")
async def reset_usage(system: str, run_key: str) -> dict[str, bool]:
    USAGE_BY_RUN.pop((system, run_key), None)
    return {"ok": True}


@app.post("/{system}/{task_id}/v1/chat/completions")
async def complete(system: str, task_id: str, request: Request):
    body = await request.json()
    req_model = str(body.get("model") or "").split("/")[-1]
    if req_model != MODEL:
        raise HTTPException(400, f"The experiment fixes model {MODEL} (got {req_model!r})")

    call_id = uuid.uuid4().hex
    started = time.time()
    folder = (LOG_DIR / system / task_id) if LOG_DIR else None
    record: dict[str, Any] = {
        "call_id": call_id,
        "system": system,
        "task_id": task_id,
        "started_at": started,
        "model": MODEL,
        "effort": EFFORT,
    }

    instructions = (
        "You are the language-model backend for a research agent. Follow the system instructions "
        "and conversation in REQUEST below. Use only information provided in REQUEST. "
        "Return only the requested response. Do not use your own computer, shell, browsing, "
        "or other native tools. If tools are offered in REQUEST, describe the next tool call "
        "using the response format below so the calling research agent can execute it. "
        "Do not access other files or tasks.\n"
    )
    tools = body.get("tools") or []
    if tools:
        instructions += (
            'Return exactly one JSON object {"content":null or "assistant response",'
            '"tool_calls":[{"name":"a tool name from REQUEST", "arguments":{}}]}. '
            "Choose tool names and arguments according to REQUEST, including tool_choice. "
            "Use an empty tool_calls array when responding without calling a tool.\n"
        )
    else:
        instructions += "Return the ordinary assistant message content, respecting response_format if present.\n"

    payload = {k: v for k, v in body.items() if k not in ("stream", "stream_options", "user")}
    prompt_content = "REQUEST\n" + json.dumps(payload, ensure_ascii=False)

    last_error: BaseException | None = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            async with LIMIT:
                with provider_runtime_options(harness=True, effort=EFFORT):
                    raw, usage = await asyncio.wait_for(
                        LocalCodexProvider().complete(
                            instructions,
                            [{"role": "user", "content": prompt_content}],
                            model=MODEL,
                        ),
                        timeout=CALL_TIMEOUT,
                    )
            message: dict[str, Any] = {"role": "assistant", "content": raw}
            reason = "stop"
            if tools:
                parsed = json_object(raw)
                message["content"] = parsed.get("content")
                calls = []
                valid_names = {t["function"]["name"] for t in tools}
                for tool in parsed.get("tool_calls") or []:
                    if tool.get("name") not in valid_names:
                        raise ValueError(f"Unknown tool name {tool.get('name')}")
                    args = tool.get("arguments") or {}
                    calls.append(
                        {
                            "id": "call_" + uuid.uuid4().hex[:20],
                            "type": "function",
                            "function": {
                                "name": tool["name"],
                                "arguments": args if isinstance(args, str) else json.dumps(args, ensure_ascii=False),
                            },
                        }
                    )
                if calls:
                    message["tool_calls"] = calls
                    reason = "tool_calls"
                elif message["content"] is None:
                    message["content"] = ""

            in_tok = int(usage.get("input_tokens") or 0)
            out_tok = int(usage.get("output_tokens") or 0)
            tot_tok = int(usage.get("total_tokens") or (in_tok + out_tok))
            bucket = USAGE_BY_RUN[(system, task_id)]
            bucket["tokens_in"] += in_tok
            bucket["tokens_out"] += out_tok
            bucket["calls"] += 1

            out = {
                "id": "chatcmpl-" + call_id,
                "object": "chat.completion",
                "created": int(started),
                "model": MODEL,
                "choices": [{"index": 0, "message": message, "finish_reason": reason}],
                "usage": {
                    "prompt_tokens": in_tok,
                    "completion_tokens": out_tok,
                    "total_tokens": tot_tok,
                    "prompt_tokens_details": {"cached_tokens": int(usage.get("cached_input_tokens") or 0)},
                },
            }
            record.update(usage=usage, elapsed_s=time.time() - started, attempts=attempt + 1)
            _write_log(folder, f"{call_id}.response.json", record)

            if body.get("stream"):
                async def chunks():
                    delta: dict[str, Any] = {"role": "assistant", "content": message.get("content")}
                    if message.get("tool_calls"):
                        delta["tool_calls"] = [{"index": i, **t} for i, t in enumerate(message["tool_calls"])]
                    base = {k: v for k, v in out.items() if k not in ("choices", "usage")}
                    base["object"] = "chat.completion.chunk"
                    yield "data: " + json.dumps(
                        {**base, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                        ensure_ascii=False,
                    ) + "\n\n"
                    yield "data: " + json.dumps(
                        {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": reason}], "usage": out["usage"]}
                    ) + "\n\n"
                    yield "data: [DONE]\n\n"

                return StreamingResponse(chunks(), media_type="text/event-stream")
            return out
        except asyncio.CancelledError:
            raise
        except BaseException as error:
            last_error = error
            msg = f"{type(error).__name__}: {error}"
            if attempt < MAX_RETRIES and (isinstance(error, (asyncio.TimeoutError, TimeoutError)) or _RETRYABLE.search(msg)):
                await asyncio.sleep(2.0 * (3 ** attempt))
                continue
            record.update(error=msg, elapsed_s=time.time() - started, attempts=attempt + 1)
            _write_log(folder, f"{call_id}.error.json", record)
            status = 429 if "429" in msg else 502
            raise HTTPException(status, msg[:1000]) from error

    raise HTTPException(502, f"{type(last_error).__name__}: {last_error}"[:1000])
