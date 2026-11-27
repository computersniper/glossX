"""Opt-in live image/paper smoke test, isolated from the user's GlossX library.

Run with the backend Python. Uses existing provider credentials in memory only.
Without --paper, checks image understanding; --paper additionally runs the actual
GlossX slash-command/tool loop against a local PDF or public PDF URL.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
import secrets
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))


async def run(args):
    from app.platform_support import resolve_data_dir
    source = resolve_data_dir(sys.platform, os.environ, Path.home(), ROOT / "backend/data")[0] / "config.json"
    original = json.loads(source.read_text(encoding="utf-8-sig")) if source.exists() else {}
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    os.environ["GLOSS_DATA_DIR"] = str(output / "data")
    os.environ["GLOSSX_HOME"] = str(output / "agent-home")
    from app import config
    runtime_config = config._deep_merge(config.DEFAULT_CONFIG, original)
    runtime_config["provider"] = args.provider
    config.load_config = lambda: runtime_config
    # Credentials are never copied to the isolated config or report.
    from app.harness import builtin_tools, context, settings, workspace
    from app.harness.manager import SessionManager
    from app.providers import registry
    from app.json_utils import extract_json
    from app.library import store
    import fitz
    store.init_db()
    manager = SessionManager()
    settings.save({"permissions": {"allow": ["shell_run", "python_run", "fs_write", "fs_edit"], "ask": [], "deny": []},
                   "vcs": {"auto_commit": False}, "max_tool_rounds": 180, "context_limit": 180000})
    rt = manager._rt(manager.create(title="DeepPaperNote live smoke", mode="auto", provider=args.provider, model=args.model)["id"])
    root = workspace.root_for(None)
    number = secrets.randbelow(9000) + 1000
    image_path = root / "vision-probe.png"
    with fitz.open() as doc:
        page = doc.new_page(width=500, height=260)
        page.insert_text((30, 50), f"GLOSSX {number}", fontsize=28)
        page.draw_circle((250, 150), 50, color=(1, 0, 0), fill=(1, 0, 0))
        page.get_pixmap(matrix=fitz.Matrix(2, 2)).save(image_path)
    from types import SimpleNamespace
    viewed = await builtin_tools._view_image({"path": image_path.name}, SimpleNamespace(workspace_root=root, runtime=rt))
    rt.session["messages"] = [{"id": "probe-question", "type": "user", "text": 'Read the attached image. Reply only JSON with keys label (word), number (integer), shape, color.'},
                              {"id": "probe-image", "type": "tool_call", "tool": "view_image", "status": "done", "raw": viewed.text, **viewed.meta}]
    messages = context.provider_messages(rt.session)
    report = {"provider": args.provider, "model": args.model, "session_id": rt.id, "output": str(output)}
    try:
        print("Running live vision probe", flush=True)
        text, _ = await registry.get_provider(args.provider).complete("Inspect the image pixels and answer the question.", messages, args.model)
        answer = extract_json(text) or {}
        report["vision"] = {"passed": answer.get("number") == number and str(answer.get("label", "")).upper() == "GLOSSX"
                            and "circle" in str(answer.get("shape", "")).lower() and "red" in str(answer.get("color", "")).lower(),
                            "answer": answer}
        print(json.dumps({"vision": report["vision"]}), flush=True)
    except Exception as error:
        report["vision"] = {"passed": False, "error_type": type(error).__name__,
                            "http_status": getattr(getattr(error, "response", None), "status_code", None)}
        print(json.dumps({"vision": report["vision"]}), flush=True)
    (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if args.paper and report["vision"]["passed"]:
        import httpx
        import shutil
        pdf = root / "source.pdf"
        if args.paper.startswith("https://"):
            async with httpx.AsyncClient(timeout=90, trust_env=False, follow_redirects=True) as client:
                response = await client.get(args.paper)
                response.raise_for_status()
                pdf.write_bytes(response.content)
        else:
            shutil.copyfile(args.paper, pdf)
        with fitz.open(pdf) as doc:
            report["paper"] = {"pages": len(doc), "source": args.paper}
        rt.session["messages"] = []
        rt.session.pop("provider_thread", None)
        request = (
            f"/deeppapernote Read the local PDF at {pdf}. Run Overrides: save_mode=workspace, "
            f"output_language=en, output root={root / 'notes'}, run directory={root / 'run'}, prefix=smoke. "
            "This is an authorized end-to-end smoke test. Run the real upstream workflow through Formal Save, "
            "including visual review via view_image and actual lint/review/save receipts. "
            "Use domain machine-learning, with reason 'This paper studies machine learning architectures.' "
            "Do not use Obsidian or change user preferences. Do not delegate or spawn subagents. "
            "Use the backend Python available as python for scripts, and --zotero-mode off for acquisition. "
            "Keep every artifact inside this workspace and read large resources with result_read. "
            "If you hit a fixable lint issue, repair it and continue; do not stop after producing a draft. "
            "Never fabricate a successful gate. On completion run run_state.py status and report its actual results."
        )
        await manager.send_message(rt.id, request)
        task = rt.task
        seen = 0
        start = time.monotonic()
        while not task.done() and time.monotonic() - start < args.timeout:
            for msg in rt.session["messages"][seen:]:
                if msg.get("type") == "tool_call":
                    print(json.dumps({"tool": msg.get("tool"), "status": msg.get("status"), "args": str(msg.get("args"))[:180]}), flush=True)
            seen = len(rt.session["messages"])
            if rt.pending_input or rt.approvals:
                report["blocked"] = "input_or_approval_required"
                break
            await asyncio.wait([task], timeout=5)
        if not task.done():
            await manager.interrupt(rt.id)
            report.setdefault("blocked", "wall_clock_limit")
        report["session_id"] = rt.id
        report["elapsed_seconds"] = round(time.monotonic() - start)
        report["tools"] = [{"name": m.get("tool"), "status": m.get("status"), "error": m.get("error")}
                           for m in rt.session["messages"] if m.get("type") == "tool_call"]
        report["final"] = next((m.get("text") for m in reversed(rt.session["messages"]) if m.get("type") == "assistant"), "")
        report["state_files"] = [str(p.relative_to(root)) for p in root.rglob("*save*.json")]
        report["errors"] = [m.get("error") or m.get("text") for m in rt.session["messages"]
                            if m.get("error") or m.get("kind") == "error"]
        (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps({"done": True, "elapsed_seconds": report["elapsed_seconds"], "final": report["final"][-2500:]}), flush=True)
    await manager.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=["local_codex", "local_claude", "openai", "anthropic"], default="local_codex")
    parser.add_argument("--model")
    parser.add_argument("--paper", help="Optional local PDF or public https PDF URL")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=2400)
    asyncio.run(run(parser.parse_args()))
