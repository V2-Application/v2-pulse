// Supabase Edge Function: snowflake-sync (TaskTrackerKarma -> Snowflake V2RETAIL.KARMA)
// Nightly Supabase(Postgres) -> Snowflake sync. Creds loaded from Vault via get_sync_secrets().
// 2026-12-24 hardening:
//  (1) a timed-out page read is retried with a smaller page;
//  (2) a full load goes into a <target>__LOAD staging table and replaces the live table only after every page
//      arrived, so a failed run keeps yesterday's data;
//  (3) continuation calls go through public.snowflake_sync_chain (pg_net, 120s) instead of a nested fetch;
//  (4) an edge worker gets ~2s of CPU and was killed without a trace ("CPU Time exceeded") after ~65k rows.
//      Each worker now stops as 'paused' after WORKER_CHAR_BUDGET of payload and saves where it is in
//      snowflake_sync_logs.resume; public.snowflake_sync_watchdog() (pg_cron, every 20s) re-posts paused / dead runs.
//      A spent worker stays warm and would keep receiving those posts, so once idle it retires itself (retireWorker).
import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const SB_URL = Deno.env.get("SUPABASE_URL")!;
const SB_SERVICE = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const FN_URL = `${SB_URL}/functions/v1/snowflake-sync`;
const TIME_BUDGET_MS = 35_000;
const FINALIZE_RESERVE_MS = 25_000;
// JSON characters this worker may push to Snowflake before it must hand over (measured: ~35ms CPU per 1M chars).
const WORKER_CHAR_BUDGET = 32_000_000;
let workerChars = 0;
let active = 0;          // requests this worker is serving right now
let retiring = false;
const sb = createClient(SB_URL, SB_SERVICE);

// The platform recycles a worker only when its CPU allowance is used up. A worker that has spent its budget has saved
// everything and answered, so it uses up the rest on purpose: the next post then starts on a fresh worker.
function retireWorker() {
  if (retiring) return;
  retiring = true;
  setTimeout(() => {
    if (active > 0) { retiring = false; return; }
    let x = 0;
    while (true) { x += Math.sqrt(x + 1); }
  }, 400);
}

let CFG: any = null;
async function loadCfg() {
  if (CFG) return CFG;
  const { data, error } = await sb.rpc("get_sync_secrets");
  if (error) throw new Error(`get_sync_secrets: ${error.message}`);
  const creds = typeof data.creds === "string" ? JSON.parse(data.creds) : data.creds;
  CFG = {
    host: creds.host, account: creds.account, user: creds.user, role: creds.role,
    warehouse: creds.warehouse, database: creds.database, schema: creds.schema,
    fp: creds.pubkey_fp, privateKey: creds.private_key, shared: data.shared,
  };
  return CFG;
}

