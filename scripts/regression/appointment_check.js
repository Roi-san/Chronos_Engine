// Issues 17 and 33/34 (2026-12-07) in a real (headless) Chrome against a throwaway
// copy: Home's capture box makes an appointment (date, time, length), the plan
// keeps its time fixed and plans around it, and Home says what did not fit.
// Prints what is on disk (through the server's API), not only what the page says
// (issue 23). The export needs a day template whose waking hours include the next
// few hours (the plan runs at the real clock); the caller passes the appointment
// time (HH:MM, today) as the third argument.
// Usage: NODE_PATH=<scratch>/node_modules node appointment_check.js <base url> <screenshot dir> <HH:MM>
const { chromium } = require('playwright-core');
const BASE = process.argv[2];
const SHOTS = process.argv[3];
const AT = process.argv[4] || '15:00';

(async () => {
  for (let i = 0; i < 60; i++) {
    try { const r = await fetch(BASE + '/health'); if (r.ok) break; } catch (e) {}
    await new Promise(res => setTimeout(res, 500));
  }
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const page = await browser.newPage({ viewport: { width: 1400, height: 1100 } });
  const errors = [];
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error' && !/404/.test(m.text())) errors.push('console: ' + m.text().slice(0, 200)); });
  page.on('dialog', d => d.accept().catch(() => {}));
  const home = async () => {
    await page.goto(BASE + '/dashboard.html', { waitUntil: 'domcontentloaded' });
    const enter = page.locator('button', { hasText: /^\s*Enter\s*$/i }).first();
    if (await enter.count()) await enter.click().catch(() => {});
    await page.waitForTimeout(2500);
    await page.evaluate(() => document.querySelectorAll('.alpha-launch-overlay, .ycheck-overlay, [class*="popup"][class*="overlay"]').forEach(el => el.remove()));
  };
  const api = (path, body) => page.evaluate(async ([p, b]) => {
    const r = await fetch(p, b ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) } : {});
    const text = await r.text();
    try { return JSON.parse(text); } catch { return text; }
  }, [path, body]);
  const note = async () => (await page.locator('.home-card p.home-note[role="status"]').first().textContent().catch(() => '') || '').trim();

  await home();
  const form = page.locator('form.home-capture');
  const kinds = await form.locator('[name=type] option').allTextContents();
  console.log('Kinds offered:', JSON.stringify(kinds));
  await form.locator('[name=type]').selectOption('appointment');
  console.log('Fields shown for an appointment:', JSON.stringify(await form.locator('.home-capture-more label:not([hidden])').allTextContents()));
  console.log('Length enabled:', !(await form.locator('[name=duration]').isDisabled()), ' date prefilled:', await form.locator('[name=on_date]').inputValue());

  // Without a time: refused, with the reason.
  await form.locator('[name=name]').fill('Dentist');
  await form.locator('button[type=submit]').click();
  await page.waitForTimeout(1500);
  console.log('Without a time, Home says:', await note());

  await page.locator('form.home-capture [name=on_time]').fill(AT);
  await page.locator('form.home-capture [name=duration]').selectOption('60');
  await page.locator('form.home-capture button[type=submit]').click();
  await page.waitForTimeout(3000);
  console.log('With a time, Home says:', await note());
  const appt = await api('/api/item?type=appointment&name=Dentist');
  const it = (appt && appt.item) || {};
  console.log('On disk:', JSON.stringify({ date: it.date, time: it.time, duration: it.duration, location: it.location }));
  console.log('Form after Add: time =', JSON.stringify(await page.locator('form.home-capture [name=on_time]').inputValue()),
    'kind =', await page.locator('form.home-capture [name=type]').inputValue());

  // Things to plan around it: a habit, a plain task, a dated task too long for any gap.
  await api('/api/item', { type: 'habit', name: 'Walk', properties: { frequency: 'daily', duration: '30m', created: '2026-01-01' } });
  await api('/api/item', { type: 'task', name: 'Sort photos', properties: { duration: '30m' } });
  await api('/api/item', { type: 'task', name: 'Big job', properties: { duration: '600m', due_date: it.date } });
  const plan = await api('/api/cli', { command: 'today', args: ['reschedule'], properties: {} });
  console.log('Plan:', (String(typeof plan === 'string' ? plan : JSON.stringify(plan)).match(/\d\d:\d\d - \d\d:\d\d: [^'\n\\]+/g) || []).join(' | '));
  await home();
  const day = await page.evaluate(() => {
    const card = Array.from(document.querySelectorAll('.home-card')).find(c => /Today/i.test(c.querySelector('h2')?.textContent || ''));
    if (!card) return null;
    const rows = Array.from(card.querySelectorAll('li, .home-block, .home-day-row')).map(r => r.textContent.replace(/\s+/g, ' ').trim()).filter(Boolean);
    const notes = Array.from(card.querySelectorAll('.home-plan-note, .home-day-template')).map(n => n.textContent.trim());
    return { rows: rows.slice(0, 20), notes };
  });
  console.log('Home, Today card:', JSON.stringify(day, null, 1));
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/home_appointment.png`, fullPage: true });
  console.log('page errors:', errors.length ? '\n  ' + errors.join('\n  ') : 'none');
  await browser.close();
})().catch(e => { console.error('CHECK FAILED:', e); process.exit(1); });
