// Load schema.sql + seed.sql + checks.sql + queries.sql into a fresh PGlite (PostgreSQL compiled to
// WebAssembly, so no server is needed) and print every query result as a Markdown table.
//   cd submission/_build && npm install && node db_check.js
// Any SQL error stops the run with exit code 1.
const fs = require('fs');
const path = require('path');
const { PGlite } = require('@electric-sql/pglite');

const dir = process.argv[2] || path.join(__dirname, '..', '03_Database_Design');
const read = (f) => fs.readFileSync(path.join(dir, f), 'utf8');

const cairo = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Africa/Cairo', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
});
function fmt(v, typeId) {
  if (v === null || v === undefined) return '—';
  if (v instanceof Date) {
    if (typeId === 1082) return v.toISOString().slice(0, 10);  // date
    const p = Object.fromEntries(cairo.formatToParts(v).map((x) => [x.type, x.value]));
    return `${p.year}-${p.month}-${p.day} ${p.hour}:${p.minute}`;  // timestamptz, Cairo time
  }
  if (typeof v === 'object') return JSON.stringify(v);
  return String(v);
}

function table(res) {
  const cols = res.fields.map((f) => f.name);
  const types = Object.fromEntries(res.fields.map((f) => [f.name, f.dataTypeID]));
  const lines = ['| ' + cols.join(' | ') + ' |', '|' + cols.map(() => '---').join('|') + '|'];
  for (const r of res.rows) lines.push('| ' + cols.map((c) => fmt(r[c], types[c])).join(' | ') + ' |');
  return lines.join('\n');
}

(async () => {
  const db = new PGlite();
  const notices = [];
  for (const f of ['schema.sql', 'seed.sql']) {
    await db.exec(read(f));
    console.log(`loaded ${f}`);
  }
  const counts = await db.query(`
    select relname as table_name, n_live_tup from pg_stat_user_tables order by relname`);
  const tables = await db.query(`select table_name from information_schema.tables
                                 where table_schema='public' and table_type='BASE TABLE' order by 1`);
  const views = await db.query(`select table_name from information_schema.views where table_schema='public' order by 1`);
  console.log(`tables: ${tables.rows.length}  views: ${views.rows.map((r) => r.table_name).join(', ')}`);
  const rowCounts = [];
  for (const { table_name } of tables.rows) {
    const r = await db.query(`select count(*)::int as n from ${table_name}`);
    rowCounts.push(`${table_name}=${r.rows[0].n}`);
  }
  console.log('rows: ' + rowCounts.join(', '));

  await db.exec(read('checks.sql'), { onNotice: (n) => notices.push(n.message) });
  console.log('\n## checks.sql\n' + notices.map((n) => '- ' + n).join('\n'));

  const q = read('queries.sql').split(/\n(?=-- \[)/);
  await db.exec(q[0]);
  for (const chunk of q.slice(1)) {
    const name = chunk.match(/^-- \[([^\]]+)\]/)[1];
    const res = await db.query(chunk.trim().replace(/;\s*$/, ''));
    console.log(`\n## ${name}  (${res.rows.length} rows)\n` + table(res));
  }
  await db.close();
})().catch((e) => { console.error('ERROR:', e.message, e.position ? `at ${e.position}` : '', e.where || ''); process.exit(1); });
