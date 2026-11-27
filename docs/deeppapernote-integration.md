# DeepPaperNote in GlossX

GlossX bundles [DeepPaperNote](https://github.com/917Dhj/DeepPaperNote) v3.0.0,
commit `641550a8d823de638b4917aa2dac057583cb2265`, under
`backend/app/vendor/deeppapernote`. `upstream.json` records the exact revision,
version and SHA-256 of every bundled file. The upstream MIT license is retained.
The bundle includes the main skill and the standalone `paper-glossary`,
`research-memory`, and `organize-wiki` skills, with their scripts and references.

## Use

The reader's **Deep Paper Note** panel uses the upstream Chinese/English writing
contracts and writing references: ten paper types, type-specific sections and core
questions, workflow tables, evidence boundaries, takeaways and user-owned My Notes.
It works with every existing completion provider and produces downloadable Markdown.
It is a completion-only adaptation: it does not execute upstream acquisition,
visual review, lint or Obsidian save gates. Figures remain placeholders and no
vault links are invented. Short evidence and papers exceeding its full-text context
budget are rejected instead of silently producing a partial deep read.
Old cached notes stay readable; generating again uses a revisioned v3 cache.
Gloss personal notes remain separate.

For the **complete upstream workflow**, run `/deeppapernote <paper or request>` in
a GlossX agent session that permits the required writes and shell execution.
`/paper-glossary`, `/research-memory`, and `/organize-wiki` load the companion skills.
The bundled skill tool returns the complete instructions rather than calling a
second completion model and truncating its answer. Its optional `resource` argument
reads references/scripts within that skill directory. It also returns the absolute
script directory and, when a paper is attached, the local library PDF path.
The agent uses its normal tools to run scripts and maintain the upstream receipts;
loading a skill alone does not complete it or grant execution permission.
Visual Review needs an image-capable agent/tool (for example a configured local
Codex/Claude delegate); text-only providers cannot verify crops. If that capability
is unavailable, the agent must report the blocked review rather than invent a pass.
The classic streaming `/api/skills/run` endpoint rejects these tool-dependent skills
and directs the user to a GlossX session.

Upstream scripts need a Python 3.10+ interpreter and PyMuPDF; development installations
can use GlossX's backend virtual environment. A packaged desktop's frozen backend is
not a Python interpreter: script execution still needs Python on the machine.
Obsidian mode uses upstream configuration and overwrite admission rules. Run
artifacts should be kept in the project workspace, and completion must be based on
actual current-run lint, review and save receipts. GlossX does not itself supply an
Obsidian vault or bypass upstream configuration/admission.

## Refresh the bundle

Keep a separate upstream checkout (for example `../DeepPaperNote`). Fetch and
fast-forward it, review the new workflow and compatibility changes, then run:

```powershell
backend/.venv/Scripts/python.exe scripts/sync_deeppapernote.py ../DeepPaperNote
backend/.venv/Scripts/python.exe -m pytest tests/test_deeppapernote.py tests/test_ai_tasks.py tests/test_skills.py tests/test_plugins.py -q
npm --prefix frontend run build
```

The sync refuses a modified checkout, copies Git-tracked runtime resources without
rewriting them, exports the upstream localized writing contracts in a subprocess,
and updates the source/hash manifest. It never fetches or updates plugins while the
application is running. Review adapter compatibility on every update and increment
`ADAPTER_VERSION` when adapter semantics change. npm and PyInstaller packages both
include the entire snapshot.
