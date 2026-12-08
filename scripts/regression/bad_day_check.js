// A bad day, as the pilot would live it (2026-12-08; issues 68 to 71 and 73), in
// headless Chrome against a throwaway export under a fake clock (the server reads
// the clock file through lived_week/fakeclock; the browser uses page.clock).
// Monday 14 December 2026, then Tuesday 15:
//   1. Home: habits Walk (daily) and Gym (only when asked), a commitment "Gym 3
//      times a week"; Short walk as a lighter version of Walk (How often hides,
//      no rhythm saved, the field is empty again after saving: issues 69, 73);
//      Short gym as a plain habit.
//   2. The Status Mapping wizard (rewritten, issues 70 and 71): nothing ticked at
//      the start, "gym" lists Gym, Short gym and the commitment; only Gym ticked,
//      energy Medium or better, lighter version Short gym. Then Walk. Then a
//      health need on Walk and Undo: Walk's earlier need comes back.
//   3. A well Monday plans Gym and Walk; Sick day, re-plan: Short gym and Short
//      walk instead. Done on both: the commitment is 1 of 3, and Walk's and Gym's
//      streaks are 1 (issue 68: a lighter version counts for the streak).
//   4. Tuesday, well again: Gym and Walk are back, the short ones are not planned.
// Prints PASS or FAIL per check, and what it saw. The screen alone is not proof
// (issue 23): every save is also read from disk.
// Usage (see README.md here):
//   NODE_PATH=<pw>/node_modules node bad_day_check.js <base url> <export dir> <clock file> <screenshot dir>
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const { chromium } = require('playwright-core');
const [BASE, EXPORT, FC, SHOTS] = process.argv.slice(2);

const say = (...a) => console.log(...a);
const clean = (t) => String(t || '').replace(/\s+/g, ' ').trim();
let page;
let failures = 0;
function check(label, ok, detail = '') {
  if (!ok) failures += 1;
  say(`${ok ? 'PASS' : 'FAIL'} ${label}${detail ? ` | ${detail}` : ''}`);
}

function writeClock(iso) { fs.writeFileSync(FC, `${iso} ${(Date.now() / 1000).toFixed(3)}`); }
async function setClock(iso) { writeClock(iso); await page.clock.setSystemTime(new Date(iso)); say(`-- clock ${iso}`); }
const shot = (n) => SHOTS && page.screenshot({ path: path.join(SHOTS, `bad_day_${n}.png`), fullPage: true }).catch(() => {});
const note = async () => clean(await page.locator('.home-note[role=status]').first().textContent().catch(() => ''));
const card = (t) => page.locator('section.home-card', { has: page.locator('h2', { hasText: t }) }).first();
async function api(p) { return page.evaluate(async (u) => { const r = await fetch(u); const t = await r.text(); try { return JSON.parse(t); } catch { return t; } }, p); }
async function post(p, body) { return page.evaluate(async ([u, b]) => { const r = await fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) }); return r.ok; }, [p, body]); }
// Python in the export, joined from lines (a heredoc turned "\n" into real newlines once).
function py(lines) {
  try { return execFileSync('python', ['-c', lines.join('\n')], { cwd: EXPORT, encoding: 'utf8' }).trim(); }
  catch (e) { return 'py failed: ' + String(e.stderr || e.message).slice(0, 400); }
}
// One item's file as JSON: {} when missing.
function item(type, name) {
  const out = py([
    'import json',
    'from modules.item_manager import read_item_data',
    `d = read_item_data(${JSON.stringify(type)}, ${JSON.stringify(name)}) or {}`,
    'print(json.dumps({str(k).lower(): v for k, v in d.items()}, default=str))',
  ]);
  try { return JSON.parse(out); } catch { say('item read failed: ' + out); return {}; }
}
function streak(name, day) {
  return py([
    'from modules.scheduler import recurrence as R',
    'from modules.item_manager import read_item_data',
    `print(R.live_streak(read_item_data("habit", ${JSON.stringify(name)}) or {}, ${JSON.stringify(day)}))`,
  ]);
}

