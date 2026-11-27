// Run against the disposable ui_browser_server.py; never touches the real library.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const base = process.argv[2] || 'http://127.0.0.1:8798';
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.BROWSER_PATH || undefined, headless: true });
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 960 } });
    const pdf = await context.request.get(base + '/ui-acceptance.pdf?title=DeepPaperNote%20UI%20acceptance');
    const uploaded = await context.request.post(base + '/api/papers/upload', {
      multipart: { file: { name: 'deep-note-ui.pdf', mimeType: 'application/pdf', buffer: await pdf.body() } },
    });
    assert.ok(uploaded.ok(), await uploaded.text());
    const response = await uploaded.json();
    const paper = response.paper || response;
    await context.addInitScript(id => {
      localStorage.setItem('gloss.mode', 'gloss');
      localStorage.setItem('gloss.uiLang', 'zh');
      localStorage.setItem('gloss.tabs', JSON.stringify({ tabs: [{ kind: 'paper', id }], active: `paper:${id}` }));
    }, paper.id);
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(base);
    await page.locator('.card').filter({ hasText: paper.title }).first().click();
    await page.getByRole('button', { name: '深度论文笔记', exact: true }).click();
    const full = page.getByRole('button', { name: '完整精读', exact: true });
    await full.waitFor();
    await page.getByRole('button', { name: '快速笔记', exact: true }).waitFor();
    const started = page.waitForResponse(r => r.url().endsWith(`/api/papers/${paper.id}/deep-note/session`) && r.request().method() === 'POST');
    await full.click();
    const launch = await started;
    assert.ok(launch.ok(), await launch.text());
    const { session } = await launch.json();
    assert.ok(session.scope_papers.includes(paper.id));
    assert.equal(session.mode, 'agent');
    await page.waitForFunction(id => localStorage.getItem('gloss.mode') === 'glossx' && JSON.parse(localStorage.getItem('glossx.session')) === id, session.id);
    await page.screenshot({ path: path.resolve('backups/deeppapernote-ui.png') });
    assert.deepEqual(errors, []);
    console.log('PASS: full deep read launches an attached-paper agent session, switches to GlossX and opens the new chat; no page errors');
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
