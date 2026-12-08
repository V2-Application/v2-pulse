// Fixture data for `npm run dev:mock`. Never bundled into production (see api/client.ts).
import type { AdminPortal, CtReport, Dataset, Job, Lane, LoadTable, Me, Report, Role, Store } from "../api/types";

const now = Date.now();
export const iso = (minsAgo: number) => new Date(now - minsAgo * 60_000).toISOString();

export const ALL_PERMS = [
  "home.view", "portals.view", "portals.manage", "reports.view", "reports.manage", "org.stores.view", "ct.view", "ct.view_all",
  "data.view", "data.refresh", "admin.users.view", "admin.users.manage", "admin.audit.view", "admin.jobs.view", "admin.jobs.run",
];

export const ME: Me = {
  user: {
    id: "u-1764",
    emp_code: "V23375",
    display_name: "Nikhil",
    email: "nikhil.chhokra@v2kart.com",
    designation: "Data Platform Lead",
    department: "Data Platform",
    location: { code: "RH01", name: "HO-NEW" },
  },
  roles: ["PORTAL_ADMIN", "PLATFORM"],
  permissions: ALL_PERMS,
  scope: { all: true, label: "Company · 467 stores", store_count: 467, nodes: [{ id: "n-co", type: "company", code: "V2", name: "V2 Retail" }] },
  nav: [
    { key: "home", label: "Home", path: "/", icon: "home" },
    { key: "portals", label: "Portals", path: "/portals", icon: "grid" },
    { key: "reports", label: "Reports", path: "/reports", icon: "folder" },
    { key: "stores", label: "Stores", path: "/stores", icon: "store" },
    { key: "control_tower", label: "Control Tower", path: "/control-tower", icon: "tower" },
    { key: "data", label: "Data", path: "/data", icon: "database" },
    { key: "admin", label: "Admin", path: "/admin", icon: "shield" },
  ],
  lang: "en",
  departments: ["PLATFORM"],
  provider: "dev",
};

export const DEV_USERS = [
  { emp_code: "V23375", display_name: "Nikhil", roles: ["PORTAL_ADMIN", "PLATFORM"], location: { code: "RH01", name: "HO-NEW" } },
  { emp_code: "V21781", display_name: "Dipankor Hajarika", roles: ["AREA_MGR"], location: { code: "HN42", name: "NORTH LAKHIMPUR" } },
  { emp_code: "V30112", display_name: "Store Manager (demo)", roles: ["STORE_MGR"], location: { code: "HB05", name: "PTN-1" } },
];

const P = (
  id: number,
  code: string,
  name: string,
  category: string,
  url: string,
  extra: Partial<AdminPortal> = {},
): AdminPortal => ({
  id: `p-${id}`,
  code,
  name,
  category,
  url,
  description: "",
  owner_dept: "PLATFORM",
  owner_name: "",
  login: "own",
  network: "lan",
  icon: "tile",
  tags: [],
  pinned: false,
  status: "up",
  status_checked_at: iso(3),
  latency_ms: 80 + id * 7,
  status_detail: "HTTP 200",
  how_to_get_access: "",
  audience_roles: [],
  is_active: true,
  sort_order: id * 10,
  ...extra,
});

