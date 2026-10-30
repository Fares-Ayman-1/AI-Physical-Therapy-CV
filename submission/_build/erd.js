// Draw the ERDs of 03_Database_Design from the real database catalog: load schema.sql into PGlite
// (PostgreSQL in WebAssembly), read the tables, columns, keys and foreign keys, write Graphviz DOT and
// render SVG with Graphviz (WebAssembly). figures.py then turns each SVG into a PNG for Word.
//   cd submission/_build && npm install && node erd.js
// Crow's foot notation: the symbol next to a table says how many rows of THAT table take part.
const fs = require('fs');
const path = require('path');
const { PGlite } = require('@electric-sql/pglite');
const { Graphviz } = require('@hpcc-js/wasm-graphviz');

const OUT = path.join(__dirname, '..', '03_Database_Design');
const NAVY = '#1B2B4A', BLUE = '#2F5E9E', MUTED = '#5A6577', BORDER = '#C9D2DE', AMBER = '#8A4808';

const GROUPS = [
  { id: 'people', label: 'People and access', tables: ['users', 'patient_profiles', 'auth_tokens', 'consents', 'therapist_notes'] },
  { id: 'plans', label: 'Rehabilitation plans', tables: ['plans', 'plan_exercises'] },
  { id: 'sessions', label: 'Sessions and results', tables: ['sessions', 'rep_results', 'rep_errors', 'pain_logs', 'session_summaries'] },
  { id: 'monitoring', label: 'Monitoring', tables: ['alert_rules', 'alerts'] },
  { id: 'library', label: 'Exercise library', tables: ['exercises', 'exercise_translations', 'exercise_errors', 'exercise_error_translations'] },
];

const VIEWS = {
  erd: { title: 'Logical ERD — all 18 tables', groups: GROUPS.map((g) => g.id), rankdir: 'LR' },
  erd_people_plans: { title: 'People, access and plans', groups: ['people', 'plans'], rankdir: 'LR' },
  erd_sessions_monitoring: { title: 'Sessions, results and monitoring', groups: ['sessions', 'monitoring'], rankdir: 'LR' },
  erd_library: { title: 'Exercise library', groups: ['library'], rankdir: 'LR' },
};

function shortType(c) {
  if (c.is_generated === 'ALWAYS') return 'numeric (computed)';
  switch (c.data_type) {
    case 'timestamp with time zone': return 'timestamptz';
    case 'time without time zone': return 'time';
    case 'numeric': return c.numeric_precision ? `numeric(${c.numeric_precision},${c.numeric_scale})` : 'numeric';
    case 'ARRAY': return c.udt_name.replace(/^_/, '') + '[]';
    default: return c.data_type;
  }
}

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

async function catalog() {
  const db = new PGlite();
  await db.exec(fs.readFileSync(path.join(OUT, 'schema.sql'), 'utf8'));
  const cols = (await db.query(`
    select c.table_name, c.column_name, c.data_type, c.udt_name, c.numeric_precision, c.numeric_scale,
           c.is_nullable, c.is_generated
    from information_schema.columns c
    join information_schema.tables t on t.table_name = c.table_name and t.table_schema = c.table_schema
    where c.table_schema = 'public' and t.table_type = 'BASE TABLE'
    order by c.table_name, c.ordinal_position`)).rows;
  const keys = (await db.query(`
    select cl.relname as table_name, con.contype, con.conname,
           array(select a.attname from unnest(con.conkey) with ordinality k(n, o)
                 join pg_attribute a on a.attrelid = con.conrelid and a.attnum = k.n order by k.o) as cols,
           fcl.relname as ref_table,
           array(select a.attname from unnest(con.confkey) with ordinality k(n, o)
                 join pg_attribute a on a.attrelid = con.confrelid and a.attnum = k.n order by k.o) as ref_cols
    from pg_constraint con
    join pg_class cl on cl.oid = con.conrelid
    left join pg_class fcl on fcl.oid = con.confrelid
    join pg_namespace ns on ns.oid = cl.relnamespace
    where ns.nspname = 'public' and con.contype in ('p', 'f', 'u')`)).rows;
  await db.close();

  const tables = {};
  for (const c of cols) (tables[c.table_name] ??= { name: c.table_name, columns: [] }).columns.push(c);
  for (const t of Object.values(tables)) {
    t.pk = keys.find((k) => k.table_name === t.name && k.contype === 'p')?.cols ?? [];
    t.fks = keys.filter((k) => k.table_name === t.name && k.contype === 'f');
    t.uniques = keys.filter((k) => k.table_name === t.name && k.contype === 'u').map((k) => k.cols);
  }
  return tables;
}

