// Lived week (stress test, 2026-12-07): drive Home in headless Chrome through
// seven simulated days of the pilot's setup, in a throwaway export, under a fake
// clock (the server: fakeclock/sitecustomize.py reading the clock file; the
// browser: page.clock). Prints what Home says and, each day, what is on disk
// (disk.py), not only the screen. One day per run, in order: d1 d2 d3 d5 d6 d6b d7 d8
// (Thursday, d4, is a day the app is never opened). See README.md here.
// Usage: NODE_PATH=<pw>/node_modules node week.js <base url> <export> <clock file> <shots> <day>
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const { chromium } = require('playwright-core');
const [BASE, EXPORT, FC, SHOTS, DAY] = process.argv.slice(2);

let page;
const errors = [];
const say = (...a) => console.log(...a);
const ymd = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const clean = (t) => String(t || '').replace(/\s+/g, ' ').trim();

function writeClock(iso) {
  fs.writeFileSync(FC, `${iso} ${(Date.now() / 1000).toFixed(3)}`);
}
async function setClock(iso) {
  writeClock(iso);
  await page.clock.setSystemTime(new Date(iso));
  say(`\n-- clock ${iso.replace('T', ' ')}`);
}
function disk(date) {
  try { say(execFileSync('python', [path.join(__dirname, 'disk.py'), EXPORT, date], { encoding: 'utf8' }).trimEnd()); }
  catch (e) { say('disk.py failed', e.message); }
}
const shot = (name) => page.screenshot({ path: path.join(SHOTS, `${DAY}_${name}.png`), fullPage: true }).catch(() => {});

async function open({ wait = 7000 } = {}) {
  await page.goto(BASE + '/dashboard.html', { waitUntil: 'domcontentloaded' });
  const enter = page.locator('button', { hasText: /^\s*Enter\s*$/i }).first();
  await enter.waitFor({ state: 'visible', timeout: 8000 }).catch(() => {});
  if (await enter.count()) await enter.click().catch(() => {});
  await page.waitForTimeout(wait);
  const checkin = await page.locator('.ycheck-overlay').count();
  await page.evaluate(() => document.querySelectorAll('.alpha-launch-overlay').forEach((el) => el.remove()));
  return checkin > 0;
}
const note = async () => clean(await page.locator('.home-note[role=status]').first().textContent().catch(() => ''));
const card = (title) => page.locator('section.home-card', { has: page.locator('h2', { hasText: title }) }).first();
async function cardText(title, max = 600) {
  const c = card(title);
  return (await c.count()) ? clean(await c.innerText()).slice(0, max) : '(no card)';
}
async function home(label) {
  say(`[home ${label}] Right now: ${await cardText('Right now', 300)}`);
  say(`[home ${label}] Today: ${await cardText('Today', 900)}`);
  const missed = await cardText('Missed today', 300);
  if (missed !== '(no card)') say(`[home ${label}] ${missed}`);
}
async function summary() {
  return page.evaluate(async () => (await fetch('/api/home/summary')).json());
}

async function closePopups() {
  // Later popups in the queue (Due soon) open after the check-in closes; a user closes them.
  await page.waitForTimeout(2500);
  const n = await page.locator('.due-soon-popup').count();
  if (n) say(`[popup] Due soon: ${clean(await page.locator('.due-soon-popup').first().innerText()).slice(0, 300)}`);
  await page.evaluate(() => document.querySelectorAll('.due-soon-popup, .alpha-launch-overlay').forEach((el) => el.remove()));
}
async function plan(label = 'plan') {
  await closePopups();
  const btn = page.locator('button', { hasText: /^(Plan my day|Re-plan from now)$/ }).first();
  await btn.click();
  for (let i = 0; i < 40; i++) { await page.waitForTimeout(1000); if (!/Planning/i.test(await note())) break; }
  say(`[${label}] note: ${await note()}`);
}

async function capture(o) {
  const f = page.locator('form.home-capture');
  await f.locator('select[name=type]').selectOption(o.type);
  await f.locator('input[name=name]').fill(o.name);
  if (o.minutes) await f.locator('select[name=duration]').selectOption(String(o.minutes));
  if (o.frequency) await f.locator('select[name=frequency]').selectOption(o.frequency);
  if (o.when) await f.locator('select[name=when]').selectOption(o.when);
  if (o.at) await f.locator('input[name=at_time]').fill(o.at);
  if (o.onDate) await f.locator('input[name=on_date]').fill(o.onDate);
  if (o.onTime) await f.locator('input[name=on_time]').fill(o.onTime);
  if (o.goal) await f.locator('select[name=goal]').selectOption(o.goal);
  if (o.times) await f.locator('input[name=times]').fill(String(o.times));
  if (o.target) await f.locator('select[name=target]').selectOption(o.target);
  await f.locator('button[type=submit]').click();
  await page.waitForTimeout(2500);
  say(`[capture ${o.type} "${o.name}"] ${await note()}`);
}

