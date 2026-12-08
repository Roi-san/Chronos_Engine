// How often, as the pilot would set it (2026-12-08; issues 26 and 74), in headless
// Chrome against a throwaway export under a fake clock (the server reads the clock
// file through lived_week/fakeclock; the browser uses page.clock).
// Monday 14 December 2026 to Wednesday 16:
//   1. Home, "How often": "On certain days…" shows the days; with none ticked it
//      refuses; Stretch on Monday and Thursday is saved as "monday, thursday".
//   2. A habit whose "how often" Kairos cannot read ("every 2 days", typed by
//      hand) is named on the Habits card instead of silently never planned.
//   3. A commitment "Gym 3 times a week" with Spread out ticked: saved on disk.
//      Monday Gym is planned and done; Tuesday it rests (not planned, Home says
//      "resting today"); Wednesday it is back. Stretch is on Monday's plan and
//      not on Tuesday's.
// Prints PASS or FAIL per check; every save is also read from disk (issue 23).
// Usage (see README.md here):
//   NODE_PATH=<pw>/node_modules node how_often_check.js <base url> <export dir> <clock file> <screenshot dir>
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
const shot = (n) => SHOTS && page.screenshot({ path: path.join(SHOTS, `how_often_${n}.png`), fullPage: true }).catch(() => {});
const note = async () => clean(await page.locator('.home-note[role=status]').first().textContent().catch(() => ''));
const card = (t) => page.locator('section.home-card', { has: page.locator('h2', { hasText: t }) }).first();
// The life areas at the bottom of Home ("Your life in Chronos").
const area = (t) => page.locator('article.home-area', { has: page.locator('h3.home-area-name', { hasText: new RegExp(`^${t}$`) }) }).first();
async function api(p) { return page.evaluate(async (u) => { const r = await fetch(u); const t = await r.text(); try { return JSON.parse(t); } catch { return t; } }, p); }
function py(lines) {
  try { return execFileSync('python', ['-c', lines.join('\n')], { cwd: EXPORT, encoding: 'utf8' }).trim(); }
  catch (e) { return 'py failed: ' + String(e.stderr || e.message).slice(0, 400); }
}
function item(type, name) {
  const out = py([
    'import json',
    'from modules.item_manager import read_item_data',
    `d = read_item_data(${JSON.stringify(type)}, ${JSON.stringify(name)}) or {}`,
    'print(json.dumps({str(k).lower(): v for k, v in d.items()}, default=str))',
  ]);
  try { return JSON.parse(out); } catch { say('item read failed: ' + out); return {}; }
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

(async () => {
  py([
    'import os, yaml',
    'os.makedirs("user/profile", exist_ok=True); os.makedirs("user/days", exist_ok=True); os.makedirs("user/habits", exist_ok=True)',
    'p = "user/profile/profile.yml"',
    'if not os.path.exists(p): open(p, "w", encoding="utf-8").write("nickname: Pilot\\nonboarding_completed: \'2026-12-14\'\\n")',
    'def block(name, cat, start, end, minutes):',
    '    return {"name": name, "type": "timeblock", "category": cat, "start_time": start, "end_time": end, "duration": minutes,',
    '            "reschedule": "never", "flexible": False, "essential": True, "absorbable": False, "tags": ["anchor", cat]}',
    'day = {"Name": "How Often Check", "Category": "General", "Duration": "24h", "Sequence": [], "children": [',
    '    block("Core Sleep", "sleep", "00:00", "08:00", 480), block("Breakfast", "meals", "08:30", "09:00", 30),',
    '    block("Work", "work", "09:00", "17:00", 480), block("Dinner", "meals", "19:00", "19:30", 30)]}',
    'yaml.safe_dump(day, open("user/days/how_often_check.yml", "w", encoding="utf-8"), sort_keys=False, allow_unicode=True)',
    // A "how often" typed by hand that Kairos cannot read.
    'yaml.safe_dump({"name": "Read", "type": "habit", "duration": "30m", "frequency": "every 2 days"}, open("user/habits/read.yml", "w", encoding="utf-8"), sort_keys=False)',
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

    // 1. On certain days.
    const f = page.locator('form.home-capture');
    await f.locator('select[name=type]').selectOption('habit');
    const daysRow = f.locator('[data-often="days"]');
    check('the days are hidden for "Every day"', !(await daysRow.isVisible()));
    await f.locator('select[name=frequency]').selectOption('days');
    check('"On certain days…" shows the days', await daysRow.isVisible());
    await f.locator('input[name=name]').fill('Stretch');
    await f.locator('select[name=duration]').selectOption('15');
    await f.locator('button[type=submit]').click(); await page.waitForTimeout(2000);
    const refused = await note();
    check('with no day ticked it refuses', /Tick the days/.test(refused) && !Object.keys(item('habit', 'Stretch')).length, refused);
    await f.locator('input[name=days][value=monday]').check();
    await f.locator('input[name=days][value=thursday]').check();
    await shot('days');
    await f.locator('button[type=submit]').click(); await page.waitForTimeout(2500);
    say(`[capture Stretch] ${await note()}`);
    const stretch = item('habit', 'Stretch');
    check('disk: Stretch comes up "monday, thursday"', stretch.frequency === 'monday, thursday', String(stretch.frequency));
    const ticked = await f.locator('input[name=days]:checked').count();
    check('after saving the days are cleared', ticked === 0 && (await f.locator('select[name=frequency]').inputValue()) === 'daily', `ticked ${ticked}`);

    // 2. The habit Kairos cannot read.
    const habits = clean(await area('Habits').innerText().catch(() => ''));
    check('the Habits card names the "how often" Kairos cannot read', /cannot read how often this comes back.*Read \("every 2 days"\)/.test(habits), habits.slice(0, 400));

    // 3. Spread out.
    await f.locator('select[name=type]').selectOption('habit');
    await f.locator('input[name=name]').fill('Gym');
    await f.locator('select[name=duration]').selectOption('60');
    await f.locator('select[name=frequency]').selectOption('none');
    await f.locator('button[type=submit]').click(); await page.waitForTimeout(2500);
    await f.locator('select[name=type]').selectOption('commitment');
    await f.locator('input[name=name]').fill('Gym 3 times a week');
    await f.locator('input[name=times]').fill('3');
    await f.locator('select[name=target]').selectOption('habit:Gym');
    await f.locator('input[name=spread_out]').check();
    await f.locator('button[type=submit]').click(); await page.waitForTimeout(2500);
    say(`[capture commitment] ${await note()}`);
    const com = item('commitment', 'Gym 3 times a week');
    check('disk: the commitment is spread out', com.spread_out === true, String(com.spread_out));

    const mon = await planNames('Monday');
    check('Monday: Gym and Stretch planned, Read not', mon.includes('Gym') && mon.includes('Stretch') && !mon.includes('Read'));
    check('Done on Gym', await doneOn('Gym'));

    await setClock('2026-12-15T08:05:00');
    await open();
    const tue = await planNames('Tuesday');
    check('Tuesday: Gym rests (not planned), Stretch not planned', !tue.includes('Gym') && !tue.includes('Stretch'));
    const commitments = clean(await area('Commitments').innerText().catch(() => ''));
    check('Home says the commitment is resting today', /1\/3 this week · resting today \(spread out\)/.test(commitments), commitments.slice(0, 300));
    await shot('tuesday');

    await setClock('2026-12-16T08:05:00');
    await open();
    const wed = await planNames('Wednesday');
    check('Wednesday: Gym is back', wed.includes('Gym'));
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