function nodeLabel(t, stub) {
  if (stub) {
    return `<<TABLE BORDER="1" COLOR="${BORDER}" CELLBORDER="0" CELLSPACING="0" CELLPADDING="5" BGCOLOR="#EEF1F5">` +
      `<TR><TD PORT="id"><FONT COLOR="${MUTED}" POINT-SIZE="11"><I>${t.name}</I></FONT></TD></TR></TABLE>>`;
  }
  const fkCols = new Set(t.fks.flatMap((f) => f.cols));
  const uqCols = new Set(t.uniques.filter((u) => u.length === 1).flat());
  let rows = `<TR><TD COLSPAN="3" BGCOLOR="${NAVY}" ALIGN="LEFT" CELLPADDING="6">` +
    `<FONT COLOR="white" POINT-SIZE="13"><B>${t.name}</B></FONT></TD></TR>`;
  for (const c of t.columns) {
    const badges = [];
    if (t.pk.includes(c.column_name)) badges.push('PK');
    if (fkCols.has(c.column_name)) badges.push('FK');
    if (uqCols.has(c.column_name) && !t.pk.includes(c.column_name)) badges.push('UQ');
    const key = badges.length ? `<FONT COLOR="${badges[0] === 'PK' ? AMBER : BLUE}" POINT-SIZE="9"><B>${badges.join(' ')}</B></FONT>` : '';
    const name = c.is_nullable === 'NO' ? `<B>${esc(c.column_name)}</B>` : esc(c.column_name);
    rows += `<TR><TD ALIGN="LEFT" WIDTH="34">${key}</TD>` +
      `<TD ALIGN="LEFT" PORT="${c.column_name}"><FONT POINT-SIZE="11">${name}</FONT></TD>` +
      `<TD ALIGN="LEFT"><FONT COLOR="${MUTED}" POINT-SIZE="10">${esc(shortType(c))}</FONT></TD></TR>`;
  }
  return `<<TABLE BORDER="1" COLOR="${BORDER}" CELLBORDER="0" CELLSPACING="0" CELLPADDING="3" BGCOLOR="white">${rows}</TABLE>>`;
}

// Edges join whole tables (lines into column ports cross the column text); in the logical views
// the foreign-key column is written on the line.
function endpoint(table) {
  return `"${table}"`;
}

function edgeFor(t, fk, from, to, conceptual) {
  const col = fk.cols[0];
  const c = t.columns.find((x) => x.column_name === col);
  const uniqueChild = (t.pk.length === 1 && t.pk[0] === col) || t.uniques.some((u) => u.length === 1 && u[0] === col);
  const tail = uniqueChild ? 'teeodot' : 'crowodot';                  // next to the child table
  const head = c.is_nullable === 'NO' ? 'teetee' : 'teeodot';          // next to the parent table
  const style = c.is_nullable === 'NO' ? 'solid' : 'dashed';
  const label = conceptual ? '' : `, xlabel=<<FONT POINT-SIZE="9" COLOR="${MUTED}">${col}</FONT>>`;
  return `${from} -> ${to} [dir=both, arrowtail=${tail}, arrowhead=${head}, style=${style}${label}];`;
}

const TINTS = { people: '#E8EDF5', plans: '#FDF1E3', sessions: '#E6F4EC', monitoring: '#FBEAE8', library: '#EEF1F5' };

// Conceptual view: entity names only, parents above children, the group shown by the fill colour.
function conceptualDot(tables) {
  const lines = [
    'digraph ERD {',
    '  graph [rankdir=TB, fontname="Helvetica", nodesep=0.45, ranksep=0.75, pad=0.3, bgcolor="white", splines=spline];',
    `  node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=13, fontcolor="${NAVY}", color="${NAVY}", penwidth=1.3, margin="0.2,0.09"];`,
    `  edge [color="${BLUE}", penwidth=1.2, arrowsize=0.9];`,
  ];
  for (const g of GROUPS) for (const name of g.tables) lines.push(`  "${name}" [fillcolor="${TINTS[g.id]}"];`);
  for (const t of Object.values(tables)) {
    for (const fk of t.fks) {
      // parent -> child, so parents are drawn above their children
      const e = edgeFor(t, fk, `"${fk.ref_table}"`, `"${t.name}"`, true)
        .replace(/arrowtail=(\w+), arrowhead=(\w+)/, 'arrowtail=$2, arrowhead=$1');
      lines.push('  ' + e);
    }
  }
  lines.push('}');
  return lines.join('\n');
}