// The Right-now card's current item, and an action on it (Done / Skip / Skip this week).
async function nowName() {
  const c = card('Right now');
  return clean(await c.locator('.home-now-name').textContent().catch(() => ''));
}
async function act(action) {
  const c = card('Right now');
  const name = await nowName();
  const labels = { done: /^Done$/, skip: /^Skip$/, turn: /^Skip this (week|month|quarter|year)$/ };
  const b = c.locator('button', { hasText: labels[action] }).first();
  if (!(await b.count())) { say(`[act] no "${action}" button for "${name}"`); return false; }
  await b.click();
  await page.waitForTimeout(3000);
  say(`[act ${action}] "${name}" -> ${await note()}`);
  return true;
}
// Follow Right now: jump the clock into an item's slot and act on it.
async function doAt(name, action, { lateMinutes = 1 } = {}) {
  const s = await summary();
  const blocks = (s.today && s.today.blocks) || [];
  const b = blocks.find((x) => String(x.name).toLowerCase() === name.toLowerCase());
  if (!b) { say(`[doAt] "${name}" is not on today's plan`); return false; }
  const date = s.today.date || ymd(new Date());
  const [hh, mm] = String(b.start).split(':').map(Number);
  const t = new Date(`${date}T${b.start}:00`);
  t.setMinutes(t.getMinutes() + lateMinutes);
  const iso = `${date}T${String(t.getHours()).padStart(2, '0')}:${String(t.getMinutes()).padStart(2, '0')}:00`;
  await setClock(iso);
  await open({ wait: 3500 });
  const now = await nowName();
  if (now.toLowerCase() !== name.toLowerCase()) say(`[doAt] at ${b.start} Right now shows "${now}", not "${name}"`);
  return act(action);
}
async function checkin(label, choose) {
  const o = page.locator('.ycheck-overlay');
  if (!(await o.count())) { say(`[checkin ${label}] (not shown)`); return; }
  say(`[checkin ${label}] ${clean(await o.locator('.ycheck-meta').textContent())}`);
  const rows = o.locator('.ycheck-row[data-key]');
  const n = await rows.count();
  for (let i = 0; i < n; i++) {
    const r = rows.nth(i);
    const nm = clean(await r.locator('.ycheck-name').textContent());
    const sub = clean(await r.locator('.ycheck-sub').first().textContent());
    const st = await r.locator('select').inputValue();
    const want = choose ? choose(nm, st) : null;
    if (want && want !== st) await r.locator('select').selectOption(want);
    say(`   ${nm} | ${sub} | ${st}${want && want !== st ? ' -> ' + want : ''}`);
  }
  await shot(`checkin_${label}`);
  const action = choose ? 'apply' : 'dismiss';
  await o.locator(`[data-action="${action}"]`).click();
  await page.waitForTimeout(2500);
  say(`[checkin ${label}] ${action}: ${clean(await page.locator('.ycheck-status').textContent().catch(() => '(closed)'))} still open: ${await page.locator('.ycheck-overlay').count() > 0}`);
}
async function api(pathname) {
  return page.evaluate(async (p) => { const r = await fetch(p); const t = await r.text(); try { return JSON.parse(t); } catch { return t; } }, pathname);
}
async function cli(command, args = [], properties = {}) {
  return page.evaluate(async (b) => {
    const r = await fetch('/api/cli', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) });
    return r.json();
  }, { command, args, properties });
}
async function habits(label) {
  const raw = await api('/api/habits');
  const list = (raw && (raw.habits || raw.items)) || [];
  if (Array.isArray(list) && list.length) {
    say(`[habits ${label}] ` + list.map((h) => `${h.name}: streak ${h.streak_current ?? h.current_streak} (longest ${h.streak_longest ?? h.longest_streak}) today=${h.today_status ?? h.status ?? ''}`).join('; '));
  } else say(`[habits ${label}] ${clean(typeof raw === 'string' ? raw : JSON.stringify(raw)).slice(0, 600)}`);
}

