// In-memory implementation of docs/api-phase0.md for `npm run dev:mock`.
// Loaded only via dynamic import when VITE_MOCK=1, so it never reaches the production bundle.
import type { AccessLog, ActionLog, Folder, FolderItem, ImportNode, Report } from "../api/types";
import * as F from "./fixtures";

type Res = { status: number; body: unknown };
const ok = (body: unknown, status = 200): Res => ({ status, body });
const problem = (status: number, title: string, detail?: string): Res => ({ status, body: { type: "about:blank", title, status, detail, trace_id: "mock-" + Math.random().toString(16).slice(2, 10) } });
const env = (data: unknown, meta: Record<string, unknown> = {}, next_cursor: string | null = null) => ok({ data, meta: { as_of: F.iso(30), freshness: "ok", ...meta }, next_cursor });
const delay = (ms: number) => new Promise((r) => setTimeout(r, ms));

let signedIn = true;
let seq = 1000;
const nid = (p: string) => `${p}-${++seq}`;
const pinned = new Set(F.PORTALS.filter((p) => p.pinned).map((p) => p.id));
const recent: string[] = ["p-2", "p-4"];
const deptMap: Record<string, { name: string; code: string | null; n: number }> = {
  "11": { name: "STORE OPERATIONS", code: "RETAIL_OPS", n: 12890 },
  "14": { name: "WAREHOUSE", code: "WAREHOUSE", n: 2163 },
  "21": { name: "HUMAN RESOURCE", code: "HR", n: 38 },
  "27": { name: "MIS", code: null, n: 22 },
  "31": { name: "BUYING", code: null, n: 41 },
  "35": { name: "ACCOUNTS", code: "FINANCE", n: 64 },
  "40": { name: "VISUAL MERCHANDISING", code: null, n: 17 },
};

// ---- logs ----
const ACTIONS: ActionLog[] = [];
const ACCESS: AccessLog[] = [];
const people = [
  ["V23375", "Nikhil"],
  ["V21781", "Dipankor Hajarika"],
  ["V30112", "Store Manager (demo)"],
  ["V13915", "Khushal Kumar"],
];
const actionNames = ["auth.login", "portal.open", "report.open", "report.export", "user.role.grant", "folder.create", "auth.login", "dataset.refresh"];
for (let i = 0; i < 140; i++) {
  const [ec, nm] = people[i % people.length];
  const rid = `req-${(5000 + Math.floor(i / 2)).toString(16)}`;
  const action = actionNames[i % actionNames.length];
  ACTIONS.push({
    id: `a-${i}`,
    ts: F.iso(i * 9 + 2),
    actor_emp_code: ec,
    actor_name: nm,
    action,
    outcome: i % 17 === 0 ? "denied" : i % 23 === 0 ? "failed" : "ok",
    object_type: action.split(".")[0],
    object_id: action === "portal.open" ? "report-portal" : action === "user.role.grant" ? "V30112" : null,
    ip: `192.168.151.${40 + (i % 30)}`,
    user_agent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/141",
    details: action === "user.role.grant" ? { role_code: "AREA_MGR", reason: "Cluster R5-01 cover", valid_to: "2026-11-30" } : { via: "web" },
    request_id: rid,
  });
  ACCESS.push({
    id: `v-${i}`,
    ts: F.iso(i * 9 + 2),
    actor_emp_code: ec,
    actor_name: nm,
    kind: i % 3 === 0 ? "page" : "api",
    method: i % 3 === 0 ? null : i % 5 === 0 ? "POST" : "GET",
    path: i % 3 === 0 ? ["/", "/portals", "/reports", "/control-tower"][i % 4] : ["/api/v1/home", "/api/v1/portals", "/api/v1/reports/tree", "/api/v1/admin/users"][i % 4],
    query: i % 4 === 2 ? "tree=central" : null,
    status: i % 3 === 0 ? null : i % 17 === 0 ? 403 : i % 29 === 0 ? 500 : 200,
    ms: 20 + ((i * 37) % 400),
    ip: `192.168.151.${40 + (i % 30)}`,
    user_agent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/141",
    request_id: rid,
  });
}
const logAction = (action: string, object_type: string | null, object_id: string | null, details: Record<string, unknown> = {}, outcome = "ok") =>
  ACTIONS.unshift({ id: nid("a"), ts: new Date().toISOString(), actor_emp_code: F.ME.user.emp_code, actor_name: F.ME.user.display_name, action, outcome, object_type, object_id, ip: "127.0.0.1", user_agent: navigator.userAgent, details, request_id: nid("req") });

function inRange(ts: string, from?: string | null, to?: string | null) {
  const d = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date(ts));
  return (!from || d >= from) && (!to || d <= to);
}

function page<T>(rows: T[], cursor: string | null, limit: number) {
  const start = cursor ? Number(cursor) : 0;
  const slice = rows.slice(start, start + limit);
  return { slice, next: start + limit < rows.length ? String(start + limit) : null };
}