export const PORTALS: AdminPortal[] = [
  P(1, "report-portal", "Report Portal", "Data & Reports", "http://DataCenter.v2rd.com:8874", {
    description: "Status of every scheduled report, Snowflake task, SAP and HRMS load.",
    icon: "chart",
    tags: ["reports", "tasks", "snowflake"],
    pinned: true,
    how_to_get_access: "Ask the Data Platform team for a portal account.",
  }),
  P(2, "stock-api", "Closing-stock API", "Data & Reports", "http://DataCenter.v2rd.com:8872/docs", {
    description: "Store × article closing stock as an API (Swagger docs).",
    icon: "box",
    login: "none",
    tags: ["stock", "api"],
  }),
  P(3, "loyalty-dash", "Loyalty dashboard", "Customers & CRM", "http://DataCenter.v2rd.com:8873", {
    description: "Loyalty card holders, bills and Payback balance for management.",
    icon: "card",
    owner_dept: "CRM",
    tags: ["loyalty", "crm"],
    pinned: true,
  }),
  P(4, "frams", "FRAMS attendance", "HR & People", "https://192.168.155.124:19051", {
    description: "CCTV face-recognition attendance system.",
    icon: "camera",
    owner_dept: "HR",
    status: "degraded",
    latency_ms: 2400,
    status_detail: "HTTP 200 in 2.4 s",
  }),
  P(5, "srm", "SRM vendor portal", "Sourcing", "#placeholder-srm-url", {
    description: "Vendors, PPT and PO routing, T&A, ASN. (URL to be confirmed)",
    icon: "truck",
    owner_dept: "SOURCING",
    network: "internet",
    status: "unchecked",
    latency_ms: null,
    status_checked_at: null,
  }),
  P(6, "karma", "Karma", "Store Operations", "#placeholder-karma-url", {
    description: "Store issues, tasks and delegations. (URL to be confirmed)",
    icon: "ticket",
    owner_dept: "RETAIL_OPS",
    network: "internet",
    status: "unchecked",
    latency_ms: null,
    status_checked_at: null,
  }),
  P(7, "v2-parivar", "V2 Parivar (HRMS)", "HR & People", "#placeholder-hrms-url", {
    description: "Employee self-service: leave, payslips, attendance. (URL to be confirmed)",
    icon: "people",
    owner_dept: "HR",
    status: "unchecked",
    latency_ms: null,
    status_checked_at: null,
  }),
  P(8, "dfs", "DFS (sale plan)", "Planning & Merchandising", "#placeholder-dfs-url", {
    description: "MIS and inventory reports, sale plan saves. (URL to be confirmed)",
    icon: "chart",
    owner_dept: "MERCH",
    network: "internet",
    status: "unchecked",
    latency_ms: null,
    status_checked_at: null,
  }),
  P(9, "retail-hub", "Retail Hub", "Store Operations", "#placeholder-retail-hub-url", {
    description: "Store checklists and hierarchy. (URL to be confirmed)",
    icon: "store",
    owner_dept: "RETAIL_OPS",
    status: "unchecked",
    latency_ms: null,
    status_checked_at: null,
  }),
  P(10, "snowsight", "Snowsight", "Data & Reports", "https://app.snowflake.com/iafphkw/hh80816", {
    description: "Snowflake console for the data team.",
    icon: "database",
    network: "internet",
    audience_roles: ["PLATFORM"],
  }),
  P(11, "cctv-dashboard", "CCTV analytics dashboard", "Store Operations", "http://DataCenter.v2rd.com:8501", {
    description: "Footfall and camera analytics (Streamlit).",
    icon: "camera",
    owner_dept: "RETAIL_OPS",
    status: "down",
    latency_ms: null,
    status_detail: "Connection refused",
  }),
  P(12, "sap-sync", "SAP SYNC dashboard", "Data & Reports", "#placeholder-sap-sync-streamlit", {
    description: "SAP and HRMS load monitor with rerun queue (Streamlit in Snowflake).",
    icon: "refresh",
    network: "internet",
    audience_roles: ["PLATFORM"],
    status: "unchecked",
    latency_ms: null,
    status_checked_at: null,
  }),
  P(13, "mrst-gnd-plan", "MR-ST GND plan", "Planning & Merchandising", "#placeholder-mrst-streamlit", {
    description: "Gandola plan report family (Streamlit in Snowflake).",
    icon: "grid",
    owner_dept: "MERCH",
    network: "internet",
    status: "unchecked",
    latency_ms: null,
    status_checked_at: null,
  }),
  P(14, "tna-sahayak", "TNA Sahayak IVR", "Sourcing", "#placeholder-tna-sahayak", {
    description: "Vendor reminder-call service for overdue T&A stages.",
    icon: "phone",
    owner_dept: "SOURCING",
    status: "unchecked",
    latency_ms: null,
    status_checked_at: null,
  }),
  P(15, "outlook", "Outlook mail", "Productivity", "https://outlook.office.com", {
    description: "Company mail and calendar (Microsoft 365).",
    icon: "link",
    login: "sso",
    network: "internet",
  }),
];

