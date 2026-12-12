# Contributing to GlossX

Start from `glossX-dev`. For a bug, include the operating system, installation method, GlossX version or commit, steps to reproduce, and expected and observed behavior. Use a [sample PDF](examples/papers/transformer-note.pdf) when possible. Remove credentials, private paths and unpublished paper content from logs.

## Local development

Use Python 3.11+ and Node.js 22.12+ or 24 LTS. From the repository root, run:

```sh
npm run setup
npm run doctor
npm run dev
```

The development command starts the API and Vite. Open the URL printed by Vite. Set `GLOSS_DATA_DIR` to a separate directory before starting if you want a disposable library.

## Before opening a pull request

- Run `npm test` to install the test dependencies, run Python and frontend tests, and build the frontend.
- For UI changes, also run `npm --prefix frontend exec -- tsc --noEmit -p frontend`. Check both English and Chinese, and include a screenshot for visible changes.
- For launcher changes, run `node scripts/gloss.mjs doctor --json` and check its exit status. A ready installation returns zero.
- Explain how to reproduce the original issue and verify the fix. Mention changes to stored data, provider requests or agent permissions.

Use [GlossX issues](https://github.com/computersniper/glossX/issues) for this workbench. Changes specific to the standalone reader belong in [Gloss](https://github.com/computersniper/gloss).