async function open(wait = 6000, retry = true) {
  await page.goto(BASE + '/dashboard.html', { waitUntil: 'domcontentloaded' });
  const enter = page.locator('button', { hasText: /^\s*Enter\s*$/i }).first();
  await enter.waitFor({ state: 'visible', timeout: 8000 }).catch(() => {});
  if (await enter.count()) await enter.click().catch(() => {});
  await page.waitForTimeout(wait);
  const ck = page.locator('.ycheck-overlay');
  if (await ck.count()) { await ck.locator('[data-action="dismiss"]').click().catch(() => {}); await page.waitForTimeout(2500); }
  await page.waitForTimeout(2000);
  await page.evaluate(() => document.querySelectorAll('.alpha-launch-overlay, .due-soon-popup, .onboarding-overlay, .status-nudge').forEach((el) => el.remove()));
  // The first load after a jump of the fake clock to a new day can still be loading here.
  if (retry && !(await page.locator('form.home-capture').count())) {
    say('(Home not loaded yet: loading it again)');
    return open(wait, false);
  }
}
async function planNames(label) {
  const btn = page.locator('button', { hasText: /^(Plan my day|Re-plan from now)$/ }).first();
  await btn.click();
  for (let i = 0; i < 40; i++) { await page.waitForTimeout(1000); if (!/Planning/i.test(await note())) break; }
  const s = await api('/api/home/summary');
  const blocks = ((s.today && s.today.blocks) || []);
  say(`[${label}] ${blocks.map((b) => `${b.start}-${b.end} ${b.name}`).join(' | ')}`);
  return blocks.map((b) => String(b.name));
}
async function capture(o) {
  const f = page.locator('form.home-capture');
  await f.locator('select[name=type]').selectOption(o.type);
  await f.locator('input[name=name]').fill(o.name);
  if (o.minutes) await f.locator('select[name=duration]').selectOption(String(o.minutes));
  if (o.frequency) await f.locator('select[name=frequency]').selectOption(o.frequency);
  if (o.miniOf) await f.locator('select[name=mini_of]').selectOption(o.miniOf);
  if (o.times) await f.locator('input[name=times]').fill(String(o.times));
  if (o.target) await f.locator('select[name=target]').selectOption(o.target);
  await f.locator('button[type=submit]').click();
  await page.waitForTimeout(2500);
  say(`[capture ${o.type} "${o.name}"] ${await note()}`);
}
async function doneOn(name) {
  const s = await api('/api/home/summary');
  const b = ((s.today && s.today.blocks) || []).find((x) => String(x.name).toLowerCase() === name.toLowerCase());
  if (!b) return false;
  const [h, m] = b.start.split(':').map(Number);
  const t = h * 60 + m + 1;
  await setClock(`${s.today.date}T${String(Math.floor(t / 60)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}:00`);
  await open(3500);
  const btn = card('Right now').locator('button', { hasText: /^Done$/ }).first();
  const now = clean(await card('Right now').locator('.home-now-name').textContent().catch(() => ''));
  if (now.toLowerCase() !== name.toLowerCase() || !(await btn.count())) return false;
  await btn.click(); await page.waitForTimeout(3000);
  return /Done/i.test(await note());
}
const wizard = () => page.locator('.chronos-wizard-overlay[data-wizard-overlay="chronos-status-mapping-wizard"]');
async function openWizard() {
  await page.evaluate(async () => { const m = await import('/wizards/status_mapping/index.js'); await m.launch({ bus: window.ChronosBus }, {}); });
  await page.waitForTimeout(2500);
}
async function wizardTo(step2, { needs = {}, search = '', tick = [] } = {}) {
  const ov = wizard();
  for (const [dim, value] of Object.entries(needs)) await ov.locator(`select[data-need="${dim}"]`).selectOption(value);
  await ov.locator('[data-next]').click(); await page.waitForTimeout(600);
  if (search) await ov.locator('input[data-field=search]').fill(search);
  await page.waitForTimeout(400);
  if (step2) await step2(ov);
  for (const key of tick) await ov.locator(`input[data-key="${key}"]`).check();
  await ov.locator('[data-next]').click(); await page.waitForTimeout(600);
}
async function wizardSave() {
  const ov = wizard();
  await ov.locator('[data-apply]').click(); await page.waitForTimeout(3500);
  return clean(await ov.locator('[data-status]').textContent());
}