export const ROLES: Role[] = [
  { code: "PORTAL_ADMIN", name: "Portal administrator", description: "Users, roles, portals, audit", permissions: ALL_PERMS, user_count: 2 },
  { code: "PLATFORM", name: "Data platform", description: "Control Tower, datasets, jobs", permissions: ["ct.view_all", "data.view", "data.refresh", "admin.jobs.view"], user_count: 6 },
  { code: "MIS_CENTRAL", name: "Central MIS", description: "Edits the Central report tree", permissions: ["reports.view", "reports.manage"], user_count: 4 },
  { code: "DEPT_MIS_OWNER", name: "Department MIS owner", description: "Edits own department tree", permissions: ["reports.view"], user_count: 9 },
  { code: "HO_STAFF", name: "HO staff", description: "Default for head office", permissions: ["home.view", "portals.view", "reports.view"], user_count: 774 },
  { code: "AREA_MGR", name: "Area / cluster manager", description: "Cluster of stores", permissions: ["home.view", "portals.view", "reports.view", "org.stores.view"], user_count: 61 },
  { code: "STORE_MGR", name: "Store manager", description: "Own store", permissions: ["home.view", "portals.view", "reports.view", "org.stores.view"], user_count: 455 },
  { code: "STORE_STAFF", name: "Store staff", description: "Own store", permissions: ["home.view", "portals.view"], user_count: 12640 },
  { code: "HR", name: "HR", description: "HR department", permissions: ["home.view", "portals.view", "reports.view", "ct.view"], user_count: 38 },
  { code: "WH_OPS", name: "RDC / hub operations", description: "One RDC or hub", permissions: ["home.view", "portals.view", "reports.view"], user_count: 2163 },
  { code: "SOURCING", name: "Sourcing", description: "Vendors and POs", permissions: ["home.view", "portals.view", "reports.view", "ct.view"], user_count: 41 },
];

export const STORES: Store[] = Array.from({ length: 237 }, (_, i) => {
  const zone = ["Z1", "Z2", "Z3", "Z4"][i % 4];
  const r = (i % 7) + 1;
  return {
    store_code: `H${String.fromCharCode(65 + (i % 20))}${String(10 + (i % 80)).padStart(2, "0")}`,
    store_name: ["NORTH LAKHIMPUR", "DHUBRI(BORO BAZAR)", "CHUMOUKEDIMA", "PTN-1(MAHARAJ A COMPLEX)", "JMD-1(SAKCHI)", "BETIA", "KPSHR"][i % 7] + (i > 6 ? ` ${i}` : ""),
    state: ["Assam", "Bihar", "Jharkhand", "Uttar Pradesh", "Nagaland"][i % 5],
    zone_code: zone,
    region_code: `${zone}-R${r}`,
    cluster_code: `R${r}-0${(i % 4) + 1}`,
    cluster_head_ecode: `V2${String(1000 + (i % 50))}`,
    cluster_head_name: ["Santosh Kumar Singh", "Dipankor Hajarika", "Rajnish Sharma"][i % 3],
  };
}).filter((s, i, a) => a.findIndex((x) => x.store_code === s.store_code) === i);

const run = (state: string, mins: number, dur = 120, error: string | null = null) => ({
  state,
  scheduled: iso(mins + 1),
  started: iso(mins),
  completed: iso(mins - dur / 60),
  duration_s: dur,
  error,
});

