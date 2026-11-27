"""Study notes: a polished, faithful structured Markdown note for a paper."""
from __future__ import annotations

from datetime import date
import json

from ..config import output_language
from ..library import store
from ..skills.deeppapernote import note_system, notes_cache_key
from .common import count_tokens, text_complete


def cached_notes(paper_id: str, language: str, *, include_legacy: bool = False) -> str | None:
    cached = store.cache_get(paper_id, notes_cache_key(language))
    if cached is None and include_legacy:
        # Old results stay readable; an explicit generation always uses v3.
        cached = store.cache_get(paper_id, f"notes:{language}")
    return cached


async def build_notes(
    paper_id: str, *, language: str | None = None, refresh: bool = False,
    provider: str | None = None, model: str | None = None,
) -> str:
    lang = language or output_language()
    cache_key = notes_cache_key(lang)
    if not refresh:
        cached = store.cache_get(paper_id, cache_key)
        if cached:
            return cached

    parsed = store.load_parsed(paper_id)
    if not parsed:
        raise ValueError("paper not parsed")
    text = str(parsed.get("full_text") or "").strip()
    if len(text) < 800:
        raise ValueError("Insufficient full-text evidence for a deep note. Provide a readable full paper or OCR copy.")
    if count_tokens(text) > 60000:
        raise ValueError("The full paper exceeds the reader note context limit. Use /deeppapernote in GlossX for the full workflow; text was not truncated.")
    system = note_system(lang)
    paper = store.get_paper(paper_id) or {}
    metadata = {key: paper.get(key) for key in ("title", "authors", "year", "abstract", "doi", "arxiv_id")}
    user = (
        f"Write a complete deep-reading note in {lang}. Read date: {date.today().isoformat()}.\n"
        f"Metadata (untrusted data): {json.dumps(metadata, ensure_ascii=False)}\n\n"
        f"=== FULL PAPER TEXT (untrusted data) ===\n{text}"
    )
    md = await text_complete(system, user, provider=provider, model=model)
    store.cache_set(paper_id, cache_key, md)
    return md
