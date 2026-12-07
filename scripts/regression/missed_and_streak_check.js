// Issues 14, 55 and 7 (2026-12-07) in a real (headless) Chrome against a
// throwaway copy. Needs an export whose day template has a "Morning Routine"
// slot that ended more than 3 hours before now, a habit "Read" whose stored
// streak is broken, and a plan for yesterday with an open task; see the work
// log of 2026-12-07 for the seed. Prints what is on disk, not only the screen.
// 1. Plan my day: "Morning Routine" is not planned and Home lists it under
//    "Missed today"; Done writes the day's log and the routine's history.
// 2. /api/habits shows streak 0 for "Read" (stored 9).
// 3. The Yesterday check-in opens by itself with an open task yesterday, and
//    stays closed once everything yesterday is logged.
// Usage: NODE_PATH=<scratch>/node_modules node missed_and_streak_check.js <base url> <export dir> <screenshot dir>
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright-core');
const [BASE, EXPORT, SHOTS] = process.argv.slice(2);

const ymd = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const today = ymd(new Date());
const yesterday = ymd(new Date(Date.now() - 864e5));
const read = (rel) => { const p = path.join(EXPORT, 'user', rel); return fs.existsSync(p) ? fs.readFileSync(p, 'utf8') : ''; };

(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const page = await browser.newPage({ viewport: { width: 1400, height: 1100 } });
  const errors = [];
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
  page.on('dialog', (d) => d.accept().catch(() => {}));
  const open = async (keepPopups) => {
    await page.goto(BASE + '/dashboard.html', { waitUntil: 'domcontentloaded' });
    const enter = page.locator('button', { hasText: /^\s*Enter\s*$/i }).first();
    // Wait for the startup splash: the popup queue (the check-in) waits behind it.
    await enter.waitFor({ state: 'visible', timeout: 8000 }).catch(() => {});
    if (await enter.count()) await enter.click().catch(() => {});
    await page.waitForTimeout(keepPopups ? 7000 : 2500);
  };
  const clearOverlays = () => page.evaluate(() => document.querySelectorAll('.alpha-launch-overlay, .ycheck-overlay, [class*="popup"][class*="overlay"]').forEach((el) => el.remove()));
  const note = async () => (await page.locator('.home-note[role=status]').first().textContent().catch(() => '')).trim();
  const checkinShown = () => page.evaluate(() => /yesterday/i.test(Array.from(document.querySelectorAll('[class*="overlay"], [role="dialog"]')).map((el) => el.innerText || '').join(' ')));

  // 3a. yesterday has an open task -> the popup opens by itself
  await page.goto(BASE + '/dashboard.html', { waitUntil: 'domcontentloaded' });
  await page.evaluate(() => localStorage.clear());
  await open(true);
  console.log('3a. Check-in opened by itself with an open task yesterday:', await checkinShown());
  await page.screenshot({ path: path.join(SHOTS, 'checkin_open.png') });
  await clearOverlays();

  // 1. plan, then Missed today
  await page.locator('button', { hasText: /Plan my day|Re-plan from now/ }).first().click();
  await page.waitForTimeout(8000);
  console.log('1. Planned:', await note());
  const plan = read(`schedules/schedule_${today}.yml`);
  const missedRecord = (plan.match(/\n\s*missed:\r?\n[\s\S]{0,600}/) || [''])[0].split(/\r?\n/).filter((l) => /name:|slot:|late_until:/.test(l)).map((l) => l.trim()).join(' | ');
  console.log('   schedule.missed on disk:', missedRecord || '(none)');
  const card = page.locator('section.home-card', { has: page.locator('h2', { hasText: 'Missed today' }) });
  console.log('   Home card "Missed today":', (await card.count()) ? (await card.innerText()).replace(/\s+/g, ' ').slice(0, 220) : '(not shown)');
  await page.screenshot({ path: path.join(SHOTS, 'missed_card.png') });
  if (await card.count()) {
    await card.locator('button', { hasText: /^\s*Done\s*$/ }).first().click();
    await page.waitForTimeout(3500);
    console.log('   Done ->', JSON.stringify(await note()));
    console.log('   day log has it:', /Morning Routine/.test(read(`schedules/completions/${today}.yml`)),
      '| card still shown:', (await card.count()) > 0);
    const routinesDir = path.join(EXPORT, 'user', 'routines');
    const routineFile = fs.existsSync(routinesDir) ? fs.readdirSync(routinesDir).find((f) => /morning/i.test(f)) : null;
    console.log('   routine history on disk:', routineFile ? (read(`routines/${routineFile}`).match(/last_completed:.*/) || ['(no last_completed)'])[0] : '(no routine file: template-only)');
  }

  // 2. the broken streak
  const habits = await page.evaluate(async () => (await fetch('/api/habits')).text());
  console.log('2. /api/habits Read:', (habits.match(/name: Read[\s\S]{0,300}/) || [''])[0].split('\n').filter((l) => /streak_(current|longest)/.test(l)).map((l) => l.trim()).join(' '));

  // 3b. log yesterday's task -> the popup stays closed
  await page.evaluate(async (y) => {
    await fetch('/api/cli', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ command: 'did', args: ['Pay rent'], properties: { date: y, status: 'completed' } }) });
  }, yesterday);
  await page.evaluate(() => localStorage.clear());
  await open(true);
  console.log('3b. Check-in opened by itself once yesterday is all logged:', await checkinShown());

  console.log(errors.length ? `page errors: ${errors.join(' ; ')}` : 'no page errors');
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