async function goalWizard() {
  await page.evaluate(async () => { const m = await import('/wizards/goal_planning/index.js'); await m.launch({ bus: window.ChronosBus }, {}); });
  await page.waitForTimeout(1500);
  const wiz = page.locator('.chronos-wizard-overlay').last();
  const next = async () => { await wiz.locator('[data-action="next"]').click(); await page.waitForTimeout(400); };
  await wiz.locator('[data-field="goal.name"]').fill('Speak German');
  await wiz.locator('[data-field="goal.description"]').fill('Hold a simple conversation');
  await next();
  await wiz.locator('[data-metric-field="label"]').first().fill('Words learned');
  await wiz.locator('[data-metric-field="target"]').first().fill('500');
  await next();
  await next();
  const c = wiz.locator('.milestone-card').first();
  await c.locator('[data-milestone-field="name"]').fill('A1 level');
  await c.locator('[data-milestone-field="summary"]').fill('Pass the A1 exam');
  await c.locator('[data-milestone-field="steps"]').fill(['Pick a course', 'Book the A1 test', 'Learn 500 words'].join('\n'));
  await next();
  await wiz.locator('[data-action="create"]').click();
  await page.waitForTimeout(4000);
  say(`[goal wizard] ${clean(await wiz.locator('.wizard-status, [data-status], .status').first().textContent().catch(() => ''))}`);
  await page.evaluate(() => document.querySelectorAll('.chronos-wizard-overlay').forEach((el) => el.remove()));
}

