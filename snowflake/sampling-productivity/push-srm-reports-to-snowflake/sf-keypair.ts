/**
 * Snowflake SQL API with key-pair auth (RS256 JWT) for SRM's WRITE pushes. 11-Nov-2026.
 *
 * Replaces the Lovable connector gateway (connector-gateway.lovable.dev/snowflake), whose Snowflake OAuth
 * token expired on 10-Nov-2026 (401, code 390318) and cannot be renewed without the connector owner. The
 * statements, load tables, count gates and publish steps are unchanged; only the transport and identity
 * changed: user SRM_SVC (the same key the read syncs use, secret SNOWFLAKE_PRIVATE_KEY), role SRM_PUSH_RW
 * (write grants on the push targets only; see reports/2026-11-11_snowflake_push_role_grants.sql).
 *
 * This file is copied into each push function on purpose (push-tna-report-to-snowflake,
 * push-po-date-revisions-to-snowflake, push-asn-report-to-snowflake, push-store-roi-refs-sf): a change
 * under supabase/functions/_shared makes prod.yml redeploy every function. Keep the copies identical; move
 * it into _shared the next time _shared changes for another reason.
 *
 * Returns the SQL API response for the first result partition, the same JSON shape the gateway returned
 * ({ data: [[...]], resultSetMetaData, ... }), so callers reading res.data[0][0] are unchanged.
 */
const SF_HOST = "a3121383155871-hh80816.snowflakecomputing.com";
const SF_ACCOUNT = "A3121383155871-HH80816";
const SF_USER = "SRM_SVC";
const SF_KEY_FP = "SHA256:Eqhjtf9Cnjs1ECbNb/6VhUZqp/ISXOHPTM0EA9vnWq0=";
const SF_PUSH_ROLE = "SRM_PUSH_RW";
const POLL_INTERVAL_MS = 2000;

const b64urlBytes = (b: Uint8Array): string => btoa(String.fromCharCode(...b)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const b64urlText = (s: string): string => btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");

function pemToDer(pem: string): Uint8Array<ArrayBuffer> {
  const body = pem.replace(/-----[^-]+-----/g, "").replace(/\s+/g, "");
  const raw = atob(body);
  const out = new Uint8Array(new ArrayBuffer(raw.length));
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out;
}

let jwtCache: { token: string; exp: number } | null = null;

/** Key-pair JWT, reused for 50 minutes (valid for 60). */
async function sfJwt(): Promise<string> {
  const nowS = Math.floor(Date.now() / 1000);
  if (jwtCache && jwtCache.exp - 600 > nowS) return jwtCache.token;
  const pem = Deno.env.get("SNOWFLAKE_PRIVATE_KEY");
  if (!pem || !pem.includes("PRIVATE KEY")) throw new Error("SNOWFLAKE_PRIVATE_KEY is not set");
  const account = Deno.env.get("SNOWFLAKE_ACCOUNT") ?? SF_ACCOUNT;
  const user = Deno.env.get("SNOWFLAKE_USER") ?? SF_USER;
  const fp = Deno.env.get("SNOWFLAKE_PUBLIC_KEY_FP") ?? SF_KEY_FP;
  const key = await crypto.subtle.importKey("pkcs8", pemToDer(pem), { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["sign"]);
  const input = `${b64urlText(JSON.stringify({ alg: "RS256", typ: "JWT" }))}.${
    b64urlText(JSON.stringify({ iss: `${account}.${user}.${fp}`, sub: `${account}.${user}`, iat: nowS, exp: nowS + 3600 }))}`;
  const sig = new Uint8Array(await crypto.subtle.sign("RSASSA-PKCS1-v1_5", key, new TextEncoder().encode(input)));
  jwtCache = { token: `${input}.${b64urlBytes(sig)}`, exp: nowS + 3600 };
  return jwtCache.token;
}

export interface SfTarget { database: string; schema: string; warehouse: string; timeoutS: number }

/** One statement; a 202 (still running) is polled until it finishes or its own timeout passes. */
export async function sfStatement(
  target: SfTarget, statement: string, bindings?: Record<string, { type: string; value: string }>,
): Promise<any> {
  const url = `https://${Deno.env.get("SNOWFLAKE_HOST") ?? SF_HOST}/api/v2/statements`;
  const headers = {
    Authorization: `Bearer ${await sfJwt()}`,
    "X-Snowflake-Authorization-Token-Type": "KEYPAIR_JWT",
    "Content-Type": "application/json",
    Accept: "application/json",
  };
  const body: Record<string, unknown> = {
    statement, warehouse: target.warehouse, database: target.database, schema: target.schema,
    role: Deno.env.get("SNOWFLAKE_PUSH_ROLE") ?? SF_PUSH_ROLE, timeout: target.timeoutS,
  };
  if (bindings) body.bindings = bindings;
  const res = await fetch(url, { method: "POST", headers, body: JSON.stringify(body) });
  const text = await res.text();
  if (!res.ok && res.status !== 202) throw new Error(`Snowflake ${res.status}: ${text.slice(0, 500)}`);
  let payload: any = JSON.parse(text);
  if (res.status === 202 || payload?.code === "333334") {
    const handle = payload?.statementHandle;
    if (!handle) throw new Error(`Snowflake 202 without a statement handle: ${text.slice(0, 300)}`);
    const maxPolls = Math.ceil((target.timeoutS * 1000) / POLL_INTERVAL_MS) + 10;
    for (let i = 0; ; i++) {
      if (i >= maxPolls) throw new Error(`Snowflake statement ${handle} still running after ${target.timeoutS} s`);
      await new Promise((r) => setTimeout(r, POLL_INTERVAL_MS));
      const pr = await fetch(`${url}/${handle}`, { headers });
      const pt = await pr.text();
      if (pr.status === 200) { payload = JSON.parse(pt); break; }
      if (pr.status !== 202) throw new Error(`Snowflake poll ${pr.status}: ${pt.slice(0, 500)}`);
    }
  }
  return payload;
}