function toCsv(rows: Record<string, unknown>[]): string {
  if (!rows.length) return "";
  const cols = Object.keys(rows[0]);
  const esc = (v: unknown) => {
    const s = v == null ? "" : typeof v === "object" ? JSON.stringify(v) : String(v);
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  return [cols.join(","), ...rows.map((r) => cols.map((c) => esc(r[c])).join(","))].join("\n");
}

// ---- portals ----
const portalView = (p: (typeof F.PORTALS)[number]) => ({ ...p, pinned: pinned.has(p.id) });
const visiblePortals = () => F.PORTALS.filter((p) => p.is_active && (!p.audience_roles.length || p.audience_roles.some((r) => F.ME.roles.includes(r)))).sort((a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0));

// ---- library helpers ----
function folderOut(f: F.MockFolder): Folder {
  return {
    id: f.id,
    parent_id: f.parent_id,
    name: f.name,
    name_hi: f.name_hi ?? null,
    description: f.description ?? null,
    icon: f.icon ?? null,
    sort_order: f.sort_order,
    audience_roles: f.audience_roles,
    item_count: F.ITEMS.filter((i) => i.folder_id === f.id).length,
  };
}
function itemOut(i: F.MockItem): FolderItem {
  const r = i.report_code ? F.REPORTS.find((x) => x.code === i.report_code) : undefined;
  const p = i.portal_id ? F.PORTALS.find((x) => x.id === i.portal_id) : undefined;
  return {
    id: i.id,
    folder_id: i.folder_id,
    kind: i.kind,
    sort_order: i.sort_order,
    title: i.title,
    report: r ? { code: r.code, name: r.name, kind: r.kind, status: r.status, description: r.description, owner_dept: r.owner_dept } : null,
    portal: p ? { id: p.id, code: p.code, name: p.name, url: p.url, status: p.status } : null,
    url: i.url ?? null,
  };
}
const liveFolders = (tree: string) => F.FOLDERS.filter((f) => f.tree === tree && !f.archived);
function pathNames(folderId: string): string[] {
  const out: string[] = [];
  let f = F.FOLDERS.find((x) => x.id === folderId);
  while (f) {
    out.unshift(f.name);
    const pid: string | null = f.parent_id;
    f = pid ? F.FOLDERS.find((x) => x.id === pid) : undefined;
  }
  return out;
}
function renumber(list: { sort_order: number }[]) {
  list.forEach((x, i) => (x.sort_order = i));
}
function siblings(tree: string, parent: string | null) {
  return liveFolders(tree)
    .filter((f) => f.parent_id === parent)
    .sort((a, b) => a.sort_order - b.sort_order);
}
function descendants(id: string): F.MockFolder[] {
  const kids = F.FOLDERS.filter((f) => f.parent_id === id && !f.archived);
  return kids.flatMap((k) => [k, ...descendants(k.id)]);
}
function canEdit(tree: string) {
  return F.TREES.find((t) => t.tree === tree)?.can_edit ?? false;
}

// ---- paste-design parser (mirrors what the server is expected to do) ----
interface Parsed {
  line: number;
  path: string[];
  ref?: string;
  error?: string;
}
function splitRef(s: string): { name: string; ref?: string } {
  const i = s.lastIndexOf("|");
  if (i < 0) return { name: s.trim() };
  return { name: s.slice(0, i).trim(), ref: s.slice(i + 1).trim() };
}
function refError(ref: string): string | undefined {
  if (/^https?:\/\/\S+$/i.test(ref)) return undefined;
  const m = /^(report|portal):(\S+)$/i.exec(ref);
  if (!m) return `Unknown reference "${ref}" — use report:<code>, portal:<code> or a http(s) URL`;
  if (m[1].toLowerCase() === "report" && !F.REPORTS.some((r) => r.code === m[2].toUpperCase())) return `No report with code ${m[2]}`;
  if (m[1].toLowerCase() === "portal" && !F.PORTALS.some((p) => p.code === m[2])) return `No portal with code ${m[2]}`;
  return undefined;
}
function parseDesign(text: string): Parsed[] {
  const lines = text.replace(/\r/g, "").split("\n");
  const excel = lines.some((l) => /\S\t/.test(l) || /^\t+\S.*\t/.test(l));
  const out: Parsed[] = [];
  if (excel) {
    let prev: string[] = [];
    lines.forEach((raw, i) => {
      if (!raw.trim()) return;
      const cells = raw.split("\t").map((c) => c.trim());
      const filled: string[] = [];
      let seenValue = false;
      cells.forEach((c, j) => {
        if (!c && !seenValue) filled.push(prev[j] ?? "");
        else if (c) {
          seenValue = true;
          filled.push(c);
        }
      });
      const path = filled.filter(Boolean);
      prev = path;
      const last = splitRef(path[path.length - 1] ?? "");
      if (path.some((p) => !p)) out.push({ line: i + 1, path, error: "Blank level in the middle of a row" });
      else out.push({ line: i + 1, path: [...path.slice(0, -1), last.name], ref: last.ref });
    });
  } else {
    const stack: string[] = [];
    lines.forEach((raw, i) => {
      if (!raw.trim()) return;
      const lead = /^[\t ]*/.exec(raw)![0];
      const depth = (lead.match(/\t/g)?.length ?? 0) + Math.floor((lead.match(/ /g)?.length ?? 0) / 2);
      const { name, ref } = splitRef(raw.trim());
      if (depth > stack.length) {
        out.push({ line: i + 1, path: [...stack, name], ref, error: `Indented ${depth - stack.length} levels deeper than the line above` });
        return;
      }
      stack.length = depth;
      out.push({ line: i + 1, path: [...stack, name], ref });
      if (!ref) stack.push(name);
    });
  }
  return out;
}
function buildPreview(tree: string, target: string | null, text: string) {
  const parsed = parseDesign(text);
  const roots: ImportNode[] = [];
  const counts = { new_folders: 0, existing_folders: 0, items: 0, errors: 0 };
  const byKey = new Map<string, ImportNode>();
  for (const p of parsed) {
    let parentNodes = roots;
    let parentFolder: string | null = target;
    let existingChain = true;
    for (let d = 0; d < p.path.length; d++) {
      const name = p.path[d];
      const isLeaf = d === p.path.length - 1;
      const isItem = isLeaf && !!p.ref;
      const key = p.path.slice(0, d + 1).join("\u0001") + (isItem ? "\u0002" + p.line : "");
      let node = byKey.get(key);
      if (!node) {
        const existing: F.MockFolder | undefined = !isItem && existingChain ? liveFolders(tree).find((f) => f.parent_id === parentFolder && f.name.toLowerCase() === name.toLowerCase()) : undefined;
        const err = isLeaf ? p.error ?? (p.ref ? refError(p.ref) : undefined) : undefined;
        node = {
          line: p.line,
          depth: d,
          type: isItem ? "item" : "folder",
          name,
          ref: isItem ? p.ref : null,
          status: err ? "error" : isItem ? "new" : existing ? "existing" : "new",
          message: err ?? null,
          children: [],
        };
        if (!name) {
          node.status = "error";
          node.message = "Empty name";
        }
        byKey.set(key, node);
        parentNodes.push(node);
        if (node.status === "error") counts.errors++;
        else if (isItem) counts.items++;
        else if (node.status === "existing") counts.existing_folders++;
        else counts.new_folders++;
        parentFolder = existing ? existing.id : null;
        existingChain = !!existing;
      } else {
        const ex = liveFolders(tree).find((f) => f.parent_id === parentFolder && f.name.toLowerCase() === name.toLowerCase());
        parentFolder = ex ? ex.id : null;
        existingChain = !!ex;
      }
      if (node.type === "item" && !isLeaf) {
        node.status = "error";
        node.message = "An item cannot contain folders";
        counts.errors++;
      }
      parentNodes = node.children;
    }
  }
  return { nodes: roots, counts };
}
function applyDesign(tree: string, target: string | null, mode: string, text: string) {
  if (mode === "replace") {
    const under = target ? descendants(target) : liveFolders(tree);
    for (const f of under) f.archived = true;
    if (!target) {
      /* everything archived above */
    }
  }
  const { nodes, counts } = buildPreview(tree, target, text);
  const walk = (list: ImportNode[], parent: string | null) => {
    for (const n of list) {
      if (n.type === "item") {
        if (!parent) continue;
        const ref = n.ref ?? "";
        const m = /^(report|portal):(\S+)$/i.exec(ref);
        const item: F.MockItem = { id: nid("i"), folder_id: parent, kind: "link", sort_order: F.ITEMS.filter((i) => i.folder_id === parent).length, title: n.name };
        if (m?.[1].toLowerCase() === "report") Object.assign(item, { kind: "report", report_code: m[2].toUpperCase() });
        else if (m?.[1].toLowerCase() === "portal") Object.assign(item, { kind: "portal", portal_id: F.PORTALS.find((p) => p.code === m[2])?.id });
        else item.url = ref;
        F.ITEMS.push(item);
      } else {
        let f = liveFolders(tree).find((x) => x.parent_id === parent && x.name.toLowerCase() === n.name.toLowerCase());
        if (!f) {
          f = { id: nid("f"), tree, parent_id: parent, name: n.name, sort_order: siblings(tree, parent).length, audience_roles: [] };
          F.FOLDERS.push(f);
        }
        walk(n.children, f.id);
      }
    }
  };
  walk(nodes, target);
  logAction("library.import", "tree", tree, { mode, counts });
  return counts;
}

// ---- table report data ----
function reportRows(r: Report): Record<string, unknown>[] {
  if (r.code === "STORE_DIRECTORY") return F.STORES.map((s) => ({ ...s }));
  return Array.from({ length: 640 }, (_, i) => ({
    plant: ["DH24", "DW01", "HB05"][i % 3],
    article: String(110000000 + i * 37),
    description: ["T-SHIRT", "JEANS", "KURTA", "SAREE"][i % 4],
    qty: (i * 13) % 900,
    value_inr: Math.round(((i * 7919) % 250000) * 1.37),
  }));
}

// ----------------------------------------------------------------------------------- router
export async function handle(method: string, rawPath: string, body?: unknown): Promise<Res> {
  await delay(120 + Math.random() * 180);
  const u = new URL(rawPath, "http://mock");
  const path = u.pathname;
  const q = (k: string) => u.searchParams.get(k);
  const b = (body ?? {}) as Record<string, unknown>;
  let m: RegExpExecArray | null;

  // auth
  if (path === "/auth/providers")
    return ok({
      providers: [
        { id: "entra", label: "Sign in with Microsoft", url: "/auth/entra/login" },
        { id: "local", label: "Employee code + password" },
        { id: "dev", label: "Developer sign-in" },
      ],
    });
  if (path === "/auth/dev/users") return ok({ users: F.DEV_USERS });
  if (path === "/auth/dev/login" || path === "/auth/local/login") {
    if (path === "/auth/local/login" && b.password !== "pulse12345") return problem(401, "Sign-in failed", "Employee code or password is wrong. (Mock password: pulse12345)");
    signedIn = true;
    logAction("auth.login", "user", String(b.emp_code ?? ""), { provider: path.includes("dev") ? "dev" : "local" });
    return ok({ ok: true });
  }
  if (path === "/auth/logout") {
    signedIn = false;
    return ok({ ok: true });
  }
  if (path === "/healthz") return ok({ ok: true, db: "ok", version: "mock" });
  if (!signedIn) return problem(401, "Not signed in");

  // logging
  if (path === "/api/v1/log/view" && method === "POST") {
    ACCESS.unshift({ id: nid("v"), ts: new Date().toISOString(), actor_emp_code: F.ME.user.emp_code, actor_name: F.ME.user.display_name, kind: "page", method: null, path: String(b.path ?? ""), query: null, status: null, ms: null, ip: "127.0.0.1", user_agent: navigator.userAgent, request_id: nid("req") });
    return ok({ ok: true }, 202);
  }

  // me
  if (path === "/api/v1/me") return ok(F.ME);
  if (path === "/api/v1/me/prefs") return ok({ ok: true });
  if (path === "/api/v1/me/activity") {
    const mine = [
      ...ACTIONS.filter((a) => a.actor_emp_code === F.ME.user.emp_code).map((a) => ({ ...a, type: "action" })),
      ...ACCESS.filter((a) => a.actor_emp_code === F.ME.user.emp_code && a.kind === "page").map((a) => ({ ...a, type: "view" })),
    ].sort((x, y) => (x.ts < y.ts ? 1 : -1));
    const { slice, next } = page(mine, q("cursor"), 50);
    return env(slice, {}, next);
  }

  // portals
  if (path === "/api/v1/portals" && method === "GET") {
    const list = visiblePortals().map(portalView);
    return env(list, { categories: Array.from(new Set(list.map((p) => p.category))) });
  }
  if ((m = /^\/api\/v1\/portals\/([^/]+)\/open$/.exec(path))) {
    const p = F.PORTALS.find((x) => x.id === m![1]);
    if (!p) return problem(404, "Not found");
    recent.unshift(p.id);
    logAction("portal.open", "portal", p.code);
    return ok({ url: p.url });
  }
  if ((m = /^\/api\/v1\/portals\/([^/]+)\/pin$/.exec(path))) {
    if (method === "PUT") pinned.add(m[1]);
    else pinned.delete(m[1]);
    return ok({ ok: true });
  }

  // home
  if (path === "/api/v1/home") {
    const vis = visiblePortals();
    const counts: Record<string, number> = {};
    for (const r of F.CT_REPORTS) counts[r.status] = (counts[r.status] ?? 0) + 1;
    return ok({
      greeting_name: F.ME.user.display_name,
      alerts: [
        { severity: "red", title: "Routing Summary failed at 07:00", detail: "invalid identifier 'ROUTE_DT'", link: "/control-tower" },
        { severity: "amber", title: "GRC-PEND PO-wise is 31.5 h old", detail: "Freshness limit is 26 h", link: "/control-tower" },
        { severity: "red", title: "CCTV analytics dashboard is down", detail: "Connection refused", link: "/portals" },
      ],
      pinned_portals: vis.filter((p) => pinned.has(p.id)).map(portalView),
      recent_portals: Array.from(new Set(recent))
        .map((id) => vis.find((p) => p.id === id))
        .filter(Boolean)
        .slice(0, 4)
        .map((p) => portalView(p!)),
      datasets: F.DATASETS.map((d) => ({ code: d.code, name: d.name, freshness: d.freshness, as_of: d.as_of })),
      ct_summary: { counts, refreshed_at: F.iso(40) },
      my_scope: { label: F.ME.scope.label, store_count: F.ME.scope.store_count },
    });
  }

  // org
  if (path === "/api/v1/org/stores") {
    const s = (q("q") ?? "").toLowerCase();
    const rows = F.STORES.filter(
      (x) =>
        (!s || x.store_code.toLowerCase().includes(s) || x.store_name.toLowerCase().includes(s)) &&
        (!q("zone") || x.zone_code === q("zone")) &&
        (!q("region") || (x.region_code ?? "").includes(q("region")!)) &&
        (!q("cluster") || x.cluster_code === q("cluster")),
    );
    const { slice, next } = page(rows, q("cursor"), Number(q("limit") ?? 100));
    return env(slice, { dataset: "store_directory", as_of: F.iso(60 * 6), scope: "company" }, next);
  }

  // control tower
  if (path === "/api/v1/control-tower/summary") {
    const counts: Record<string, number> = {};
    for (const r of F.CT_REPORTS) counts[r.status] = (counts[r.status] ?? 0) + 1;
    const depts = Array.from(new Set(F.CT_REPORTS.map((r) => r.department)));
    return env(
      {
        counts_by_status: counts,
        by_department: depts.map((d) => ({ code: d, name: d, counts: F.CT_REPORTS.filter((r) => r.department === d).reduce((a, r) => ({ ...a, [r.status]: (a[r.status] ?? 0) + 1 }), {} as Record<string, number>) })),
        loads: { lanes: F.LANES },
        refreshed_at: F.iso(40),
        error: null,
      },
      { as_of: F.iso(40), dataset: "control_tower" },
    );
  }
  if (path === "/api/v1/control-tower/reports")
    return env(
      F.CT_REPORTS.filter((r) => (!q("department") || r.department === q("department")) && (!q("status") || r.status === q("status"))),
      { as_of: F.iso(40), dataset: "control_tower" },
    );
  if ((m = /^\/api\/v1\/control-tower\/reports\/([^/]+)$/.exec(path))) {
    const r = F.CT_REPORTS.find((x) => x.id === decodeURIComponent(m![1]));
    if (!r) return problem(404, "Not found");
    return env(
      { ...r, task_details: r.tasks.map((fqn) => ({ fqn, name: fqn.split(".").pop(), state: r.status === "SUSPENDED" ? "SUSPENDED" : "STARTED", health: r.status === "FAILED" ? "FAILED" : "OK", schedule_text: r.schedule_note, last_run: F.CT_DETAIL_RUNS[0], runs: F.CT_DETAIL_RUNS })) },
      { as_of: F.iso(40) },
    );
  }
  if (path === "/api/v1/control-tower/loads") return env({ lanes: F.LANES, tables: F.LOAD_TABLES }, { as_of: F.iso(40) });
  if (path === "/api/v1/control-tower/dfs") return env(F.DFS, { as_of: F.iso(40) });

  // data
  if (path === "/api/v1/data/datasets") return env(F.DATASETS);
  if ((m = /^\/api\/v1\/data\/datasets\/([^/]+)\/refresh$/.exec(path))) {
    logAction("dataset.refresh", "dataset", m[1]);
    return ok({ job_run_id: nid("jr") }, 202);
  }
  if ((m = /^\/api\/v1\/data\/datasets\/([^/]+)\/refreshes$/.exec(path))) {
    const d = F.DATASETS.find((x) => x.code === m![1]);
    return env(
      Array.from({ length: 8 }, (_, i) => ({ started_at: F.iso(60 * (i + 1) + 1), finished_at: F.iso(60 * (i + 1)), verdict: i === 0 ? d?.last_refresh?.verdict ?? "ok" : "ok", rows: d?.last_refresh?.rows, as_of: F.iso(60 * (i + 1) + 30), reason: i === 0 ? d?.last_refresh?.reason : null })),
    );
  }

  // logs (admin)
  if (path === "/api/v1/admin/logs/summary") {
    const from = q("from"),
      to = q("to");
    const a = ACTIONS.filter((x) => inRange(x.ts, from, to));
    const v = ACCESS.filter((x) => inRange(x.ts, from, to));
    const pathCount = new Map<string, number>();
    v.filter((x) => x.kind === "page").forEach((x) => pathCount.set(x.path, (pathCount.get(x.path) ?? 0) + 1));
    const actorCount = new Map<string, number>();
    [...a, ...v].forEach((x) => actorCount.set(x.actor_emp_code ?? "", (actorCount.get(x.actor_emp_code ?? "") ?? 0) + 1));
    return ok({
      actions: a.length,
      denied: a.filter((x) => x.outcome === "denied").length,
      failed: a.filter((x) => x.outcome === "failed").length,
      page_views: v.filter((x) => x.kind === "page").length,
      api_calls: v.filter((x) => x.kind === "api").length,
      active_users: new Set([...a, ...v].map((x) => x.actor_emp_code)).size,
      top_paths: Array.from(pathCount.entries()).map(([p, n]) => ({ path: p, n })).sort((x, y) => y.n - x.n),
      top_actors: Array.from(actorCount.entries())
        .map(([ec, n]) => ({ emp_code: ec, name: people.find((p) => p[0] === ec)?.[1] ?? ec, n }))
        .sort((x, y) => y.n - x.n),
    });
  }
  if (path === "/api/v1/admin/logs/actions") {
    const t = (q("action") ?? q("q") ?? "").toLowerCase();
    const rows = ACTIONS.filter(
      (x) =>
        (!q("actor") || x.actor_emp_code === q("actor")) &&
        (!t || x.action.startsWith(t)) &&
        (!q("outcome") || x.outcome === q("outcome")) &&
        (!q("object_type") || x.object_type === q("object_type")) &&
        (!q("object_id") || x.object_id === q("object_id")) &&
        (!q("request_id") || x.request_id === q("request_id")) &&
        inRange(x.ts, q("from"), q("to")),
    );
    if (q("format") === "csv") return ok(toCsv(rows as unknown as Record<string, unknown>[]));
    const { slice, next } = page(rows, q("cursor"), Number(q("limit") ?? 100));
    return env(slice, {}, next);
  }
  if (path === "/api/v1/admin/logs/access") {
    const t = (q("path") ?? "").toLowerCase();
    const rows = ACCESS.filter(
      (x) =>
        (!q("actor") || x.actor_emp_code === q("actor")) &&
        (!t || x.path.toLowerCase().includes(t)) &&
        (!q("kind") || x.kind === q("kind")) &&
        (!q("status") || String(x.status) === q("status")) &&
        (!q("request_id") || x.request_id === q("request_id")) &&
        inRange(x.ts, q("from"), q("to")),
    );
    if (q("format") === "csv") return ok(toCsv(rows as unknown as Record<string, unknown>[]));
    const { slice, next } = page(rows, q("cursor"), Number(q("limit") ?? 100));
    return env(slice, {}, next);
  }

  // admin: users
  if (path === "/api/v1/admin/users") {
    const s = (q("q") ?? "").toLowerCase();
    const users = F.DEV_USERS.concat(
      Array.from({ length: 60 }, (_, i) => ({ emp_code: `V3${String(1000 + i)}`, display_name: `Employee ${i + 1}`, roles: [i % 5 ? "STORE_STAFF" : "STORE_MGR"], location: { code: `HB0${i % 9}`, name: "Store" } })),
    ).map((x) => ({
      id: "u-" + x.emp_code,
      emp_code: x.emp_code,
      display_name: x.display_name,
      email: x.emp_code === "V23375" ? "nikhil.chhokra@v2kart.com" : null,
      designation: x.roles.includes("STORE_MGR") ? "Store Manager" : x.roles.includes("AREA_MGR") ? "Cluster Manager" : x.roles.includes("PLATFORM") ? "Data Platform Lead" : "Sales Associate",
      department: x.roles.includes("PLATFORM") ? "Data Platform" : "Retail",
      location_code: typeof x.location === "string" ? x.location : x.location?.code,
      status: "active",
      roles: x.roles,
      last_login_at: x.emp_code === "V23375" ? F.iso(2) : null,
    }));
    const rows = users.filter((x) => !s || x.display_name.toLowerCase().includes(s) || x.emp_code.toLowerCase().includes(s));
    const { slice, next } = page(rows, q("cursor"), Number(q("limit") ?? 50));
    return env(slice, {}, next);
  }
  if ((m = /^\/api\/v1\/admin\/users\/([^/]+)$/.exec(path))) {
    const ec = m[1].replace(/^u-/, "");
    const d = F.DEV_USERS.find((x) => x.emp_code === ec) ?? { emp_code: ec, display_name: "Employee", roles: ["STORE_STAFF"], location: { code: "HB05", name: "Store" } };
    return ok({
      id: m[1],
      emp_code: d.emp_code,
      display_name: d.display_name,
      email: ec === "V23375" ? "nikhil.chhokra@v2kart.com" : null,
      designation: "—",
      department: "—",
      location_code: typeof d.location === "string" ? d.location : d.location?.code,
      status: "active",
      roles: d.roles,
      last_login_at: F.iso(2),
      role_grants: d.roles.map((r, i) => ({ role_code: r, source: i === 0 ? "rule" : "manual", valid_to: null, granted_by: "V23375" })),
      scope_grants: [{ grant_id: "g-1", node: { id: "n-r5", type: "cluster", code: "R5-01", name: "R5-01" }, source: "manual", valid_to: "2026-11-30" }],
      sessions: [{ id: "s-1", created_at: F.iso(300), last_seen_at: F.iso(2), ip: "192.168.151.44", provider: "entra" }],
      has_local_password: false,
      effective: {
        roles: d.roles,
        permissions: ec === "V23375" ? F.ALL_PERMS : ["home.view", "portals.view", "reports.view"],
        scope_label: ec === "V23375" ? "Company · 467 stores" : "Cluster R5-01 · 12 stores",
        departments: ec === "V23375" ? ["PLATFORM"] : ["RETAIL_OPS"],
      },
    });
  }
  if (/^\/api\/v1\/admin\/users\/[^/]+\/(roles|scopes|local-password|email|sessions)/.test(path)) {
    logAction(`user.${path.split("/")[6]}.${method === "DELETE" ? "revoke" : "grant"}`, "user", path.split("/")[5], b);
    return ok({ ok: true });
  }
  if (path === "/api/v1/admin/org/nodes") {
    const s = (q("q") ?? "").toLowerCase();
    const nodes = [
      ...["Z1", "Z2", "Z3", "Z4"].map((z) => ({ id: "n-" + z, type: "zone", code: z, name: `Zone ${z}` })),
      ...Array.from(new Set(F.STORES.map((x) => x.cluster_code!))).map((c) => ({ id: "n-" + c, type: "cluster", code: c, name: c })),
      ...F.STORES.slice(0, 40).map((x) => ({ id: "n-" + x.store_code, type: "store", code: x.store_code, name: x.store_name })),
      ...["HR", "SOURCING", "WAREHOUSE", "MERCH", "FINANCE", "RETAIL_OPS", "CRM", "PLATFORM"].map((d) => ({ id: "n-" + d, type: "dept", code: d, name: d })),
    ];
    return env(nodes.filter((n) => (!q("type") || n.type === q("type")) && (!s || n.name.toLowerCase().includes(s) || n.code.toLowerCase().includes(s))));
  }
  if (path === "/api/v1/admin/roles") return env(F.ROLES);
  if (path === "/api/v1/admin/role-rules")
    return env([
      { id: 1, priority: 10, role_code: "HO_STAFF", match: { location_code_in: ["RH01", "RH02"] }, note: "Head office locations", is_active: true, holders: 774 },
      { id: 2, priority: 20, role_code: "STORE_MGR", match: { location_kind: "store", designation_in: ["SM", "STORE MANAGER"] }, note: "Store managers by designation", is_active: true, holders: 455 },
      { id: 3, priority: 30, role_code: "STORE_STAFF", match: { location_kind: "store" }, note: null, is_active: true, holders: 12640 },
      { id: 4, priority: 40, role_code: "AREA_MGR", match: { is_cluster_head: true }, note: "From STORE_HIERARCHY.CLUSTER_EMP_ECODE", is_active: true, holders: 61 },
      { id: 5, priority: 50, role_code: "WH_OPS", match: { location_code_in: ["DH24", "DW01"] }, note: "RDCs", is_active: false, holders: 0 },
    ]);
  if (path === "/api/v1/admin/departments" && method === "GET")
    return ok({
      data: Object.entries(deptMap).map(([id, v]) => ({ hr_department_id: Number(id), hr_department_name: v.name, portal_dept_code: v.code, employees: v.n })),
      functional_departments: ["HR", "SOURCING", "WAREHOUSE", "MERCH", "FINANCE", "RETAIL_OPS", "CRM", "PLATFORM"].map((c) => ({ code: c, name: c.replace("_", " ") })),
    });
  if ((m = /^\/api\/v1\/admin\/departments\/([^/]+)$/.exec(path)) && method === "PUT") {
    if (deptMap[m[1]]) deptMap[m[1]].code = (b.portal_dept_code as string) ?? null;
    logAction("department.map", "hr_department", m[1], b);
    return ok({ ok: true });
  }
  if ((m = /^\/api\/v1\/admin\/jobs\/([^/]+)\/runs$/.exec(path))) {
    const code = m[1];
    return env(
      Array.from({ length: 10 }, (_, i) => ({
        id: "jr-" + i,
        status: i === 0 && code === "hr_directory_sync" ? "rejected" : i === 4 ? "failed" : "ok",
        started_at: F.iso(60 * i + 5),
        finished_at: F.iso(60 * i + 4),
        rows: 500 + i,
        message: i === 4 ? "Snowflake timeout" : null,
        triggered_by: i === 2 ? "V23375" : "schedule",
      })),
    );
  }
  if (path === "/api/v1/admin/jobs") return env(F.JOBS);
  if ((m = /^\/api\/v1\/admin\/jobs\/([^/]+)\/run$/.exec(path))) {
    logAction("job.run", "job", m[1]);
    return ok({ job_run_id: nid("jr") }, 202);
  }

  // admin: portals
  if (path === "/api/v1/admin/portals" && method === "GET") return env(F.PORTALS.map(portalView));
  if (path === "/api/v1/admin/portals" && method === "POST") {
    if (F.PORTALS.some((p) => p.code === b.code)) return problem(409, "Conflict", `A portal with code ${b.code} already exists.`);
    const p = { ...(b as object), id: nid("p"), status: "unchecked", latency_ms: null, status_checked_at: null } as unknown as (typeof F.PORTALS)[number];
    F.PORTALS.push(p);
    logAction("portal.create", "portal", p.code);
    return ok(p, 201);
  }
  if ((m = /^\/api\/v1\/admin\/portals\/([^/]+)\/check$/.exec(path))) {
    const p = F.PORTALS.find((x) => x.id === m![1]);
    if (p) Object.assign(p, { status_checked_at: new Date().toISOString(), status: p.url.startsWith("#") ? "unknown" : "up", status_detail: p.url.startsWith("#") ? "No URL configured" : "HTTP 200" });
    return ok({ ok: true });
  }
  if ((m = /^\/api\/v1\/admin\/portals\/([^/]+)$/.exec(path)) && method === "PUT") {
    const p = F.PORTALS.find((x) => x.id === m![1]);
    if (!p) return problem(404, "Not found");
    Object.assign(p, b);
    logAction("portal.update", "portal", p.code);
    return ok(p);
  }

  // report library
  if (path === "/api/v1/reports/trees") return env(F.TREES);
  if (path === "/api/v1/reports/tree") {
    const tree = q("tree") ?? "central";
    if (!F.TREES.some((t) => t.tree === tree)) return problem(404, "Not found", "No such tree");
    const folders = liveFolders(tree);
    const ids = new Set(folders.map((f) => f.id));
    return env({ tree, can_edit: canEdit(tree), folders: folders.map(folderOut), items: F.ITEMS.filter((i) => ids.has(i.folder_id)).map(itemOut) });
  }
  if (path === "/api/v1/reports/search") {
    const s = (q("q") ?? "").toLowerCase();
    const hits = [
      ...F.FOLDERS.filter((f) => !f.archived && (f.name.toLowerCase().includes(s) || (f.name_hi ?? "").includes(s))).map((f) => ({ type: "folder", tree: f.tree, folder_id: f.id, path_names: pathNames(f.id), title: f.name })),
      ...F.ITEMS.filter((i) => i.title.toLowerCase().includes(s) || (i.report_code ?? "").toLowerCase().includes(s)).map((i) => {
        const f = F.FOLDERS.find((x) => x.id === i.folder_id)!;
        return { type: "item", tree: f.tree, folder_id: f.id, path_names: pathNames(f.id), title: i.title, report_code: i.report_code ?? null, portal_id: i.portal_id ?? null, url: i.url ?? null };
      }),
    ];
    return env(hits);
  }
  if (path === "/api/v1/reports/catalog") {
    const s = (q("q") ?? "").toLowerCase();
    return env(
      F.REPORTS.filter(
        (r) =>
          (!s || r.code.toLowerCase().includes(s) || r.name.toLowerCase().includes(s)) &&
          (!q("kind") || r.kind === q("kind")) &&
          (!q("layer") || r.layer === q("layer")) &&
          (!q("owner_dept") || r.owner_dept === q("owner_dept")),
      ),
    );
  }
  if ((m = /^\/api\/v1\/reports\/([^/]+)\/data$/.exec(path))) {
    const r = F.REPORTS.find((x) => x.code === decodeURIComponent(m![1]));
    if (!r || r.kind !== "table") return problem(404, "Not found");
    let rows = reportRows(r);
    for (const p of r.params ?? []) {
      const v = q(p.name);
      if (!v) continue;
      rows = rows.filter((row) => (p.name === "q" ? JSON.stringify(row).toLowerCase().includes(v.toLowerCase()) : String(row[p.name === "zone" ? "zone_code" : p.name]) === v));
    }
    const sort = q("sort");
    if (sort) {
      const dir = q("dir") === "desc" ? -1 : 1;
      rows = [...rows].sort((a, c) => ((a[sort] as number) > (c[sort] as number) ? dir : (a[sort] as number) < (c[sort] as number) ? -dir : 0));
    }
    if (q("format") === "csv") return ok(toCsv(rows));
    const { slice, next } = page(rows, q("cursor"), Number(q("limit") ?? 200));
    const columns = rows[0] ? Object.keys(rows[0]).map((name) => ({ name, type: typeof rows[0][name] === "number" ? "number" : "text" })) : [];
    return env(slice, { as_of: F.iso(60 * 6), freshness: "ok", columns, row_count: rows.length, dataset: r.query_code }, next);
  }
  if ((m = /^\/api\/v1\/reports\/([^/]+)\/open$/.exec(path))) {
    const r = F.REPORTS.find((x) => x.code === decodeURIComponent(m![1]));
    if (!r) return problem(404, "Not found");
    logAction("report.open", "report", r.code);
    const url = r.kind === "portal" ? F.PORTALS.find((p) => p.code === r.portal_code)?.url : r.url;
    return ok({ url });
  }
  if (path === "/api/v1/reports/folders" && method === "POST") {
    const tree = String(b.tree);
    if (!canEdit(tree)) return problem(403, "Not allowed", "You cannot edit this tree.");
    const parent = (b.parent_id as string | null) ?? null;
    const f: F.MockFolder = { id: nid("f"), tree, parent_id: parent, name: String(b.name), name_hi: (b.name_hi as string) || null, description: (b.description as string) || null, icon: (b.icon as string) || null, sort_order: siblings(tree, parent).length, audience_roles: (b.audience_roles as string[]) ?? [] };
    F.FOLDERS.push(f);
    logAction("folder.create", "folder", f.id, { name: f.name });
    return ok(folderOut(f), 201);
  }
  if ((m = /^\/api\/v1\/reports\/folders\/([^/]+)\/move$/.exec(path))) {
    const f = F.FOLDERS.find((x) => x.id === m![1]);
    if (!f) return problem(404, "Not found");
    const parent = (b.parent_id as string | null) ?? null;
    if (parent === f.id || descendants(f.id).some((d) => d.id === parent)) return problem(409, "Conflict", "A folder cannot move into its own subtree.");
    f.parent_id = parent;
    const sibs = siblings(f.tree, parent).filter((x) => x.id !== f.id);
    sibs.splice(Math.max(0, Math.min(Number(b.sort_order ?? sibs.length), sibs.length)), 0, f);
    renumber(sibs);
    logAction("folder.move", "folder", f.id, { parent_id: parent });
    return ok(folderOut(f));
  }
  if ((m = /^\/api\/v1\/reports\/folders\/([^/]+)\/items$/.exec(path))) {
    const fid = m[1];
    const kind = String(b.kind) as F.MockItem["kind"];
    const r = kind === "report" ? F.REPORTS.find((x) => x.code === b.report_code) : undefined;
    const p = kind === "portal" ? F.PORTALS.find((x) => x.id === b.portal_id) : undefined;
    const it: F.MockItem = { id: nid("i"), folder_id: fid, kind, sort_order: F.ITEMS.filter((i) => i.folder_id === fid).length, title: String(b.title ?? r?.name ?? p?.name ?? "Link"), report_code: r?.code, portal_id: p?.id, url: (b.url as string) || undefined };
    F.ITEMS.push(it);
    logAction("folder.item.add", "folder", fid, { kind, ref: r?.code ?? p?.code ?? it.url });
    return ok(itemOut(it), 201);
  }
  if ((m = /^\/api\/v1\/reports\/folders\/([^/]+)$/.exec(path))) {
    const f = F.FOLDERS.find((x) => x.id === m![1]);
    if (!f) return problem(404, "Not found");
    if (method === "DELETE") {
      for (const d of [f, ...descendants(f.id)]) d.archived = true;
      logAction("folder.archive", "folder", f.id);
      return ok({ ok: true });
    }
    Object.assign(f, b);
    logAction("folder.update", "folder", f.id, b);
    return ok(folderOut(f));
  }
  if ((m = /^\/api\/v1\/reports\/items\/([^/]+)$/.exec(path))) {
    const idx = F.ITEMS.findIndex((x) => x.id === m![1]);
    if (idx < 0) return problem(404, "Not found");
    const it = F.ITEMS[idx];
    if (method === "DELETE") {
      F.ITEMS.splice(idx, 1);
      logAction("folder.item.remove", "item", it.id);
      return ok({ ok: true });
    }
    if (b.title) it.title = String(b.title);
    if (b.folder_id) it.folder_id = String(b.folder_id);
    if (b.sort_order !== undefined) {
      const sibs = F.ITEMS.filter((x) => x.folder_id === it.folder_id && x.id !== it.id).sort((a, c) => a.sort_order - c.sort_order);
      sibs.splice(Number(b.sort_order), 0, it);
      renumber(sibs);
    }
    return ok(itemOut(it));
  }
  if (path === "/api/v1/reports/import/preview") return env(buildPreview(String(b.tree), (b.target_folder_id as string) ?? null, String(b.text ?? "")));
  if (path === "/api/v1/reports/import/apply") {
    const pv = buildPreview(String(b.tree), (b.target_folder_id as string) ?? null, String(b.text ?? ""));
    if (pv.counts.errors) return problem(422, "Design has errors", `${pv.counts.errors} lines have errors; preview to see them.`);
    const counts = applyDesign(String(b.tree), (b.target_folder_id as string) ?? null, String(b.mode), String(b.text ?? ""));
    return env({ import_id: nid("imp"), counts });
  }
  if (path === "/api/v1/admin/reports" && method === "POST") {
    if (F.REPORTS.some((r) => r.code === b.code)) return problem(409, "Conflict", `Report ${b.code} already exists.`);
    F.REPORTS.push(b as unknown as Report);
    logAction("report.create", "report", String(b.code));
    return ok(b, 201);
  }
  if ((m = /^\/api\/v1\/admin\/reports\/([^/]+)$/.exec(path))) {
    const r = F.REPORTS.find((x) => x.code === decodeURIComponent(m![1]));
    if (!r) return problem(404, "Not found");
    Object.assign(r, b);
    logAction("report.update", "report", r.code);
    return ok(r);
  }
  if ((m = /^\/api\/v1\/reports\/([^/]+)$/.exec(path))) {
    const r = F.REPORTS.find((x) => x.code === decodeURIComponent(m![1]));
    if (!r) return problem(404, "Not found");
    const placements = F.ITEMS.filter((i) => i.report_code === r.code).map((i) => {
      const f = F.FOLDERS.find((x) => x.id === i.folder_id)!;
      return { tree: f.tree, folder_id: f.id, path_names: pathNames(f.id) };
    });
    const ct_status = r.ct_report_id ? F.CT_REPORTS.find((c) => c.id === r.ct_report_id) ?? null : null;
    return ok({ ...r, placements, ct_status });
  }

  return problem(404, "Not found", `Mock has no handler for ${method} ${path}`);
}
