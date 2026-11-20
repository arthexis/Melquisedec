'use strict';
const { Romcal } = require('romcal');
const { Mexico_Es } = require('@romcal/calendar.mexico');
const input = process.argv[2];
if (!/^\d{4}-\d{2}-\d{2}$/.test(input || '')) {
  console.error('Expected ISO date'); process.exit(2);
}
(async () => {
  const year = Number(input.slice(0, 4));
  if (year < 2028 || year > 2100) throw new Error('Year outside supported calendar-only policy');
  const byDate = await new Romcal({localizedCalendar: Mexico_Es}).generateCalendar(year);
  const entries = byDate[input];
  if (!Array.isArray(entries) || entries.length === 0) throw new Error('No Mexican calendar entry');
  const project = (entry) => ({
    id: entry.id, name: entry.name, rank: entry.rank,
    color: entry.colors?.[0] || null, season: entry.seasons?.[0] || null,
    week: entry.calendar?.weekOfSeason ?? null, cycles: entry.cycles || null
  });
  console.log(JSON.stringify({date: input, calendar: 'mexico', primary: project(entries[0]), alternatives: entries.slice(1).map(project)}));
})().catch(error => { console.error(String(error.message || error)); process.exitCode = 1; });