export const CT_REPORTS: CtReport[] = [
  {
    id: "routing-summary",
    name: "Routing Summary / Routingbonus",
    department: "WAREHOUSE",
    status: "FAILED",
    reasons: ["T_ROUTING_SUMMARY last run failed at 13-Oct 07:00: SQL compilation error: invalid identifier 'ROUTE_DT'"],
    owner: "Data Platform",
    runner: "SNOWFLAKE_TASK",
    schedule_note: "Daily 07:00 IST",
    freshness: { ts: iso(60 * 26), source: "GOLD.ROUTING_SUMMARY (last data change)", age_hours: 26, error: null },
    max_age_hours: 26,
    last_run: { state: "FAILED", completed: iso(220), error: "invalid identifier 'ROUTE_DT'" },
    next_run: iso(-60 * 20),
    tasks: ["V2RETAIL.GOLD.T_ROUTING_SUMMARY"],
  },
  {
    id: "grc-pend",
    name: "GRC-PEND PO-wise",
    department: "SOURCING",
    status: "STALE",
    reasons: ["Data last changed 31.5 h ago (limit 26 h)"],
    owner: "Sourcing MIS",
    runner: "SNOWFLAKE_TASK",
    schedule_note: "Daily 07:00 IST",
    freshness: { ts: iso(60 * 31.5), source: "GOLD.GRC_PEND_PO (last data change)", age_hours: 31.5, error: null },
    max_age_hours: 26,
    last_run: { state: "SUCCEEDED", completed: iso(60 * 6), error: null },
    next_run: iso(-60 * 20),
    tasks: ["V2RETAIL.GOLD.T_GRC_PEND"],
  },
  {
    id: "daily-attendance",
    name: "Daily Attendance (V2-PARIVAAR)",
    department: "HR",
    status: "OK",
    reasons: [],
    owner: "HR MIS",
    runner: "WINDOWS_TASK",
    schedule_note: "Daily 14:00 IST",
    freshness: { ts: iso(90), source: "BRONZE.HRMS_ATTENDANCE (last data change)", age_hours: 1.5, error: null },
    max_age_hours: 26,
    last_run: { state: "SUCCEEDED", completed: iso(80), error: null },
    next_run: iso(-60 * 22),
    tasks: [],
  },
  {
    id: "mb52-0003",
    name: "NEW 0003 report (MB52)",
    department: "FINANCE",
    status: "OK",
    reasons: [],
    owner: "Finance MIS",
    runner: "SNOWFLAKE_TASK",
    schedule_note: "Daily 06:30 IST",
    freshness: { ts: iso(60 * 5), source: "GOLD.MB52_0003_REPORT (view definition change)", age_hours: 5, error: null },
    max_age_hours: 26,
    last_run: { state: "SUCCEEDED", completed: iso(60 * 5), error: null },
    next_run: iso(-60 * 19),
    tasks: ["V2RETAIL.GOLD.T_MB52_0003"],
  },
  {
    id: "rdc-bin-art",
    name: "RDC bin-art daily export",
    department: "WAREHOUSE",
    status: "RUNNING",
    reasons: ["Running now"],
    owner: "Data Platform",
    runner: "WINDOWS_TASK",
    schedule_note: "Daily 06:00 IST",
    freshness: { ts: iso(60 * 20), source: "GOLD.V_RDC_BIN_ART_MVMT", age_hours: 20, error: null },
    max_age_hours: 30,
    last_run: { state: "SUCCEEDED", completed: iso(60 * 20), error: null },
    next_run: null,
    tasks: ["V2RETAIL.GOLD.T_RDC_BIN_ART"],
  },
  {
    id: "loyalty-holders",
    name: "Loyalty holder bills",
    department: "CRM",
    status: "SUSPENDED",
    reasons: ["All linked tasks are suspended, so nothing runs on schedule"],
    owner: "CRM",
    runner: "SNOWFLAKE_TASK",
    schedule_note: "Hourly",
    freshness: null,
    max_age_hours: null,
    last_run: null,
    next_run: null,
    tasks: ["V2RETAIL.CRM.T_LOYALTY_BILLS"],
  },
  {
    id: "ac-not-working",
    name: "AC NOT WORKING RPT",
    department: "RETAIL_OPS",
    status: "UNMONITORED",
    reasons: ["Nothing automatic to check: no Snowflake task and no freshness limit"],
    owner: "Admin",
    runner: "MANUAL",
    schedule_note: "On demand",
    freshness: null,
    max_age_hours: null,
    last_run: null,
    next_run: null,
    tasks: [],
  },
];

export const CT_DETAIL_RUNS = [run("FAILED", 220, 14, "SQL compilation error: invalid identifier 'ROUTE_DT'"), run("SUCCEEDED", 220 + 1440, 410), run("SUCCEEDED", 220 + 2880, 395), run("SKIPPED", 220 + 4320, 0)];

