// Pure: turn the query builder's choices into one read-only SELECT. Unit tested.
export const OPS = [["=", "is"], ["<>", "is not"], [">", "is more than"], [">=", "is at least"], ["<", "is less than"], ["<=", "is at most"], ["LIKE", "contains"], ["IS NULL", "is empty"], ["IS NOT NULL", "is not empty"]];
export const AGGS = [["", "As is"], ["SUM", "Total"], ["AVG", "Average"], ["COUNT", "Count"], ["MIN", "Lowest"], ["MAX", "Highest"]];
export const RUN_VALUES = [["temp_prov_tin", "the provider (TIN)"], ["temp_cntrct_id", "the contract id"], ["temp_cntrct_nm", "the contract name"], ["msrmnt_prd_strt_dt", "the period start"], ["cntrct_seq_nbr", "the contract number"]];

const IDENT = /^[A-Za-z_][A-Za-z0-9_$]*$/;
const quote = (v) => "'" + String(v).replace(/'/g, "''") + "'";

/** One WHERE condition: {col, op, mode: 'text'|'number'|'run', value}. A run value becomes '{name}', which the engine binds. */
export function condition(c) {
  if (!IDENT.test(c.col)) throw new Error("Pick a column for each condition.");
  if (c.op === "IS NULL" || c.op === "IS NOT NULL") return `${c.col} ${c.op}`;
  if (c.mode === "run") return `${c.col} ${c.op} '{${c.value}}'`;
  if (c.mode === "number") { if (!Number.isFinite(Number(c.value)) || String(c.value).trim() === "") throw new Error(`${c.col}: enter a number.`); return `${c.col} ${c.op} ${Number(c.value)}`; }
  const text = c.op === "LIKE" ? `%${c.value}%` : c.value;
  return `${c.col} ${c.op} ${quote(text)}`;
}

/**
 * m = { schema, table, cols: [{name, agg, alias}], where: [...], order: {col, dir}, limit }
 * Columns with an aggregate make every other column a GROUP BY column.
 */
export function buildSql(m) {
  if (!m.table) return "";
  if (!IDENT.test(m.table) || !IDENT.test(m.schema || "X")) throw new Error("Bad table name.");
  const cols = m.cols || [];
  if (!cols.length) return "";
  const grouped = cols.some((c) => c.agg);
  const label = (c) => c.alias && IDENT.test(c.alias) ? c.alias : c.agg ? `${c.name}_${c.agg}` : "";
  const expr = (c) => { if (!IDENT.test(c.name)) throw new Error("Bad column name."); const e = c.agg ? (c.agg === "COUNT" ? `COUNT(${c.name})` : `${c.agg}(${c.name})`) : c.name, a = label(c); return a && a !== e ? `${e} AS ${a}` : e; };
  const lines = ["SELECT " + cols.map(expr).join(", "), `FROM {db_name}.${m.schema}.${m.table}`];
  const conds = (m.where || []).map(condition);
  if (conds.length) lines.push("WHERE " + conds.join("\n  AND "));
  if (grouped) { const g = cols.filter((c) => !c.agg).map((c) => c.name); if (g.length) lines.push("GROUP BY " + g.join(", ")); }
  if (m.order && m.order.col) { const o = cols.find((c) => c.name === m.order.col || label(c) === m.order.col); if (o) lines.push(`ORDER BY ${grouped && o.agg ? label(o) || expr(o) : o.name} ${m.order.dir === "DESC" ? "DESC" : "ASC"}`); }
  if (m.limit) lines.push("LIMIT " + Math.max(1, Math.min(10000, Math.floor(Number(m.limit)) || 1)));
  return lines.join("\n");
}

/** Pre-made conditions the user can add with one click, based on the columns the table really has. */
export function quickConditions(columns) {
  const names = columns.map((c) => c.name), out = [];
  const tin = names.find((n) => /PROV_TIN$/.test(n)); if (tin) out.push({ label: "Only the provider being reported", c: { col: tin, op: "=", mode: "run", value: "temp_prov_tin" } });
  const ctr = names.find((n) => n === "CNTRCT_ID"); if (ctr) out.push({ label: "Only the contract being drawn", c: { col: ctr, op: "=", mode: "run", value: "temp_cntrct_id" } });
  return out;
}