(async () => {
  // A profile (so onboarding does not open) and a plain day template.
  py([
    'import os, yaml',
    'os.makedirs("user/profile", exist_ok=True); os.makedirs("user/days", exist_ok=True)',
    'p = "user/profile/profile.yml"',
    'if not os.path.exists(p): open(p, "w", encoding="utf-8").write("nickname: Pilot\\nonboarding_completed: \'2026-12-14\'\\n")',
    'def block(name, cat, start, end, minutes):',
    '    return {"name": name, "type": "timeblock", "category": cat, "start_time": start, "end_time": end, "duration": minutes,',
    '            "reschedule": "never", "flexible": False, "essential": True, "absorbable": False, "tags": ["anchor", cat]}',
    'day = {"Name": "Bad Day Check", "Category": "General", "Duration": "24h", "Sequence": [], "children": [',
    '    block("Core Sleep", "sleep", "00:00", "08:00", 480), block("Breakfast", "meals", "08:30", "09:00", 30),',
    '    block("Work", "work", "09:00", "17:00", 480), block("Dinner", "meals", "19:00", "19:30", 30)]}',
    'yaml.safe_dump(day, open("user/days/bad_day_check.yml", "w", encoding="utf-8"), sort_keys=False, allow_unicode=True)',
  ]);
  for (let i = 0; i < 60; i++) { try { const r = await fetch(BASE + '/health'); if (r.ok) break; } catch (e) {} await new Promise((r) => setTimeout(r, 500)); }
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  page = await browser.newPage({ viewport: { width: 1400, height: 1000 } });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('dialog', (d) => d.accept().catch(() => {}));
  try {
    await page.clock.install({ time: new Date('2026-12-14T17:30:00') });
    await setClock('2026-12-14T17:30:00');
    await open();
    await post('/api/status/update', { health: 'Good', energy: 'High' });
    await open(4000);

    // 1. Home.
    await capture({ type: 'habit', name: 'Walk', minutes: 30, frequency: 'daily' });
    await capture({ type: 'habit', name: 'Gym', minutes: 60, frequency: 'none' });
    await capture({ type: 'commitment', name: 'Gym 3 times a week', times: 3, target: 'habit:Gym' });
    const f = page.locator('form.home-capture');
    await f.locator('select[name=type]').selectOption('habit');
    await f.locator('select[name=mini_of]').selectOption('Walk');
    check('Home: "How often" hides for a lighter version (69)', !(await f.locator('select[name=frequency]').isVisible()));
    await f.locator('select[name=mini_of]').selectOption('');
    await capture({ type: 'habit', name: 'Short walk', minutes: 5, miniOf: 'Walk' });
    const after = await f.locator('select[name=mini_of]').inputValue();
    check('Home: "Lighter version of" is empty again after saving (73)', after === '', `"${after}"`);
    const sw = item('habit', 'Short walk');
    check('disk: Short walk is the lighter version of Walk, with no rhythm (69)',
      sw.mini_of === 'Walk' && !sw.frequency, JSON.stringify({ mini_of: sw.mini_of, frequency: sw.frequency }));
    await capture({ type: 'habit', name: 'Short gym', minutes: 15, frequency: 'none' });

    // 2. The wizard.
    await openWizard();
    await wizardTo(async (ov) => {
      const rows = clean(await ov.locator('[data-body] table').innerText());
      const ticked = await ov.locator('input[data-key]:checked').count();
      check('wizard: "gym" lists Gym, Short gym and the commitment, none ticked (70)',
        /Gym habit/.test(rows) && /Short gym habit/.test(rows) && /Gym 3 times a week commitment/.test(rows) && ticked === 0, `${rows} | ticked ${ticked}`);
      check('wizard: Next waits for a ticked item', await ov.locator('[data-next]').isDisabled());
    }, { needs: { energy: 'Medium' }, search: 'gym', tick: ['habit:gym'] });
    await wizard().locator('select[data-row="0"]').selectOption('Short gym');
    await shot('wizard_save');
    say(`[wizard gym] ${await wizardSave()}`);
    await wizard().locator('[data-close]').click();
    const gym = item('habit', 'Gym'), sg = item('habit', 'Short gym'), com = item('commitment', 'Gym 3 times a week');
    check('disk: Gym needs energy Medium or better', JSON.stringify(gym.status_requirements) === JSON.stringify({ energy: ['High', 'Medium'] }), JSON.stringify(gym.status_requirements));
    check('disk: Short gym is the lighter version of Gym (71)', sg.mini_of === 'Gym', String(sg.mini_of));
    check('disk: Short gym and the commitment got no needs', !sg.status_requirements && !com.status_requirements);
    await openWizard();
    await wizardTo(null, { needs: { energy: 'Medium' }, search: 'walk', tick: ['habit:walk'] });
    say(`[wizard walk] ${await wizardSave()}`);
    await wizard().locator('[data-close]').click();
    await openWizard();
    await wizardTo(async (ov) => {
      const rows = clean(await ov.locator('[data-body] table').innerText());
      check('wizard: shows the needs an item already has (70)', /Walk habit Energy: Medium or better Short walk/.test(rows), rows);
    }, { needs: { health: 'Good' }, search: 'walk', tick: ['habit:walk'] });
    say(`[wizard walk health] ${await wizardSave()}`);
    const withHealth = item('habit', 'Walk').status_requirements || {};
    await wizard().locator('[data-undo]').click(); await page.waitForTimeout(3500);
    const undone = item('habit', 'Walk').status_requirements || {};
    check('wizard: Undo brings back what Walk needed before (70)',
      !!withHealth.health && JSON.stringify(undone) === JSON.stringify({ energy: ['High', 'Medium'] }), `${JSON.stringify(withHealth)} -> ${JSON.stringify(undone)}`);
    await wizard().locator('[data-close]').click();

    // 3. A well Monday, then Sick day.
    await open(4000);
    const well = await planNames('well Monday');
    check('well Monday: Gym and Walk planned, not the short ones',
      well.includes('Gym') && well.includes('Walk') && !well.includes('Short gym') && !well.includes('Short walk'));
    await page.locator('button', { hasText: /^Sick day$/ }).first().click(); await page.waitForTimeout(2500);
    const status = await api('/api/status/current');
    check('Sick day: health Poor, energy Low', status?.status?.health === 'Poor' && status?.status?.energy === 'Low', JSON.stringify(status?.status));
    const sick = await planNames('sick Monday');
    check('sick Monday: Short gym and Short walk instead of Gym and Walk',
      sick.includes('Short gym') && sick.includes('Short walk') && !sick.includes('Gym') && !sick.includes('Walk'));
    await shot('sick_plan');
    check('Done on Short walk', await doneOn('Short walk'));
    check('Done on Short gym', await doneOn('Short gym'));
    const commitments = await api('/api/commitments');
    const row = ((commitments && (commitments.items || commitments.commitments)) || []).find((c) => c.name === 'Gym 3 times a week') || {};
    check('the commitment counts Short gym: 1 of 3', Number(row.progress) === 1, JSON.stringify({ progress: row.progress }));
    const ws = streak('Walk', '2026-12-14'), gs = streak('Gym', '2026-12-14');
    check('streaks: Walk 1 and Gym 1 from their lighter versions (68)', ws === '1' && gs === '1', `Walk ${ws}, Gym ${gs}`);

    // 4. Tuesday, well again.
    await setClock('2026-12-15T08:05:00');
    await open();
    await post('/api/status/update', { health: 'Good', energy: 'High' });
    await open(4000);
    const tue = await planNames('well Tuesday');
    check('well Tuesday: Gym and Walk are back, the short ones are not planned',
      tue.includes('Gym') && tue.includes('Walk') && !tue.includes('Short gym') && !tue.includes('Short walk'));
    const ws2 = streak('Walk', '2026-12-15');
    check('Tuesday morning: Walk\'s streak still 1 (Monday counted, Tuesday open)', ws2 === '1', ws2);
  } catch (e) {
    failures += 1;
    say('FAIL the run stopped: ' + (e.stack || e.message).split('\n').slice(0, 3).join(' '));
    await shot('error');
  }
  check('no page errors', errors.length === 0, errors.slice(0, 3).join(' | '));
  await browser.close();
  say(`\n${failures === 0 ? 'ALL PASS' : `${failures} FAILED`}`);
  process.exit(failures ? 1 : 0);
})();
