"""DeepPaperNote upgrade contracts without contacting a model or real vault."""
from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.agent.adapters import skills as adapter
from app.features import notes
from app.harness import extensions
from app.library import store
from app.skills import loader
from app.skills.deeppapernote import BUNDLE, note_system, notes_cache_key, skill_resource, upstream


def test_upstream_snapshot_matches_recorded_hashes():
    manifest = upstream()
    assert manifest["version"] == "3.0.0"
    for name, digest in manifest["files"].items():
        assert hashlib.sha256((BUNDLE / name).read_bytes()).hexdigest() == digest, name
    # Both distributions must carry Markdown, Python, JSON, and the MIT license.
    root = Path(__file__).resolve().parents[1]
    assert "backend/app/vendor/deeppapernote/**" in json.loads((root / "package.json").read_text())["files"]
    assert '"app/vendor/deeppapernote"' in (root / "packaging/GlossX.spec").read_text()


def test_bundle_is_discovered_and_slash_command_loads_latest(monkeypatch):
    found = [s for s in loader.discover_skills() if s["source"] == "bundled"]
    assert {s["name"] for s in found} == {"deeppapernote", "paper-glossary", "research-memory", "organize-wiki"}
    monkeypatch.setattr(adapter, "_cache", {"ts": 0.0, "skills": []})
    command = extensions.find_command("deeppapernote", None)
    assert command["tool"] == "skill_deeppapernote"
    assert "Formal Save" in command["prompt"]
    cap = next(c for c in adapter.skill_capabilities() if c.name == "skill.deeppapernote")
    assert cap.meta["skill_id"] == "bundled:deeppapernote"
    result = asyncio.run(cap.handler({"arguments": "read this paper"}, SimpleNamespace(paper_ids=[])))
    assert "Formal Save" in result["content"]
    assert result["content"] == (BUNDLE / "skills/deeppapernote/SKILL.md").read_text(encoding="utf-8")
    assert cap.cost == "free"
    resource = asyncio.run(cap.handler({"resource": "references/paper-types.md"}, SimpleNamespace(paper_ids=[])))
    assert "humanities_argument" in resource["content"]


@pytest.mark.parametrize("resource", ["../../../../upstream.json", "../paper-glossary/SKILL.md", "missing.md"])
def test_skill_resource_rejects_escape_and_missing(resource):
    with pytest.raises(ValueError):
        skill_resource(str(BUNDLE / "skills/deeppapernote/SKILL.md"), resource)


def test_completion_only_skill_endpoint_explains_tool_requirement(client):
    response = client.post("/api/skills/run", json={"skill_id": "bundled:deeppapernote"})
    assert response.status_code == 400
    assert "/deeppapernote" in response.json()["detail"]


def test_full_note_launch_uses_paper_workspace_and_feature_provider(client, paper_id, monkeypatch):
    from app import config
    from app.harness import engine
    config.save_config({"feature_settings": {"core.notes": {"provider": "openai", "model": "test-vision-model"}}})
    async def finish_without_calling_a_provider(rt):
        rt.running = False
        rt.refresh_status()
    monkeypatch.setattr(engine, "drive_turn", finish_without_calling_a_provider)
    response = client.post(f"/api/papers/{paper_id}/deep-note/session", json={"language": "English"})
    assert response.status_code == 200, response.text
    session = response.json()["session"]
    assert session["mode"] == "agent"
    assert session["model"]["provider"] == "openai"
    assert session["model"]["model"] == "test-vision-model"
    assert session["workflow"]["max_tool_rounds"] == 80
    assert paper_id in session["scope_papers"] and session["project_id"]
    prompt = next(m["text"] for m in session["messages"] if m["type"] == "user")
    assert "save_mode=workspace" in prompt and "output_language=en" in prompt
    assert "normal execution/write approvals" in prompt
    assert response.json()["run_directory"].startswith("DeepPaperNote_runs/")
    config.save_config({"feature_settings": {"core.notes": {"provider": "", "model": ""}}})


def test_full_note_launch_rejects_missing_paper_and_unsupported_language(client, paper_id):
    assert client.post("/api/papers/not-present/deep-note/session", json={}).status_code == 404
    assert client.post(f"/api/papers/{paper_id}/deep-note/session", json={"language": "French"}).status_code == 400


@pytest.mark.parametrize("language,heading", [("中文 (Simplified Chinese)", "核心信息"), ("English", "Core Information")])
def test_reader_prompt_uses_localized_upstream_contracts(language, heading):
    system = note_system(language)
    assert heading in system
    assert '"humanities_argument"' in system
    assert '"workflow"' in system
    assert "never claim that scripts" in system


def test_old_notes_restore_but_generation_uses_v3_cache(client, paper_id, monkeypatch):
    store.cache_set(paper_id, "notes:English", "old result")
    restored = client.get("/api/tasks/artifact", params={"feature_id": "core.notes", "paper_id": paper_id, "language": "English"})
    assert restored.json()["result"]["markdown"] == "old result"
    full_text = "1 Introduction\n" + "Evidence from the actual full paper. " * 50 + "\nFinal evidence marker."
    monkeypatch.setattr(store, "load_parsed", lambda _: {"full_text": full_text})
    calls = []
    async def complete(system, user, **kwargs):
        calls.append((system, user, kwargs))
        return "new v3 result"
    monkeypatch.setattr(notes, "text_complete", complete)
    for _ in range(2):
        response = client.post(f"/api/papers/{paper_id}/notes", json={"language": "English", "provider": "openai", "model": "example"})
        assert response.status_code == 200, response.text
        assert response.json()["markdown"] == "new v3 result"
    assert len(calls) == 1
    assert "Final evidence marker." in calls[0][1]
    assert calls[0][2] == {"provider": "openai", "model": "example"}
    assert store.cache_get(paper_id, notes_cache_key("English")) == "new v3 result"
    assert store.cache_get(paper_id, "notes:English") == "old result"


@pytest.mark.parametrize("text,oversized", [("Abstract only.", False), ("Full paper text. " * 100, True)])
def test_weak_or_oversized_evidence_does_not_call_provider(client, paper_id, monkeypatch, text, oversized):
    monkeypatch.setattr(store, "load_parsed", lambda _: {"full_text": text})
    if oversized:
        monkeypatch.setattr(notes, "count_tokens", lambda _: 60001)
    async def must_not_run(*args, **kwargs):
        raise AssertionError("must refuse before AI")
    monkeypatch.setattr(notes, "text_complete", must_not_run)
    response = client.post(f"/api/papers/{paper_id}/notes", json={"language": "English", "refresh": True})
    assert response.status_code == 400
    assert ("not truncated" if oversized else "full-text evidence") in response.json()["detail"]