export const LANES: Lane[] = [
  { lane: "dot24-cron", name: "SAP sync (.24 server)", tables: 47, loaded_24h: 45, counts: { OK: 44, LATE: 2, PARTIAL: 1 }, on_schedule: 44, last_load: iso(35) },
  { lane: "hrms-sync", name: "HRMS sync (.27 server)", tables: 3, loaded_24h: 3, counts: { OK: 3 }, on_schedule: 3, last_load: iso(60 * 3) },
  { lane: "rfc-api-batchc", name: "SAP RFC API", tables: 12, loaded_24h: 12, counts: { OK: 12 }, on_schedule: 12, last_load: iso(50) },
];

export const LOAD_TABLES: LoadTable[] = [
  { lane: "dot24-cron", lane_name: "SAP sync (.24 server)", table: "MATDOC", status: "PARTIAL", reason: "Last load was partial: 51 day errors", last_start: iso(300), last_end: iso(280), last_ok: iso(1700), rows_24h: 1204331, success_rate_7d: 85.7 },
  { lane: "dot24-cron", lane_name: "SAP sync (.24 server)", table: "LTAP", status: "LATE", reason: "No successful load for 30h 12m; its longest normal gap this week was 22h 05m", last_start: iso(1812), last_end: iso(1800), last_ok: iso(1800), rows_24h: 0, success_rate_7d: 92.3 },
  { lane: "dot24-cron", lane_name: "SAP sync (.24 server)", table: "VBFA", status: "OK", reason: "Loaded as expected", last_start: iso(70), last_end: iso(41), last_ok: iso(41), rows_24h: 884120, success_rate_7d: 100 },
  { lane: "hrms-sync", lane_name: "HRMS sync (.27 server)", table: "HRMS_ATTENDANCE", status: "OK", reason: "Loaded as expected", last_start: iso(240), last_end: iso(185), last_ok: iso(185), rows_24h: 69530, success_rate_7d: 100 },
  { lane: "dot24-cron", lane_name: "SAP sync (.24 server)", table: "MCHB", status: "RETIRED", reason: "No load for 58 days", last_start: iso(58 * 1440), last_end: iso(58 * 1440), last_ok: iso(58 * 1440), rows_24h: 0, success_rate_7d: null },
];

export const DFS = {
  reports: [
    { slug: "MIS_TD_MTD", family: "MIS", status: "OK", view: "SILVER.VW_MIS_TD_MTD", updated: iso(180) },
    { slug: "INV_AGEING", family: "INVENTORY", status: "OK", view: "SILVER.VW_INV_AGEING", updated: iso(200) },
    { slug: "SCM_FILL_RATE", family: "SCM", status: "ON_DEMAND", view: "SILVER.VW_SCM_FILL_RATE", updated: iso(3000) },
  ],
  jobs: [
    { job: "AKS_COMPUTE_JOBS #4412", status: "SUCCEEDED", started: iso(400), duration_s: 512 },
    { job: "PLAN_JOB save", status: "FAILED", started: iso(900), duration_s: 33 },
  ],
  error: null,
};

export const DATASETS: Dataset[] = [
  {
    code: "store_directory",
    name: "Store directory",
    owner_dept: "PLATFORM",
    source_object: "RETAIL_HUB.STORE_HIERARCHY",
    cadence_minutes: 1440,
    freshness: "ok",
    as_of: iso(60 * 6),
    last_refresh: { started_at: iso(62), finished_at: iso(61), verdict: "ok", rows: 503, reason: null },
  },
  {
    code: "hr_directory",
    name: "HR directory (users)",
    owner_dept: "HR",
    source_object: "BRONZE.HRMS_EMP_MASTER",
    cadence_minutes: 60,
    freshness: "stale",
    as_of: iso(60 * 3),
    last_refresh: { started_at: iso(65), finished_at: iso(64), verdict: "rejected", rows: 16567, reason: "Would deactivate 4.1% of users (limit 2%); kept previous directory" },
  },
  {
    code: "control_tower",
    name: "Control Tower snapshot",
    owner_dept: "PLATFORM",
    source_object: "REPORT_PORTAL.* + TASK_HISTORY",
    cadence_minutes: 240,
    freshness: "ok",
    as_of: iso(40),
    last_refresh: { started_at: iso(41), finished_at: iso(40), verdict: "ok", rows: 37, reason: null },
  },
];

