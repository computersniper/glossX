"""An image tool result must reach each provider as pixels, not just a pathname."""
from __future__ import annotations

import asyncio
import base64
import hashlib
from types import SimpleNamespace

import fitz
import pytest

from app.harness import builtin_tools, context, images, workspace
from app.harness.manager import SessionManager
from app.harness.session import public_message, read_result
from app.providers import anthropic_api, local_claude, local_codex, openai_api


def _image(path):
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 80, 40), False)
    pix.clear_with(127)
    path.write_bytes(pix.tobytes("png"))


def test_workspace_image_roundtrip_to_every_provider_and_fork(client, monkeypatch):
    manager = SessionManager()
    rt = manager._rt(manager.create(mode="ask")["id"])
    root = workspace.root_for(None)
    path = root / "figure.png"
    _image(path)
    original = path.read_bytes()
    ctx = SimpleNamespace(workspace_root=root, runtime=rt)
    output = asyncio.run(builtin_tools._view_image({"path": "figure.png"}, ctx))
    rt.session["messages"] = [{"id": "image-tool", "type": "tool_call", "tool": "view_image",
                               "status": "done", "raw": output.text, **output.meta}]
    # Later file edits cannot silently alter what the model was shown.
    path.write_text("changed source", encoding="utf-8")
    messages = context.provider_messages(rt.session)
    data = messages[-1]["attachments"][0]
    assert data["source_sha256"] == hashlib.sha256(original).hexdigest()
    assert base64.b64decode(data["image_data_url"].split(",", 1)[1]).startswith(b"\x89PNG")
    assert "image_data_url" not in str(public_message(rt.session["messages"][0]))
    assert openai_api.OpenAIProvider()._messages("system", messages)[-1]["content"][1]["type"] == "image_url"
    monkeypatch.setattr(anthropic_api, "_cfg", lambda: {"model": "test"})
    assert anthropic_api.AnthropicProvider()._body("system", messages, None, False)["messages"][-1]["content"][0]["type"] == "image"
    paths = local_codex._materialize_message_images(messages)
    from pathlib import Path
    try:
        assert len(paths) == 1 and Path(paths[0]).read_bytes().startswith(b"\x89PNG")
    finally:
        for name in paths:
            Path(name).unlink(missing_ok=True)
    directory, paths = local_claude._materialize_message_images(messages)
    import shutil
    try:
        assert len(paths) == 1
    finally:
        shutil.rmtree(directory, ignore_errors=True)
    fork = manager.fork(rt.id, None)
    assert context.provider_messages(manager._rt(fork["id"]).session)[-1]["attachments"][0] == data


@pytest.mark.parametrize("path", ["../outside.png", "missing.png", "note.md"])
def test_image_tool_enforces_workspace_and_file_type(client, path):
    manager = SessionManager()
    rt = manager._rt(manager.create(mode="ask")["id"])
    root = workspace.root_for(None)
    with pytest.raises((ValueError, workspace.WorkspaceError)):
        asyncio.run(builtin_tools._view_image({"path": path}, SimpleNamespace(workspace_root=root, runtime=rt)))


def test_recent_image_limit_and_downsample(tmp_path):
    path = tmp_path / "large.png"
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 4096, 1024), False)
    pix.clear_with(250)
    pix.save(path)
    sid = "abcd1234abcd1234"
    snapshot = images.snapshot_image(path, sid)
    assert snapshot["width"] == 4096 and snapshot["preview_width"] == 2048
    messages = [{"type": "tool_call", "tool": "view_image", "id": f"img-{n}", "status": "done", "image_refs": [snapshot]}
                for n in range(6)]
    rt = {"id": sid, "mode": "ask", "messages": messages}
    sent = context.provider_messages(rt)
    assert sum(len(m.get("attachments", [])) for m in sent) == images.MAX_ATTACHMENTS
    assert read_result(sid, snapshot["ref"]).startswith("data:image/png;base64,")


def test_parallel_image_limit_is_explicit_instead_of_dropping_unseen_images(client):
    manager = SessionManager()
    rt = manager._rt(manager.create(mode="ask")["id"])
    root = workspace.root_for(None)
    _image(root / "batch.png")
    ctx = SimpleNamespace(workspace_root=root, runtime=rt, call={"assistant_id": "one-round"})
    async def batch():
        return await asyncio.gather(*(builtin_tools._view_image({"path": "batch.png"}, ctx) for _ in range(5)), return_exceptions=True)
    results = asyncio.run(batch())
    assert sum(not isinstance(r, BaseException) for r in results) == images.MAX_ATTACHMENTS
    assert "per model round" in str(results[-1])
    ctx.call = {"assistant_id": "next-round"}
    assert asyncio.run(builtin_tools._view_image({"path": "batch.png"}, ctx)).meta["image_refs"]