const DAYS = {
  // Monday: first day. Capture a life, plan, follow Right now part of the day.
  async d1() {
    const D = '2026-12-14';
    await page.clock.install({ time: new Date(`${D}T10:40:00`) });
    writeClock(`${D}T10:40:00`);
    say('-- clock 2026-12-14 10:40 (Mon, just woke up)');
    await page.goto(BASE + '/dashboard.html');
    await page.evaluate(() => localStorage.clear());
    say(`[open] check-in shown: ${await open()}`);
    await home('first open');
    await capture({ type: 'habit', name: 'Stretch', minutes: 15, frequency: 'daily', when: 'morning' });
    await capture({ type: 'habit', name: 'Read', minutes: 30, frequency: 'daily', when: 'evening' });
    await capture({ type: 'habit', name: 'Journal', minutes: 15, frequency: 'daily', when: 'before bed' });
    await capture({ type: 'habit', name: 'Guitar practice', minutes: 30, frequency: 'weekly' });
    await capture({ type: 'habit', name: 'Run', minutes: 30, frequency: 'none' });
    await capture({ type: 'commitment', name: 'Run 3 times a week', times: 3, target: 'habit:Run' });
    await capture({ type: 'task', name: 'Call the bank', minutes: 15 });
    await capture({ type: 'appointment', name: 'Dentist', minutes: 45, onDate: '2026-12-16', onTime: '16:30' });
    await goalWizard();
    await open({ wait: 3000 });
    await plan();
    await home('after plan');
    await shot('planned');
    disk(D);
    const s = await summary();
    const names = ((s.today && s.today.blocks) || []).filter((b) => !b.anchored && !b.container && !b.window).map((b) => `${b.start} ${b.name}`);
    say('[plan items]', names.join(' | '));
    // Follow the day: the first thing now, a couple in the afternoon, the evening.
    await act('done');
    for (const [name, action] of [['Call the bank', 'done'], ['Run', 'done'], ['Read', 'skip'], ['Journal', 'done']]) await doAt(name, action);
    await setClock(`${D}T23:50:00`);
    await open({ wait: 3000 });
    await home('23:50');
    disk(D);
    await habits('Mon night');
  },
  // Tuesday: the check-in about Monday, then a normal day; Skip this week on the weekly habit.
  async d2() {
    const D = '2026-12-15';
    await page.clock.install({ time: new Date(`${D}T10:45:00`) });
    writeClock(`${D}T10:45:00`);
    say('-- clock 2026-12-15 10:45 (Tue)');
    const shown = await open();
    say(`[open] check-in shown: ${shown}`);
    await checkin('Mon', (name, st) => (/^Read$/i.test(name) ? 'completed' : null));
    disk('2026-12-14');
    await home('before plan');
    await plan();
    await home('after plan');
    disk(D);
    for (const [name, action] of [['Stretch', 'done'], ['Guitar practice', 'turn'], ['Run', 'done'], ['Read', 'done']]) await doAt(name, action);
    await setClock(`${D}T23:55:00`);
    await open({ wait: 3000 });
    await home('23:55');
    disk(D);
    await habits('Tue night');
  },
  // Wednesday: a late start (15:40). The morning is gone; the dentist at 16:30 stays.
  async d3() {
    const D = '2026-12-16';
    await page.clock.install({ time: new Date(`${D}T15:40:00`) });
    writeClock(`${D}T15:40:00`);
    say('-- clock 2026-12-16 15:40 (Wed, late start)');
    say(`[open] check-in shown: ${await open()}`);
    await checkin('Tue', null);
    await home('before plan');
    await plan();
    await home('after plan');
    await shot('late_start');
    disk(D);
    await doAt('Dentist', 'done', { lateMinutes: 5 });
    const missed = card('Missed today');
    if (await missed.count()) {
      const b = missed.locator('button', { hasText: /^Done$/ }).first();
      const what = clean(await missed.locator('li, .home-missed-row, div').first().textContent().catch(() => ''));
      await b.click(); await page.waitForTimeout(3000);
      say(`[missed done] ${what} -> ${await note()}`);
    }
    await setClock(`${D}T22:30:00`);
    await open({ wait: 3000 });
    await home('22:30');
    disk(D);
    await habits('Wed night');
  },
  // Thursday: the app is not opened at all. Friday morning: check-in, streaks, plan, Start day.
  async d5() {
    const D = '2026-12-18';
    await page.clock.install({ time: new Date(`${D}T11:20:00`) });
    writeClock(`${D}T11:20:00`);
    say('-- clock 2026-12-18 11:20 (Fri; Thursday was never opened)');
    say(`[open] check-in shown: ${await open()}`);
    await checkin('Thu', null);
    await habits('Fri morning');
    await home('before plan');
    await plan();
    await home('after plan');
    disk(D);
    await doAt('Run', 'done');
    await doAt('Read', 'done');
  },
  // Saturday: do everything on the plan by following Right now.
  async d6() {
    const D = '2026-12-19';
    await page.clock.install({ time: new Date(`${D}T10:35:00`) });
    writeClock(`${D}T10:35:00`);
    say('-- clock 2026-12-19 10:35 (Sat)');
    say(`[open] check-in shown: ${await open()}`);
    await checkin('Fri', (name, st) => (st === 'missed' ? 'skipped' : null));
    await closePopups();
    await capture({ type: 'appointment', name: 'Haircut', minutes: 30, onDate: D, onTime: '16:00' });
    await plan();
    await home('after plan');
    disk(D);
    const s = await summary();
    const items = ((s.today && s.today.blocks) || []).filter((b) => !b.anchored && !b.container && !b.window && !b.status);
    for (const b of items) await doAt(b.name, 'done');
    await setClock(`${D}T23:58:00`);
    await open({ wait: 3000 });
    await home('23:58');
    disk(D);
    await habits('Sat night');
  },
  // Saturday again: the appointment, followed on Right now at 16:05 (issue 58 end to end).
  async d6b() {
    const D = '2026-12-19';
    await page.clock.install({ time: new Date(`${D}T16:05:00`) });
    writeClock(`${D}T16:05:00`);
    say('-- clock 2026-12-19 16:05 (Sat, at the haircut)');
    await open();
    await closePopups();
    say(`[Right now] ${await nowName()}`);
    await act('done');
    say(fs.readFileSync(path.join(EXPORT, 'user', 'appointments', 'haircut.yml'), 'utf8').trim().split(String.fromCharCode(10)).join(' | '));
    const s = await summary();
    say('[life fixed times]', JSON.stringify((s.life && (s.life.appointment || s.life.appointments)) || '').slice(0, 300));
  },
  // Sunday night: plan at 23:30, then past bedtime (00:20 Monday).
  async d7() {
    const D = '2026-12-20';
    await page.clock.install({ time: new Date(`${D}T23:30:00`) });
    writeClock(`${D}T23:30:00`);
    say('-- clock 2026-12-20 23:30 (Sun night, first open today)');
    say(`[open] check-in shown: ${await open()}`);
    await checkin('Sat', null);
    await plan();
    await home('23:30 after plan');
    disk(D);
    await setClock('2026-12-21T00:20:00');
    say(`[open] check-in shown: ${await open()}`);
    await home('00:20 Mon');
    await checkin('Sun', null);
    await habits('Mon 00:20');
    const r = await cli('review', ['weekly']);
    say('[review week]', clean((r.stdout || '') + ' ' + (r.stderr || '')).slice(0, 1200));
  },
  // Monday again, 10:40 (added for issue 63, 2026-12-07): Skip the first item,
  // re-plan (it drops out of the plan), then "Did it" on its row in Today.
  async d8() {
    const D = '2026-12-21';
    await page.clock.install({ time: new Date(`${D}T10:40:00`) });
    writeClock(`${D}T10:40:00`);
    say('-- clock 2026-12-21 10:40 (Mon)');
    say(`[open] check-in shown: ${await open()}`);
    await checkin('Sun', null);
    await closePopups();
    await plan();
    const first = await nowName();
    await act('skip');
    await plan('re-plan');
    const row = card('Today').locator('li', { hasText: first }).first();
    say(`[today row] ${clean(await row.innerText().catch(() => '(none)'))}`);
    const didIt = row.locator('button', { hasText: /^Did it$/ });
    if (await didIt.count()) {
      await didIt.click();
      await page.waitForTimeout(3000);
      say(`[did it] "${first}" -> ${await note()}`);
    } else say(`[did it] no button on "${first}"`);
    await open({ wait: 3000 });
    say(`[today row after] ${clean(await card('Today').locator('li', { hasText: first }).first().innerText().catch(() => '(none)'))}`);
    disk(D);
  },
  // Monday 11:30 (added for issue 64, 2026-12-08): the check-in opened by hand,
  // Thursday 17 picked (the day the app was not opened), Stretch logged as done
  // there. Thursday's log must have only Stretch (looking at an older day writes
  // nothing), and Stretch's streak is counted again from its history.
  async d9() {
    const D = '2026-12-21';
    await page.clock.install({ time: new Date(`${D}T11:30:00`) });
    writeClock(`${D}T11:30:00`);
    say('-- clock 2026-12-21 11:30 (Mon, logging Thursday)');
    await open();
    await closePopups();
    await page.evaluate(() => import('/popups/yesterday_checkin/index.js?manual=1'));
    const o = page.locator('.ycheck-overlay');
    await o.waitFor({ state: 'visible', timeout: 10000 });
    const days = await o.locator('[data-field="day"] option').allTextContents();
    say(`[backlog] days offered: ${days.map(clean).join(' | ')}`);
    await o.locator('[data-field="day"]').selectOption('2026-12-17');
    await page.waitForFunction(() => /2026-12-17/.test(document.querySelector('.ycheck-overlay .ycheck-meta')?.textContent || ''), null, { timeout: 10000 });
    say(`[backlog] ${clean(await o.locator('.ycheck-title').textContent())}: ${clean(await o.locator('.ycheck-meta').textContent())}`);
    say(`[backlog] rows: ${clean(await o.locator('#ycheckRows').innerText())}`);
    const extra = o.locator('.ycheck-extra').first();
    await extra.locator('[data-field="type"]').selectOption('habit');
    await extra.locator('[data-field="name"]').fill('Stretch');
    await extra.locator('[data-field="status"]').selectOption('completed');
    await o.locator('[data-action="apply"]').click();
    await page.waitForTimeout(4000);
    say(`[backlog] apply: ${clean(await page.locator('.ycheck-status').textContent().catch(() => '(closed)'))} still open: ${await o.count() > 0}`);
    const log = path.join(EXPORT, 'user', 'schedules', 'completions', '2026-12-17.yml');
    say(`[backlog] Thursday's log: ${fs.existsSync(log) ? clean(fs.readFileSync(log, 'utf8')).slice(0, 400) : '(none)'}`);
    // /api/habits answers in YAML: print Stretch's entry as the Habit Tracker gets it.
    const habits = await page.evaluate(async () => (await fetch('/api/habits')).text());
    const entry = String(habits).split(/\n(?=\s*- )/).find((block) => /name: Stretch\b/.test(block)) || '(none)';
    say(`[backlog] Habit Tracker, Stretch: ${clean(entry).match(/streak_current: \d+|streak_longest: \d+/g)?.join(', ') || clean(entry).slice(0, 200)}`);
    disk(D);
  },
};

(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  page = await browser.newPage({ viewport: { width: 1400, height: 1100 } });
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
  page.on('console', (m) => { if (m.type() === 'error' && !/404|Failed to load resource/.test(m.text())) errors.push('console: ' + m.text().slice(0, 200)); });
  page.on('dialog', (d) => { say(`[dialog] ${d.message().slice(0, 200)}`); d.accept().catch(() => {}); });
  try { await DAYS[DAY](); } catch (e) { say('DAY SCRIPT FAILED:', e.message.split('\n')[0]); await shot('failure'); }
  say(errors.length ? `page errors:\n  ${[...new Set(errors)].join('\n  ')}` : 'no page errors');
  await browser.close();
})();
