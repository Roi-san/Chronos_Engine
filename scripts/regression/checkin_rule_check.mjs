// Issue 7 (2026-12-07): when the Yesterday check-in opens by itself (hasOpenItems).
// Usage: node scripts/regression/checkin_rule_check.mjs <file:// URL of utilities/dashboard/popups/yesterday_checkin/index.js>
const mod = await import(process.argv[2]);
const f = mod.hasOpenItems;
const cases = [
  ['nothing planned', { rows: [], schedulables: [{ name: 'X' }] }, false],
  ['only time blocks', { rows: [{ name: 'Core Sleep', type: 'timeblock', status: 'missed' }, { name: 'Dinner', type: 'timeblock', status: 'missed' }] }, false],
  ['all done or skipped', { rows: [{ name: 'Read', type: 'habit', status: 'completed' }, { name: 'Gym', type: 'habit', status: 'skipped' }] }, false],
  ['one left open', { rows: [{ name: 'Read', type: 'habit', status: 'completed' }, { name: 'Taxes', type: 'task', status: 'missed' }] }, true],
  ['no status at all', { rows: [{ name: 'Taxes', type: 'task' }] }, true],
  ['partial counts as logged', { rows: [{ name: 'Run', type: 'habit', status: 'partial' }] }, false],
  // Issue 59 (2026-12-07): the server marks time blocks (`time_block`) and leaves them unlogged.
  ['time blocks the server marked, unlogged', { rows: [{ name: 'Core Sleep', type: 'task', time_block: true, status: '' }, { name: 'Lunch', type: 'timeblock', time_block: true, status: '' }] }, false],
];
let bad = 0;
for (const [label, payload, want] of cases) {
  const got = f(payload);
  console.log(`${got === want ? 'ok  ' : 'FAIL'} ${label}: ${got}`);
  if (got !== want) bad++;
}
process.exit(bad ? 1 : 0);