export const JOBS: Job[] = [
  { code: "hr_directory_sync", name: "HR directory sync", schedule: "Hourly at :10", last_run: { status: "rejected", started_at: iso(65), finished_at: iso(64), message: "Deactivation guard tripped" }, next_run_at: iso(-5), enabled: true },
  { code: "org_hierarchy_sync", name: "Store hierarchy sync", schedule: "Daily 07:30 IST", last_run: { status: "ok", started_at: iso(62), finished_at: iso(61), message: "503 stores" }, next_run_at: iso(-60 * 23), enabled: true },
  { code: "control_tower_refresh", name: "Control Tower snapshot", schedule: "06:20, 10:20, 14:20, 18:20, 22:20 IST", last_run: { status: "ok", started_at: iso(41), finished_at: iso(40), message: "79 tasks, 37 reports" }, next_run_at: iso(-200), enabled: true },
  { code: "portal_health", name: "Portal health checks", schedule: "Every 5 min", last_run: { status: "ok", started_at: iso(3), finished_at: iso(3), message: "15 portals, 1 down" }, next_run_at: iso(-2), enabled: true },
];

// ---- Report catalog + library ----

export const REPORTS: Report[] = [
  { code: "STORE_DIRECTORY", name: "Store directory", kind: "table", status: "live", layer: "central", owner_dept: "PLATFORM", description: "Every store with zone, region, cluster and cluster head.", query_code: "org.store_hierarchy", audience_roles: [], tags: ["stores"], params: [{ name: "zone", label: "Zone", type: "select", options: ["Z1", "Z2", "Z3", "Z4"] }, { name: "q", label: "Store contains", type: "text" }] },
  { code: "RXL_TDMTD", name: "TD-MTD sales (RXL)", kind: "link", status: "live", layer: "central", owner_dept: "MERCH", description: "Management dashboard for the DAY-WISE-RXL report.", url: "https://example.invalid/rxl", audience_roles: ["EXEC", "MERCH"], tags: ["sales"] },
  { code: "ROUTING_SUMMARY", name: "Routing Summary", kind: "control_tower", status: "live", layer: "department", owner_dept: "WAREHOUSE", description: "Daily 07:00 routing build and bonus.", ct_report_id: "routing-summary", url: "http://DataCenter.v2rd.com:8874", audience_roles: [], tags: ["scm"] },
  { code: "DAILY_ATTENDANCE", name: "Daily Attendance (xlsx)", kind: "file", status: "live", layer: "department", owner_dept: "HR", description: "5-sheet V2-PARIVAAR attendance workbook.", file_path: "\\\\DataCenter.v2rd.com\\IT\\01-DAILY\\Daily Attendance.xlsx", audience_roles: ["HR"], tags: ["hr"] },
  { code: "REPORT_PORTAL", name: "Report Portal", kind: "portal", status: "live", layer: "central", owner_dept: "PLATFORM", description: "Task and load status.", portal_code: "report-portal", audience_roles: [], tags: [] },
  { code: "GRC_PEND", name: "GRC-PEND PO-wise", kind: "control_tower", status: "live", layer: "department", owner_dept: "SOURCING", description: "238-column T&A rebuild.", ct_report_id: "grc-pend", audience_roles: [], tags: ["sourcing"] },
  { code: "MB52_0003", name: "NEW 0003 report (MB52)", kind: "table", status: "draft", layer: "central", owner_dept: "FINANCE", description: "Plant stock with VERPR valuation.", query_code: "fin.mb52_0003", audience_roles: ["FINANCE"], tags: ["stock"] },
];

export interface MockFolder {
  id: string;
  tree: string;
  parent_id: string | null;
  name: string;
  name_hi?: string | null;
  description?: string | null;
  icon?: string | null;
  sort_order: number;
  audience_roles: string[];
  archived?: boolean;
}