function b64url(buf: ArrayBuffer | Uint8Array): string {
  const b = buf instanceof Uint8Array ? buf : new Uint8Array(buf);
  const s = btoa(String.fromCharCode(...b));
  return s.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
function pemToDer(pem: string): Uint8Array {
  const body = pem.replace(/-----BEGIN [^-]+-----/, "").replace(/-----END [^-]+-----/, "").replace(/\s+/g, "");
  const raw = atob(body);
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
}
let jwtCache: { token: string; exp: number } | null = null;
async function getJwt(): Promise<string> {
  const now = Math.floor(Date.now() / 1000);
  if (jwtCache && jwtCache.exp - 120 > now) return jwtCache.token;
  const iss = `${CFG.account}.${CFG.user}.${CFG.fp}`;
  const sub = `${CFG.account}.${CFG.user}`;
  const exp = now + 3600;
  const header = b64url(new TextEncoder().encode(JSON.stringify({ alg: "RS256", typ: "JWT" })));
  const payload = b64url(new TextEncoder().encode(JSON.stringify({ iss, sub, iat: now, exp })));
  const signingInput = `${header}.${payload}`;
  const key = await crypto.subtle.importKey("pkcs8", pemToDer(CFG.privateKey), { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["sign"]);
  const sig = await crypto.subtle.sign("RSASSA-PKCS1-v1_5", key, new TextEncoder().encode(signingInput));
  const token = `${signingInput}.${b64url(sig)}`;
  jwtCache = { token, exp };
  return token;
}

// opts.timeout = Snowflake statement timeout (s); opts.pollSecs = how long to wait for an async (202) statement;
// opts.mustFinish = throw when the statement is still running after pollSecs (default: return what we have, as before).
async function sfExec(statement: string, bindings?: Record<string, { type: string; value: string }>, opts?: { timeout?: number; pollSecs?: number; mustFinish?: boolean }): Promise<any> {
  const jwt = await getJwt();
  const body: any = { statement, timeout: opts?.timeout ?? 40, database: CFG.database, schema: CFG.schema, warehouse: CFG.warehouse, role: CFG.role };
  if (bindings) body.bindings = bindings;
  let resp = await fetch(`https://${CFG.host}/api/v2/statements`, {
    method: "POST",
    headers: { "Authorization": `Bearer ${jwt}`, "X-Snowflake-Authorization-Token-Type": "KEYPAIR_JWT", "Content-Type": "application/json", "Accept": "application/json" },
    body: JSON.stringify(body),
  });
  let json = await resp.json();
  if (resp.status === 202 && json.statementHandle) {
    const polls = opts?.pollSecs ?? 20;
    for (let i = 0; i < polls; i++) {
      await new Promise((r) => setTimeout(r, 1000));
      const jwt2 = await getJwt();
      const pr = await fetch(`https://${CFG.host}/api/v2/statements/${json.statementHandle}`, { headers: { "Authorization": `Bearer ${jwt2}`, "X-Snowflake-Authorization-Token-Type": "KEYPAIR_JWT", "Accept": "application/json" } });
      if (pr.status !== 202) { json = await pr.json(); resp = pr; break; }
      await pr.body?.cancel();
    }
    if (resp.status === 202 && opts?.mustFinish) throw new Error(`Snowflake statement still running after ${polls}s: ${statement.slice(0, 120)}`);
  }
  if (!resp.ok) throw new Error(`Snowflake ${resp.status}: ${JSON.stringify(json).slice(0, 500)}`);
  return json;
}

const colCache: Record<string, any[]> = {};
function castFor(dt: string, p: number | null, s: number | null): string {
  switch ((dt || "").toUpperCase()) {
    case "TEXT": case "VARCHAR": case "STRING": case "CHARACTER": return "::STRING";
    case "NUMBER": case "DECIMAL": case "NUMERIC": return `::NUMBER(${p ?? 38},${s ?? 0})`;
    case "FLOAT": case "DOUBLE": case "REAL": return "::FLOAT";
    case "BOOLEAN": return "::BOOLEAN";
    case "TIMESTAMP_TZ": case "TIMESTAMP_LTZ": return "::TIMESTAMP_TZ";
    case "TIMESTAMP_NTZ": case "DATETIME": case "TIMESTAMP": return "::TIMESTAMP_NTZ";
    case "DATE": return "::DATE";
    case "TIME": return "::TIME";
    case "ARRAY": return "::ARRAY";
    case "VARIANT": case "OBJECT": return "";
    default: return "::STRING";
  }
}
async function targetCols(table: string): Promise<any[]> {
  if (colCache[table]) return colCache[table];
  const r = await sfExec(`SELECT COLUMN_NAME, DATA_TYPE, NUMERIC_PRECISION, NUMERIC_SCALE FROM ${CFG.database}.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='${CFG.schema}' AND TABLE_NAME='${table.toUpperCase()}' ORDER BY ORDINAL_POSITION`);
  const rows = (r.data ?? []).map((row: any[]) => ({ name: row[0], dt: row[1], p: row[2] == null ? null : Number(row[2]), s: row[3] == null ? null : Number(row[3]) }));
  colCache[table] = rows;
  return rows;
}

function bareTarget(t: string): string { return (t.split(".").pop() ?? t).replace(/^"|"$/g, ""); }
// V2RETAIL.KARMA."YES_NO_REPORT" -> V2RETAIL.KARMA."YES_NO_REPORT__LOAD"
function stagingName(t: string): string { return t.endsWith('"') ? `${t.slice(0, -1)}__LOAD"` : `${t}__LOAD`; }

// Columns always come from the live target; `into` is the live target or its staging copy (same columns).
// Returns the size of the JSON payload, which is what the worker's CPU budget is counted in.
async function mergePage(cfg: any, rows: any[], into: string): Promise<number> {
  const ek = cfg.exact_keys === true;
  const cols = await targetCols(bareTarget(cfg.target_table));
  const pk = cfg.pk_cols.split(",").map((x: string) => x.trim());
  const pkSf = pk.map((p: string) => ek ? p : p.toUpperCase());
  const pkSet = new Set(pkSf);
  const jkey = (n: string) => ek ? n : n.toLowerCase();
  const sel = cols.map((c) => `f.value:"${jkey(c.name)}"${castFor(c.dt, c.p, c.s)} AS "${c.name}"`).join(",\n    ");
  const on = pkSf.map((p: string) => `t."${p}"=s."${p}"`).join(" AND ");
  const upd = cols.filter((c) => !pkSet.has(c.name)).map((c) => `t."${c.name}"=s."${c.name}"`).join(", ");
  const insCols = cols.map((c) => `"${c.name}"`).join(", ");
  const insVals = cols.map((c) => `s."${c.name}"`).join(", ");
  const stmt = `MERGE INTO ${into} t USING ( SELECT ${sel} FROM TABLE(FLATTEN(input => PARSE_JSON(?))) f ) s ON ${on} WHEN MATCHED THEN UPDATE SET ${upd} WHEN NOT MATCHED THEN INSERT (${insCols}) VALUES (${insVals})`;
  const payload = JSON.stringify(rows);
  await sfExec(stmt, { "1": { type: "TEXT", value: payload } });
  return payload.length;
}

async function readPageOnce(cfg: any, cursor: any, limit: number): Promise<any[]> {
  const wm = cfg.watermark_column;
  const pk = cfg.pk_cols.split(",")[0].trim();
  let q = sb.from(cfg.source_table).select("*").limit(limit);
  if (cfg.load_type === "incremental" && wm) {
    q = q.order(wm, { ascending: true }).order(pk, { ascending: true });
    if (cursor?.wm != null) { q = q.or(`${wm}.gt.${cursor.wm},and(${wm}.eq.${cursor.wm},${pk}.gt.${cursor.pk})`); }
    else if (cfg.last_watermark != null) { q = q.gte(wm, cfg.last_watermark); }
  } else {
    q = q.order(pk, { ascending: true });
    if (cursor?.pk != null) q = q.gt(pk, cursor.pk);
  }
  const { data, error } = await q;
  if (error) throw new Error(`read ${cfg.source_table}: ${error.message}`);
  return data ?? [];
}

// A page read runs under PostgREST's 8s statement timeout. On any read error retry with half the page (down to 500 rows).
// Returns the rows and the limit that was used, so the caller can tell a short last page from a shrunken one.
async function readPage(cfg: any, cursor: any): Promise<{ rows: any[]; limit: number }> {
  let limit = cfg.page_size;
  let lastErr: Error | null = null;
  for (let attempt = 0; attempt < 5; attempt++) {
    try { return { rows: await readPageOnce(cfg, cursor, limit), limit }; }
    catch (e) {
      lastErr = e as Error;
      limit = Math.max(500, Math.floor(limit / 2));
      await new Promise((r) => setTimeout(r, 1500 * (attempt + 1)));
    }
  }
  throw new Error(`${lastErr?.message ?? "read failed"} (after 5 attempts)`);
}

async function logStart(runId: string, table: string, cont: boolean): Promise<string> {
  const { data } = await sb.from("snowflake_sync_logs").insert({ run_id: runId, source_table: table, status: "running", continuation: cont }).select("id").single();
  return data!.id;
}

// Result: done | handed over at the time limit (chain = true: post the continuation now) | paused because this worker's
// CPU budget is spent (chain = false: the watchdog posts it, by then to a fresh worker).
async function processTable(cfg: any, runId: string, cursorIn: any, rowsSoFar: number, deadline: number, stagedIn: boolean, queue: string[]) {
  const wm = cfg.watermark_column, pkc = cfg.pk_cols.split(",")[0].trim();
  const logId = await logStart(runId, cfg.source_table, cursorIn != null);
  const full = cfg.load_type === "full";
  let cursor = cursorIn, rows = rowsSoFar, wmTo: string | null = cfg.last_watermark ?? null;
  let staged = stagedIn === true;
  const stg = stagingName(cfg.target_table);
  try {
    if (cursorIn == null && cfg.create_ddl) { await sfExec(cfg.create_ddl); }
    if (full && cursorIn == null) {
      // Load into a staging copy; the live table is replaced only once everything has arrived.
      try { await sfExec(`CREATE OR REPLACE TABLE ${stg} LIKE ${cfg.target_table}`); staged = true; }
      catch (_e) { staged = false; await sfExec(`TRUNCATE TABLE IF EXISTS ${cfg.target_table}`); }   // old behaviour
    }
    const into = full && staged ? stg : cfg.target_table;
    const handOver = async (status: "running" | "paused") => {
      const resume = { runId, tables: queue, cursor, rowsSoFar: rows, staged };
      await sb.from("snowflake_sync_logs").update({ rows_read: rows, rows_loaded: rows, status, watermark_to: wmTo, resume }).eq("id", logId);
      return { done: false, chain: status === "running", resume, rowsSoFar: rows };
    };
    if (!cursor?.finalize) {
      while (true) {
        if (workerChars >= WORKER_CHAR_BUDGET) return await handOver("paused");
        if (Date.now() > deadline) return await handOver("running");
        const { rows: page, limit } = await readPage(cfg, cursor);
        if (page.length === 0) break;
        workerChars += await mergePage(cfg, page, into);
        rows += page.length;
        const last = page[page.length - 1];
        cursor = wm ? { wm: last[wm], pk: last[pkc] } : { pk: last[pkc] };
        if (wm && last[wm] != null) wmTo = String(last[wm]);
        if (page.length < limit) break;
      }
      // The swap can take a while on a big table: give it an invocation of its own unless plenty of time is left.
      if (full && staged && Date.now() > deadline - FINALIZE_RESERVE_MS) { cursor = { finalize: true }; return await handOver("running"); }
    }
    if (full && staged) {
      await sfExec(`INSERT OVERWRITE INTO ${cfg.target_table} SELECT * FROM ${stg}`, undefined, { timeout: 300, pollSecs: 90, mustFinish: true });
      try { await sfExec(`DROP TABLE IF EXISTS ${stg}`); } catch (_e) { /* next run replaces it */ }
    }
    if (cfg.load_type === "incremental" && wm && wmTo != null) {
      await sb.from("snowflake_sync_config").update({ last_watermark: wmTo, last_status: "success", last_run_at: new Date().toISOString() }).eq("source_table", cfg.source_table);
    } else {
      await sb.from("snowflake_sync_config").update({ last_status: "success", last_run_at: new Date().toISOString() }).eq("source_table", cfg.source_table);
    }
    await sb.from("snowflake_sync_logs").update({ rows_read: rows, rows_loaded: rows, status: "success", ended_at: new Date().toISOString(), watermark_to: wmTo }).eq("id", logId);
    return { done: true, chain: false, resume: null, rowsSoFar: rows };
  } catch (e) {
    const msg = (e as Error).message ?? String(e);
    await sb.from("snowflake_sync_logs").update({ status: "error", error_text: msg.slice(0, 4000), ended_at: new Date().toISOString(), rows_read: rows }).eq("id", logId);
    await sb.from("snowflake_sync_config").update({ last_status: "error", last_run_at: new Date().toISOString() }).eq("source_table", cfg.source_table);
    throw e;
  }
}

// Hand the rest of the work to a fresh invocation. pg_net (via public.snowflake_sync_chain) sends it from the database,
// so this invocation can end at once; the direct fetch is only a fallback.
async function selfChain(body: any) {
  const { error } = await sb.rpc("snowflake_sync_chain", { p_body: body });
  if (!error) return;
  await fetch(FN_URL, { method: "POST", headers: { "Content-Type": "application/json", "Authorization": `Bearer ${SB_SERVICE}`, "x-sync-secret": CFG.shared }, body: JSON.stringify(body) });
}

async function handle(req: Request): Promise<Response> {
  await loadCfg();
  if (req.headers.get("x-sync-secret") !== CFG.shared) return new Response("unauthorized", { status: 401 });
  const deadline = Date.now() + TIME_BUDGET_MS;
  let body: any = {};
  try { body = await req.json(); } catch { /* empty */ }
  const runId: string = body.runId ?? crypto.randomUUID();
  let queue: string[] = body.tables;
  if (!queue) {
    try { await sb.rpc("sync_autoregister"); } catch (_e) { /* no-op here */ }
    const { data } = await sb.from("snowflake_sync_config").select("source_table").eq("enabled", true).order("source_table");
    queue = (data ?? []).map((r: any) => r.source_table);
  }
  let cursor = body.cursor ?? null;
  let rowsSoFar = body.rowsSoFar ?? 0;
  let staged = body.staged === true;
  const results: any[] = [];
  const json = (o: any) => new Response(JSON.stringify(o), { status: 200, headers: { "Content-Type": "application/json" } });
  // This worker has no CPU left: park the request untouched; the watchdog posts it again within 20s.
  if (workerChars >= WORKER_CHAR_BUDGET && queue.length > 0) {
    await sb.from("snowflake_sync_logs").insert({ run_id: runId, source_table: queue[0], status: "paused", continuation: cursor != null, rows_read: rowsSoFar || null,
      resume: { runId, tables: queue, cursor, rowsSoFar, staged }, error_text: "worker CPU budget spent; parked for the watchdog" });
    return json({ runId, parked: true });
  }
  while (queue.length > 0) {
    const table = queue[0];
    const { data: cfgRows } = await sb.from("snowflake_sync_config").select("*").eq("source_table", table).single();
    const cfg = cfgRows as any;
    if (!cfg || !cfg.enabled) { queue.shift(); cursor = null; rowsSoFar = 0; staged = false; continue; }
    let out;
    try { out = await processTable(cfg, runId, cursor, rowsSoFar, deadline, staged, queue); }
    catch (e) {
      results.push({ table, status: "error", error: (e as Error).message });
      queue.shift(); cursor = null; rowsSoFar = 0; staged = false;
      if (Date.now() > deadline && queue.length > 0) { await selfChain({ runId, tables: queue }); return json({ runId, chained: true, results }); }
      continue;
    }
    if (!out.done) {
      if (out.chain) await selfChain(out.resume);
      results.push({ table, status: out.chain ? "continued" : "paused", rows: out.rowsSoFar });
      return json({ runId, chained: out.chain, results });
    }
    results.push({ table, status: "done", rows: out.rowsSoFar });
    queue.shift(); cursor = null; rowsSoFar = 0; staged = false;
    if (Date.now() > deadline && queue.length > 0) { await selfChain({ runId, tables: queue }); return json({ runId, chained: true, results }); }
  }
  return json({ runId, complete: true, results });
}

Deno.serve(async (req) => {
  active++;
  try { return await handle(req); }
  finally {
    active--;
    if (workerChars >= WORKER_CHAR_BUDGET) retireWorker();
  }
});
