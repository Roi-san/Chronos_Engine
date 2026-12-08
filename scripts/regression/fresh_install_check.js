// A fresh install as a new friend meets it (roadmap phase 2, 2026-12-08), in a
// real (headless) Chrome against a throwaway export with an empty user/ folder.
// Checks the fixes of issues 35, 36, 37 and 11 on the screen AND on disk (the
// screen alone is not proof, issue 23):
//   1. the splash (version, newest "What's New" entry);
//   2. onboarding finished with the default nickname: no status card over it,
//      Home's "Introduce yourself" ticked, profile.onboarding_completed on disk;
//   3. Life Setup: ticked Work / Commute / Exercise start with a row (name, no
//      times); the review and Apply name what has no times; Commute's auto-add
//      reads Work's times from the screen; the saved template on disk; Work
//      09:00-17:00 with Lunch inside it is saved split around Lunch, with the
//      row's days (issue 65 and the rows' days, 2026-12-08);
//   4. Home: a habit with a Cyrillic name captured, planned and Done; its
//      history on disk (issue 35);
//   5. the Today widget: only switches that work are shown (issue 11).
// Usage: NODE_PATH=<scratch>/node_modules node fresh_install_check.js <base url> <export dir> <screenshot dir>
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright-core');
const [BASE, EXPORT, SHOTS] = process.argv.slice(2);
const CYRILLIC = 'Разтягане';

const say = (...a) => console.log(...a);
const clean = (t) => String(t || '').replace(/\s+/g, ' ').trim();
let failures = 0;
function check(label, ok, detail = '') {
  if (!ok) failures += 1;
  say(`${ok ? 'PASS' : 'FAIL'} ${label}${detail ? ` | ${detail}` : ''}`);
}