export interface MockItem {
  id: string;
  folder_id: string;
  kind: "report" | "portal" | "link";
  sort_order: number;
  title: string;
  report_code?: string;
  portal_id?: string;
  url?: string;
}

export const FOLDERS: MockFolder[] = [
  { id: "f-c1", tree: "central", parent_id: null, name: "Sales", name_hi: "बिक्री", sort_order: 0, audience_roles: [], icon: "chart" },
  { id: "f-c2", tree: "central", parent_id: "f-c1", name: "Daily", name_hi: "दैनिक", sort_order: 0, audience_roles: [] },
  { id: "f-c3", tree: "central", parent_id: "f-c2", name: "Management", sort_order: 0, audience_roles: ["EXEC"], description: "CMD and zonal heads" },
  { id: "f-c4", tree: "central", parent_id: "f-c1", name: "Monthly", name_hi: "मासिक", sort_order: 1, audience_roles: [] },
  { id: "f-c5", tree: "central", parent_id: null, name: "Stock", name_hi: "स्टॉक", sort_order: 1, audience_roles: [], icon: "box" },
  { id: "f-c6", tree: "central", parent_id: "f-c5", name: "Valuation", sort_order: 0, audience_roles: [] },
  { id: "f-c7", tree: "central", parent_id: null, name: "Stores", sort_order: 2, audience_roles: [], icon: "store" },
  { id: "f-h1", tree: "dept:HR", parent_id: null, name: "Attendance", name_hi: "उपस्थिति", sort_order: 0, audience_roles: [] },
  { id: "f-h2", tree: "dept:HR", parent_id: "f-h1", name: "Daily", sort_order: 0, audience_roles: [] },
  { id: "f-h3", tree: "dept:HR", parent_id: null, name: "Payroll", sort_order: 1, audience_roles: ["HR"] },
  { id: "f-w1", tree: "dept:WAREHOUSE", parent_id: null, name: "Routing", sort_order: 0, audience_roles: [] },
  { id: "f-w2", tree: "dept:WAREHOUSE", parent_id: null, name: "Bins", sort_order: 1, audience_roles: [] },
  { id: "f-s1", tree: "dept:SOURCING", parent_id: null, name: "PO tracking", sort_order: 0, audience_roles: [] },
];

export const ITEMS: MockItem[] = [
  { id: "i-1", folder_id: "f-c2", kind: "report", sort_order: 0, title: "TD-MTD sales (RXL)", report_code: "RXL_TDMTD" },
  { id: "i-2", folder_id: "f-c3", kind: "link", sort_order: 0, title: "SSSG board", url: "https://example.invalid/sssg" },
  { id: "i-3", folder_id: "f-c6", kind: "report", sort_order: 0, title: "NEW 0003 report (MB52)", report_code: "MB52_0003" },
  { id: "i-4", folder_id: "f-c7", kind: "report", sort_order: 0, title: "Store directory", report_code: "STORE_DIRECTORY" },
  { id: "i-5", folder_id: "f-c7", kind: "portal", sort_order: 1, title: "Report Portal", portal_id: "p-1" },
  { id: "i-6", folder_id: "f-h2", kind: "report", sort_order: 0, title: "Daily Attendance (xlsx)", report_code: "DAILY_ATTENDANCE" },
  { id: "i-7", folder_id: "f-h2", kind: "portal", sort_order: 1, title: "FRAMS attendance", portal_id: "p-4" },
  { id: "i-8", folder_id: "f-w1", kind: "report", sort_order: 0, title: "Routing Summary", report_code: "ROUTING_SUMMARY" },
  { id: "i-9", folder_id: "f-s1", kind: "report", sort_order: 0, title: "GRC-PEND PO-wise", report_code: "GRC_PEND" },
];

export const TREES = [
  { tree: "central", name: "Central", can_edit: true },
  { tree: "dept:HR", name: "HR", can_edit: true },
  { tree: "dept:WAREHOUSE", name: "Warehouse & DC", can_edit: false },
  { tree: "dept:SOURCING", name: "Sourcing / SRM", can_edit: false },
];
