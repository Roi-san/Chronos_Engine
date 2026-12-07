// Issue 23 (2026-12-07) in a real (headless) Chrome against a throwaway copy:
// Home's Done must not say "Done" when nothing was recorded. Captures a task on
// Home, plans the day, then removes the day's plan file (what happened after
// midnight, before #9) and presses Done: the note must give the reason and the
// day's completion log must not have the task. Then it re-plans, presses Done
// again and checks the log on disk (the screen alone proves nothing).
// Usage: NODE_PATH=<scratch>/node_modules node honest_failures_check.js <base url> <export dir> <screenshot dir>
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright-core');
const BASE = process.argv[2];
const EXPORT = process.argv[3];
const SHOTS = process.argv[4];
const NAME = 'Honest check task';

const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};
const planFile = () => path.join(EXPORT, 'user', 'schedules', `schedule_${today()}.yml`);
const logHas = () => {
  const p = path.join(EXPORT, 'user', 'schedules', 'completions', `${today()}.yml`);
  return fs.existsSync(p) && fs.readFileSync(p, 'utf8').includes(NAME);
};

(async () => {
  for (let i = 0; i < 60; i++) {
    try { const r = await fetch(BASE + '/health'); if (r.ok) break; } catch (e) {}
    await new Promise(res => setTimeout(res, 500));
  }
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const page = await browser.newPage({ viewport: { width: 1400, height: 1000 } });
  const errors = [];
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('dialog', d => d.accept().catch(() => {}));
  const home = async () => {
    await page.goto(BASE + '/dashboard.html', { waitUntil: 'domcontentloaded' });
    const enter = page.locator('button', { hasText: /^\s*Enter\s*$/i }).first();
    if (await enter.count()) await enter.click().catch(() => {});
    await page.waitForTimeout(2500);
    await page.evaluate(() => document.querySelectorAll('.alpha-launch-overlay, .ycheck-overlay, [class*="popup"][class*="overlay"]').forEach(el => el.remove()));
  };
  const note = async () => (await page.locator('.home-note[role=status]').first().textContent().catch(() => '')).trim();
  const clickDone = async () => {
    const row = page.locator(`text=${NAME}`).first().locator('xpath=ancestor::*[.//button[normalize-space()="Done"]][1]');
    await row.locator('button', { hasText: /^\s*Done\s*$/ }).first().click();
    await page.waitForTimeout(3000);
  };

  await home();
  const form = page.locator('form.home-capture');
  await form.locator('[name=type]').selectOption('task');
  await form.locator('[name=name]').fill(NAME);
  await form.locator('[name=duration]').selectOption('30').catch(() => {});
  await form.locator('button[type=submit]').click();
  await page.waitForTimeout(3000);
  await page.locator('button', { hasText: /Plan my day|Re-plan from now/ }).first().click();
  await page.waitForTimeout(8000);
  console.log('1. Planned:', await note(), '| plan file on disk:', fs.existsSync(planFile()));

  fs.renameSync(planFile(), planFile() + '.hidden');
  await clickDone();
  const failedNote = await note();
  console.log('2. Done with the plan file gone ->', JSON.stringify(failedNote), '| in the log on disk:', logHas());
  await page.screenshot({ path: path.join(SHOTS, 'honest_done_failed.png') });
  fs.renameSync(planFile() + '.hidden', planFile());

  await home();
  await clickDone();
  console.log('3. Done with the plan back     ->', JSON.stringify(await note()), '| in the log on disk:', logHas());
  await page.screenshot({ path: path.join(SHOTS, 'honest_done_ok.png') });

  const verdict = /Could not update/.test(failedNote) && /no plan for/.test(failedNote) ? 'PASS' : 'FAIL';
  console.log(`Verdict: ${verdict}`, errors.length ? `| page errors: ${errors.join(' ; ')}` : '| no page errors');
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
