"""Vendor a clean, reviewed DeepPaperNote checkout; never downloads at runtime."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

REPO = Path(__file__).resolve().parents[1]
DEST = REPO / "backend/app/vendor/deeppapernote"
SKILLS = ("deeppapernote", "paper-glossary", "research-memory", "organize-wiki")


def sync(source: Path) -> None:
    source = source.resolve()
    def git(*args: str) -> str:
        return subprocess.check_output(["git", "-C", str(source), *args], text=True).strip()

    if git("status", "--porcelain"):
        raise SystemExit("Refusing to sync a modified upstream checkout")
    commit = git("rev-parse", "HEAD")
    paths = ["LICENSE", ".claude-plugin/plugin.json"]
    paths += [p for p in git("ls-files", "skills").splitlines()
              if len(Path(p).parts) > 2 and Path(p).parts[1] in SKILLS
              and "tests" not in Path(p).parts]
    # Validate every input before changing the existing snapshot.
    # Read Git blobs, not checkout bytes: Windows autocrlf must not change hashes.
    archive = subprocess.check_output(["git", "-C", str(source), "archive", "--format=zip", "HEAD",
                                       "LICENSE", ".claude-plugin/plugin.json", "skills"])
    with zipfile.ZipFile(io.BytesIO(archive)) as snapshot:
        files = {p: snapshot.read(p) for p in paths}
    for name in SKILLS:
        if f"skills/{name}/SKILL.md" not in files:
            raise SystemExit(f"Missing upstream skill: {name}")
    contracts_script = source / "skills/deeppapernote/scripts"
    program = (
        "import json; from contracts import writing_contract_rules, paper_type_contracts; "
        "print(json.dumps({lang: {'rules': writing_contract_rules(lang), "
        "'paper_types': paper_type_contracts(lang)} for lang in ('zh-CN','en')}, ensure_ascii=False))"
    )
    contracts = subprocess.check_output([sys.executable, "-c", program], cwd=contracts_script,
                                      encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    files["writing-contracts.json"] = (json.dumps(json.loads(contracts), ensure_ascii=False,
                                               indent=2) + "\n").encode("utf-8")
    manifest = {
        "repository": "https://github.com/917Dhj/DeepPaperNote", "commit": commit,
        "version": json.loads(files[".claude-plugin/plugin.json"])["version"],
        "files": {p: hashlib.sha256(data).hexdigest() for p, data in sorted(files.items())},
    }
    # Remove only files owned by the previous snapshot, never arbitrary directories.
    old_manifest = DEST / "upstream.json"
    if old_manifest.exists():
        for name in json.loads(old_manifest.read_text(encoding="utf-8"))["files"]:
            target = (DEST / name).resolve()
            if not target.is_relative_to(DEST.resolve()):
                raise SystemExit("Invalid path in old snapshot")
            if name not in files:
                target.unlink(missing_ok=True)
    for name, data in files.items():
        target = DEST / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    old_manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Synced DeepPaperNote {manifest['version']} @ {commit} ({len(files)} files)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Local upstream Git checkout")
    sync(parser.parse_args().source)
