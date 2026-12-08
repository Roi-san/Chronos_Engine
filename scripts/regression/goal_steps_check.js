// Decision D10 (2026-12-07) in a real (headless) Chrome against a throwaway copy:
// Goal Planning turns a milestone's key steps into tasks. Creates a goal with one
// milestone and three key steps (one "Make it a task" box unticked), saves, and
// prints what is on disk (tasks, the milestone's checklist and note), not only
// what the wizard says (issue 23). Then opens the goal again for editing, checks
// the boxes and the note came back, ticks the third step, saves again and checks
// there are no duplicates.
// Usage: NODE_PATH=<scratch>/node_modules node goal_steps_check.js <base url> <screenshot dir>
const { chromium } = require('playwright-core');
const BASE = process.argv[2];
const SHOTS = process.argv[3];
const STEPS = ['Pick a course', 'Book the A1 test', 'Learn 500 words'];

(async () => {
  for (let i = 0; i < 60; i++) {
    try { const r = await fetch(BASE + '/health'); if (r.ok) break; } catch (e) {}
    await new Promise(res => setTimeout(res, 500));
  }
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const page = await browser.newPage({ viewport: { width: 1400, height: 1000 } });
  const errors = [];
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error' && !/404/.test(m.text())) errors.push('console: ' + m.text().slice(0, 200)); });
  page.on('dialog', d => d.accept().catch(() => {}));
  await page.goto(BASE + '/dashboard.html', { waitUntil: 'domcontentloaded' });
  const enter = page.locator('button', { hasText: /^\s*Enter\s*$/i }).first();
  if (await enter.count()) await enter.click().catch(() => {});
  await page.waitForTimeout(2500);
  await page.evaluate(() => document.querySelectorAll('.alpha-launch-overlay, .ycheck-overlay, [class*="popup"][class*="overlay"]').forEach(el => el.remove()));

  const api = (path) => page.evaluate(async (p) => { const r = await fetch(p); try { return await r.json(); } catch { return null; } }, path);
  const item = async (type, name) => ((await api(`/api/item?type=${type}&name=${encodeURIComponent(name)}`)) || {}).item || null;
  const launch = (options) => page.evaluate(async (o) => {
    const m = await import('/wizards/goal_planning/index.js');
    await m.launch({ bus: window.ChronosBus }, o);
  }, options);
  const wiz = page.locator('.chronos-wizard-overlay').last();
  const next = async () => { await wiz.locator('[data-action="next"]').click(); await page.waitForTimeout(400); };
  const status = async () => (await wiz.locator('.wizard-status, [data-status], .status').first().textContent().catch(() => '') || '').trim();
  const boxes = async () => wiz.locator('.milestone-card').first().locator('[data-step-task]').evaluateAll(
    els => els.map(el => `${el.checked ? '[x]' : '[ ]'} ${el.closest('label').textContent.trim()}`));
  const onDisk = async (label) => {
    console.log(label);
    for (const name of STEPS.concat([`${STEPS[0]} (A1 level)`])) {
      const t = await item('task', name);
      if (t) console.log(`  task "${name}": goal=${t.goal} milestone=${t.milestone} status=${t.status} due_date=${t.due_date === undefined ? '(none)' : t.due_date}`);
    }
    const ms = await item('milestone', 'A1 level');
    const list = (((ms || {}).criteria || {}).checklist || {}).items || [];
    console.log(`  milestone: metric=${JSON.stringify(ms && ms.metric)} criteria=${typeof (ms && ms.criteria)} checklist=[${list.map(i => i.name).join(', ')}] percent=${ms && ms.progress && ms.progress.percent}`);
  };

  // ---------------------------------------------------------------- create
  await launch({});
  await page.waitForTimeout(1200);
  await wiz.locator('[data-field="goal.name"]').fill('Speak German');
  await wiz.locator('[data-field="goal.description"]').fill('Hold a simple conversation');
  await next();
  await wiz.locator('[data-metric-field="label"]').first().fill('Words learned');
  await wiz.locator('[data-metric-field="target"]').first().fill('500');
  await next();
  await next();
  const card = wiz.locator('.milestone-card').first();
  await card.locator('[data-milestone-field="name"]').fill('A1 level');
  await card.locator('[data-milestone-field="summary"]').fill('Pass the A1 exam');
  await card.locator('[data-milestone-field="metric"]').fill('Pass the A1 test');
  await card.locator('[data-milestone-field="steps"]').fill(STEPS.join('\n'));
  console.log('Boxes after typing the steps:', JSON.stringify(await boxes()));
  console.log('Steps box still focused:', await card.locator('[data-milestone-field="steps"]').evaluate(el => el === document.activeElement));
  await card.locator('[data-step-task="2"]').uncheck();
  console.log('Boxes after unticking the third:', JSON.stringify(await boxes()));
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/goal_steps_boxes.png` });
  await next();
  await wiz.locator('[data-action="create"]').click();
  await page.waitForTimeout(4000);
  console.log('Wizard says:', await status());
  await onDisk('On disk after Create:');

  // ---------------------------------------------------------------- edit
  await page.evaluate(() => document.querySelectorAll('.chronos-wizard-overlay').forEach(el => el.remove()));
  await launch({ goalName: 'Speak German' });
  await page.waitForTimeout(2000);
  for (let i = 0; i < 3; i++) await next();
  const card2 = wiz.locator('.milestone-card').first();
  console.log('Edit: note =', JSON.stringify(await card2.locator('[data-milestone-field="metric"]').inputValue()));
  console.log('Edit: boxes =', JSON.stringify(await boxes()));
  await card2.locator('[data-step-task="2"]').check();
  await next();
  await wiz.locator('[data-action="create"]').click();
  await page.waitForTimeout(4000);
  console.log('Wizard says:', await status());
  await onDisk('On disk after ticking the third and saving again:');
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/goal_steps_saved.png` });

  // A goal with only names (2026-12-08, issue 37: the description, the success
  // metrics and a milestone's definition of done are optional; Kairos never
  // reads them). Each step must let you on with them empty.
  await page.evaluate(() => document.querySelectorAll('.chronos-wizard-overlay').forEach(el => el.remove()));
  await launch({});
  await page.waitForTimeout(1200);
  await wiz.locator('[data-field="goal.name"]').fill('Run a 10k');
  const stepTitles = [];
  for (let i = 0; i < 3; i++) {
    await next();
    stepTitles.push((await wiz.locator('.section-header').first().textContent().catch(() => '')).trim());
  }
  console.log('Names only: steps reached:', JSON.stringify(stepTitles), '| status:', JSON.stringify(await status()));
  const card3 = wiz.locator('.milestone-card').first();
  await card3.locator('[data-milestone-field="name"]').fill('First 5k');
  await card3.locator('[data-milestone-field="steps"]').fill('Run 3 km\nRun 5 km');
  await next();
  await wiz.locator('[data-action="create"]').click();
  await page.waitForTimeout(4000);
  console.log('Names only: wizard says:', await status());
  const g = await item('goal', 'Run a 10k');
  const m3 = await item('milestone', 'First 5k');
  const t3 = await item('task', 'Run 3 km');
  console.log(`Names only on disk: goal=${!!g} description=${JSON.stringify(g && g.description)} milestones=${JSON.stringify(g && (g.milestones || []).map(x => x.name))}; milestone=${!!m3} goal=${m3 && m3.goal} description=${JSON.stringify(m3 && m3.description)}; task "Run 3 km"=${!!t3} milestone=${t3 && t3.milestone}`);
  console.log('page errors:', errors.length ? '\n  ' + errors.join('\n  ') : 'none');
  await browser.close();
})().catch(e => { console.error('CHECK FAILED:', e); process.exit(1); });