function dot(tables, view, conceptual) {
  if (conceptual) return conceptualDot(tables);
  const inView = new Set(GROUPS.filter((g) => view.groups.includes(g.id)).flatMap((g) => g.tables));
  const lines = [
    'digraph ERD {',
    `  graph [rankdir=${view.rankdir}, fontname="Helvetica", nodesep=0.5, ranksep=1.0, pad=0.3, bgcolor="white", splines=ortho, forcelabels=true];`,
    `  node [shape=plain, fontname="Helvetica"];`,
    `  edge [color="${BLUE}", penwidth=1.2, arrowsize=0.9, fontname="Helvetica"];`,
  ];
  for (const g of GROUPS.filter((x) => view.groups.includes(x.id))) {
    lines.push(`  subgraph cluster_${g.id} {`,
      `    label=<<B>${g.label}</B>>; labeljust=l; fontsize=14; fontcolor="${BLUE}";`,
      `    style="rounded,filled"; fillcolor="#F6F7F4"; color="#DCE2EA"; margin=14;`);
    for (const name of g.tables) {
      const t = tables[name];
      if (conceptual) {
        lines.push(`    "${name}" [shape=box, style="rounded,filled", fillcolor="white", color="${NAVY}", penwidth=1.4, ` +
          `fontsize=13, fontcolor="${NAVY}", label="${name}", margin="0.18,0.08"];`);
      } else {
        lines.push(`    "${name}" [label=${nodeLabel(t, false)}];`);
      }
    }
    lines.push('  }');
  }
  // tables outside the view that are referenced from inside it: small grey stubs
  const stubs = new Set();
  const edges = [];
  for (const t of Object.values(tables)) {
    for (const fk of t.fks) {
      const childIn = inView.has(t.name), parentIn = inView.has(fk.ref_table);
      if (!childIn && !parentIn) continue;
      if (!childIn) stubs.add(t.name);
      if (!parentIn) stubs.add(fk.ref_table);
      edges.push(edgeFor(t, fk, endpoint(t.name), endpoint(fk.ref_table), conceptual));
    }
  }
  for (const s of stubs) lines.push(`  "${s}" [label=${nodeLabel(tables[s], true)}];`);
  lines.push(...edges.map((e) => '  ' + e), '}');
  return lines.join('\n');
}

// ERD.md: the same model as a Mermaid diagram, which GitHub draws inside the Markdown file.
function mermaid(tables) {
  const out = ['erDiagram'];
  for (const g of GROUPS) {
    for (const name of g.tables) {
      const t = tables[name];
      const fkCols = new Set(t.fks.flatMap((f) => f.cols));
      out.push(`    ${name} {`);
      for (const c of t.columns) {
        const type = shortType(c).replace(/\(.*\)/, '').trim();
        const keys = [t.pk.includes(c.column_name) && 'PK', fkCols.has(c.column_name) && 'FK'].filter(Boolean).join(', ');
        out.push(`        ${type} ${c.column_name}${keys ? ' ' + keys : ''}`);
      }
      out.push('    }');
    }
  }
  for (const t of Object.values(tables)) {
    for (const fk of t.fks) {
      const col = fk.cols[0];
      const c = t.columns.find((x) => x.column_name === col);
      const uniqueChild = (t.pk.length === 1 && t.pk[0] === col) || t.uniques.some((u) => u.length === 1 && u[0] === col);
      const parent = c.is_nullable === 'NO' ? '||' : '|o';
      const child = uniqueChild ? 'o|' : 'o{';
      const line = c.is_nullable === 'NO' ? '--' : '..';
      out.push(`    ${fk.ref_table} ${parent}${line}${child} ${t.name} : "${col}"`);
    }
  }
  return [
    '# ERD (Mermaid)',
    '',
    'The logical data model of `schema.sql`, drawn by GitHub from the code below. It is generated from the',
    'database catalog by `_build/erd.js`, like `erd.svg` / `erd.png`. Solid line = required foreign key,',
    'dashed line = optional one. The full explanation is in [Database_Design.md](Database_Design.md).',
    '',
    '```mermaid',
    ...out,
    '```',
    '',
  ].join('\n');
}

(async () => {
  const tables = await catalog();
  fs.writeFileSync(path.join(OUT, 'ERD.md'), mermaid(tables));
  console.log('wrote 03_Database_Design/ERD.md');
  const graphviz = await Graphviz.load();
  const views = { erd_conceptual: { groups: GROUPS.map((g) => g.id), rankdir: 'LR', conceptual: true }, ...VIEWS };
  for (const [file, view] of Object.entries(views)) {
    const src = dot(tables, view, !!view.conceptual);
    fs.writeFileSync(path.join(__dirname, 'tmp', `${file}.dot`), src);
    fs.writeFileSync(path.join(OUT, `${file}.svg`), graphviz.dot(src));
    console.log(`wrote 03_Database_Design/${file}.svg`);
  }
  console.log(`tables: ${Object.keys(tables).length}`);
})().catch((e) => { console.error(e); process.exit(1); });