(async () => {
  for (let i = 0; i < 60; i++) {
    try { const r = await fetch(BASE + '/health'); if (r.ok) break; } catch (e) {}
    await new Promise((res) => setTimeout(res, 500));
  }
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const page = await browser.newPage({ viewport: { width: 1400, height: 1000 } });
  const errors = [];
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
  page.on('console', (m) => { if (m.type() === 'error' && !/404|Failed to load resource/.test(m.text())) errors.push('console: ' + m.text().slice(0, 200)); });
  page.on('dialog', (d) => d.accept().catch(() => {}));
  const shot = (name) => SHOTS && page.screenshot({ path: path.join(SHOTS, `fresh_${name}.png`), fullPage: true }).catch(() => {});
  const api = (p) => page.evaluate(async (u) => { const r = await fetch(u); const t = await r.text(); try { return JSON.parse(t); } catch { return t; } }, p);

  // 1. The splash.
  await page.goto(BASE + '/dashboard.html', { waitUntil: 'domcontentloaded' });
  await page.evaluate(() => localStorage.clear());
  await page.goto(BASE + '/dashboard.html', { waitUntil: 'domcontentloaded' });
  const splash = page.locator('.alpha-launch-overlay');
  await splash.waitFor({ state: 'visible', timeout: 15000 }).catch(() => {});
  await page.waitForTimeout(1500);
  const subtitle = clean(await splash.locator('.alpha-launch-subtitle').textContent().catch(() => ''));
  const whatsNew = clean(await splash.locator('.alpha-launch-changelog h2').first().textContent().catch(() => ''));
  check('splash says Alpha v0.3', subtitle === 'Alpha v0.3', subtitle);
  check('splash What\'s New starts with the 2026-12-08 entry', /^2026-12-08/.test(whatsNew), whatsNew);
  await shot('1_splash');
  await page.locator('button', { hasText: /^\s*Enter\s*$/i }).first().click().catch(() => {});
  await page.waitForTimeout(1500);

  // 2. Onboarding, default nickname; the status card must wait.
  let ob = page.locator('.onboarding-overlay');
  if (!(await ob.count())) {
    await page.evaluate(async () => { const m = await import('/wizards/onboarding/index.js'); await m.launch({ bus: window.ChronosBus }, {}); });
    await page.waitForTimeout(1000);
    ob = page.locator('.onboarding-overlay');
  }
  check('onboarding is open', (await ob.count()) > 0);
  await page.waitForTimeout(9000);
  const nudgeDuring = await page.locator('.status-nudge').count();
  check('no status card over onboarding (9 s in)', nudgeDuring === 0, `cards: ${nudgeDuring}`);
  for (let guard = 0; guard < 12 && (await ob.count()); guard++) {
    const progress = clean(await ob.locator('.onboarding-progress').innerText().catch(() => ''));
    await ob.locator('.onboarding-bottom-nav button.primary').click().catch(() => {});
    await page.waitForTimeout(900);
    if (/All set/i.test(progress)) break;
  }
  if (await ob.count()) { await ob.locator('.onboarding-bottom-nav button.primary').click().catch(() => {}); await page.waitForTimeout(1500); }
  check('onboarding closed', (await ob.count()) === 0);
  const profile = await api('/api/profile');
  check('profile.onboarding_completed on disk', !!profile?.profile?.onboarding_completed, JSON.stringify(profile?.profile || {}).slice(0, 160));
  await page.waitForTimeout(9000);
  check('the status card shows once no wizard is open', (await page.locator('.status-nudge').count()) > 0);
  await page.evaluate(() => document.querySelectorAll('.status-nudge, .alpha-launch-overlay, .due-soon-popup, .ycheck-overlay').forEach((el) => el.remove()));
  await page.goto(BASE + '/dashboard.html', { waitUntil: 'domcontentloaded' });
  await page.locator('button', { hasText: /^\s*Enter\s*$/i }).first().click({ timeout: 8000 }).catch(() => {});
  await page.waitForTimeout(4000);
  await page.evaluate(() => document.querySelectorAll('.status-nudge, .alpha-launch-overlay, .due-soon-popup, .ycheck-overlay').forEach((el) => el.remove()));
  const intro = page.locator('li.home-step', { hasText: 'Introduce yourself' }).first();
  const introClass = (await intro.count()) ? await intro.getAttribute('class') : '(checklist collapsed or missing)';
  check('Home: "Introduce yourself" is ticked', /\bdone\b/.test(introClass || ''), introClass);
  await shot('2_home_after_onboarding');

  // 3. Life Setup.
  await page.evaluate(async () => { const m = await import('/wizards/life_setup/index.js'); await m.launch({ bus: window.ChronosBus }, {}); });
  await page.waitForTimeout(1500);
  const ls = page.locator('[data-wizard-overlay="chronos-life-setup"]');
  const lsNext = () => ls.locator('.life-actions button.primary').last().click().then(() => page.waitForTimeout(1500));
  const lsBack = () => ls.locator('.life-actions button', { hasText: /^Back$/ }).last().click().then(() => page.waitForTimeout(800));
  const lsStatus = async () => clean(await ls.locator('.life-status').textContent().catch(() => ''));
  const tick = async (label, on) => {
    const card = ls.locator('label.life-card', { has: page.locator('div', { hasText: new RegExp(`^${label}$`) }) }).first();
    const box = card.locator('input[type=checkbox]').first();
    if ((await box.isChecked()) !== on) await box.click();
  };
  await tick('Work', true); await tick('Commute', true); await tick('Exercise', true);
  await lsNext();
  const workRows = ls.locator('[data-anchor-container="work"] .life-card[data-anchor="work"]');
  const workRow = workRows.first();
  const workLabel = await workRow.locator('input.input').first().inputValue().catch(() => '');
  const workTimes = await workRow.locator('input[type=time]').evaluateAll((els) => els.map((e) => e.value));
  const workDays = await workRow.locator('.life-days input[value]').evaluateAll((els) => els.filter((e) => e.checked).map((e) => e.value));
  check('Work starts with one row: its name, no times, Mon-Fri', (await workRows.count()) === 1 && workLabel === 'Work' && workTimes.join('') === '' && workDays.join(',') === 'mon,tue,wed,thu,fri',
    `rows ${await workRows.count()}, label "${workLabel}", times ${JSON.stringify(workTimes)}, days ${workDays.join(',')}`);
  const exRows = ls.locator('[data-anchor-container="exercise"] .life-card[data-anchor="exercise"]');
  check('Exercise starts with one row', (await exRows.count()) === 1);
  await shot('3_life_setup_configure');
  // Review without times: a warning, and Apply names them.
  await lsNext();
  const reviewWarn = clean(await ls.locator('.life-warning', { hasText: 'No times yet' }).first().textContent().catch(() => ''));
  check('the review names the sections with no times', /Work/.test(reviewWarn) && /Commute/.test(reviewWarn) && /Exercise/.test(reviewWarn), reviewWarn);
  await lsNext();
  const applyMsg = await lsStatus();
  check('Apply refuses and names them', /Work/.test(applyMsg) && /Exercise/.test(applyMsg), applyMsg);
  // Back: Work 09:00-17:00, Commute from Work, Exercise row removed. Life Setup's
  // default Lunch (12:30-13:00, every day) sits inside Work: since issue 65 (the
  // pilot, 2026-12-08) that is allowed and Work is saved split around it.
  await lsBack();
  await workRow.locator('input[type=time]').nth(0).fill('09:00');
  await workRow.locator('input[type=time]').nth(1).fill('17:00');
  await ls.locator('[data-anchor-container="commute"] button', { hasText: /Auto-add/ }).click();
  await page.waitForTimeout(500);
  const commute = await ls.locator('[data-anchor-container="commute"] .life-card[data-anchor="commute"]').evaluateAll((rows) => rows.map((r) => {
    const t = [...r.querySelectorAll('input[type=time]')].map((e) => e.value);
    return `${r.querySelector('input.input')?.value} ${t.join('-')}`;
  }));
  check('Commute auto-add reads Work from the screen and replaces the empty row', commute.length === 2 && /08:30-09:00/.test(commute[0]) && /17:00-17:30/.test(commute[1]), JSON.stringify(commute));
  await exRows.first().locator('button', { hasText: /^Remove$/ }).click();
  await lsNext();
  const reviewWarn2 = clean(await ls.locator('.life-warning', { hasText: 'No times yet' }).first().textContent().catch(() => ''));
  const overlapNote = clean(await ls.locator('.life-conflicts').first().textContent().catch(() => ''));
  check('the review: no overlap refused, Lunch inside Work is split around', /No anchor overlaps/.test(overlapNote) && /Lunch sits inside Work on MON, TUE, WED, THU, FRI: Work is split around it/.test(overlapNote), overlapNote);
  check('with the Exercise row removed, the review says Exercise has no times', /Exercise/.test(reviewWarn2) && !/Work/.test(reviewWarn2), reviewWarn2);
  await lsNext();
  check('Apply refuses a ticked section with no rows', /Exercise/.test(await lsStatus()), await lsStatus());
  await lsBack(); await lsBack();
  await tick('Exercise', false);
  await lsNext(); await lsNext();
  await lsNext();
  await page.waitForTimeout(2500);
  say(`   Life Setup status: ${await lsStatus()}`);
  const dayDir = path.join(EXPORT, 'user', 'days');
  const dayFiles = fs.existsSync(dayDir) ? fs.readdirSync(dayDir) : [];
  const dayText = dayFiles.map((f) => fs.readFileSync(path.join(dayDir, f), 'utf8')).join('\n');
  check('the day template on disk has Work and both commutes', /name: Work/.test(dayText) && /Commute \(before Work\)/.test(dayText) && /Commute \(after Work\)/.test(dayText),
    `files ${dayFiles.join(', ')}`);
  // Read the saved blocks with PyYAML (issue 65 and the rows' days, 2026-12-08).
  const readBlocks = [
    'import sys, yaml, json, glob, os',
    'out = {}',
    'for f in glob.glob(os.path.join(sys.argv[1], "*.yml")):',
    '    for c in (yaml.safe_load(open(f, encoding="utf-8")) or {}).get("children") or []:',
    '        out[c.get("name")] = [str(c.get("start_time")), str(c.get("end_time")), c.get("days")]',
    'print(json.dumps(out))',
  ].join('\n');
  const saved = JSON.parse(require('child_process').execFileSync('python', ['-c', readBlocks, dayDir]).toString());
  const weekdays = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday'];
  check('Work is saved split around Lunch, Monday to Friday', JSON.stringify(saved['Work']) === JSON.stringify(['09:00', '12:30', weekdays])
    && JSON.stringify(saved['Work (after Lunch)']) === JSON.stringify(['13:00', '17:00', weekdays]), JSON.stringify({ Work: saved['Work'], after: saved['Work (after Lunch)'] }));
  check('an every-day row (Lunch) is saved with no days', saved['Lunch'] && saved['Lunch'][2] === null, JSON.stringify(saved['Lunch']));
  await page.evaluate(() => document.querySelectorAll('[data-wizard-overlay]').forEach((el) => el.remove()));

  // 4. A Cyrillic habit: capture, plan, Done, history on disk.
  await page.goto(BASE + '/dashboard.html', { waitUntil: 'domcontentloaded' });
  await page.locator('button', { hasText: /^\s*Enter\s*$/i }).first().click({ timeout: 8000 }).catch(() => {});
  await page.waitForTimeout(4000);
  await page.evaluate(() => document.querySelectorAll('.status-nudge, .alpha-launch-overlay, .due-soon-popup, .ycheck-overlay').forEach((el) => el.remove()));
  const form = page.locator('form.home-capture');
  await form.locator('select[name=type]').selectOption('habit');
  await form.locator('input[name=name]').fill(CYRILLIC);
  await form.locator('select[name=duration]').selectOption('15').catch(() => {});
  await form.locator('select[name=frequency]').selectOption('daily').catch(() => {});
  await form.locator('button[type=submit]').click();
  await page.waitForTimeout(2500);
  await page.locator('button', { hasText: /^(Plan my day|Re-plan from now)$/ }).first().click();
  for (let i = 0; i < 40; i++) { await page.waitForTimeout(1000); if (!/Planning/i.test(clean(await page.locator('.home-note[role=status]').first().textContent().catch(() => '')))) break; }
  const summary = await api('/api/home/summary');
  const blocks = (summary?.today?.blocks || []).map((b) => b.name);
  check('the Cyrillic habit is on the plan by its name', blocks.includes(CYRILLIC), blocks.join(' | ').slice(0, 200));
  const done = await page.evaluate(async (name) => {
    const r = await fetch('/api/cli', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ command: 'mark', args: [`${name}:completed`], properties: {} }) });
    return r.json();
  }, CYRILLIC);
  check('Done on it (mark) succeeds', done?.ok !== false, clean(done?.stdout || done?.error || '').slice(0, 160));
  const habitsDir = path.join(EXPORT, 'user', 'habits');
  const habitText = (fs.existsSync(habitsDir) ? fs.readdirSync(habitsDir) : []).map((f) => fs.readFileSync(path.join(habitsDir, f), 'utf8')).find((t) => t.includes(CYRILLIC)) || '';
  const today = new Date(); const ymd = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;
  check('its history on disk has today (issue 35)', habitText.includes(ymd) && /completion_dates/.test(habitText), clean(habitText).slice(0, 200));
  await shot('4_home_cyrillic');

  // 5. The Today widget's switches.
  const visible = await page.evaluate(() => {
    const ids = ['toggleKairosBuffers', 'toggleKairosTimerBreaks', 'toggleKairosSprints', 'toggleKairosIgnoreTrends', 'kairosStatusThreshold', 'kairosQuickWins'];
    const out = {};
    ids.forEach((id) => {
      const el = document.getElementById(id);
      if (!el) { out[id] = 'absent'; return; }
      const host = el.closest('label') || el;
      out[id] = getComputedStyle(host).display === 'none' ? 'hidden' : 'shown';
    });
    return out;
  });
  if (visible.toggleKairosBuffers === 'absent') say('   (the Today widget is not on this dashboard; switches not checked)', JSON.stringify(visible));
  else check('Today widget: Buffers and Quick wins shown; Timer Breaks, Sprints, Ignore Trends, Status threshold hidden',
    visible.toggleKairosBuffers === 'shown' && visible.kairosQuickWins === 'shown' && ['toggleKairosTimerBreaks', 'toggleKairosSprints', 'toggleKairosIgnoreTrends', 'kairosStatusThreshold'].every((id) => visible[id] === 'hidden'),
    JSON.stringify(visible));

  say(errors.length ? `page errors:\n  ${[...new Set(errors)].join('\n  ')}` : 'no page errors');
  say(failures ? `${failures} FAILED` : 'ALL PASSED');
  await browser.close();
  process.exit(failures ? 1 : 0);
})().catch((e) => { console.error('CHECK FAILED:', e); process.exit(1); });
