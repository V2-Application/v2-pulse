// Types mirror docs/api-phase0.md. Fields the contract marks optional stay optional here.

export type Freshness = "ok" | "stale" | "late" | "unknown";

export interface Meta {
  as_of?: string | null;
  freshness?: Freshness;
  dataset?: string;
  scope?: string;
  [k: string]: unknown;
}

export interface Envelope<T> {
  data: T;
  meta?: Meta;
  next_cursor?: string | null;
}

export interface Problem {
  type?: string;
  title: string;
  status: number;
  detail?: string;
  trace_id?: string;
}

export interface Provider {
  id: "entra" | "local" | "dev" | string;
  label: string;
  url?: string;
}

export interface DevUser {
  emp_code: string;
  display_name: string;
  roles: string[];
  location?: string | { code: string; name: string } | null;
}

export interface OrgNode {
  id: string;
  type: string;
  code: string;
  name: string;
}

export interface NavItem {
  key: string;
  label: string;
  path: string;
  icon?: string;
}

export interface Me {
  user: {
    id: string;
    emp_code: string;
    display_name: string;
    email?: string | null;
    designation?: string | null;
    department?: string | null;
    location?: { code: string; name: string } | null;
  };
  roles: string[];
  permissions: string[];
  scope: { all: boolean; label: string; store_count: number; nodes: OrgNode[] };
  nav: NavItem[];
  lang?: "en" | "hi";
  departments?: string[];
  provider?: string;
}

export type PortalStatus = "up" | "down" | "degraded" | "unknown" | "unchecked";

export interface Portal {
  id: string;
  code: string;
  name: string;
  description?: string;
  category: string;
  url: string;
  owner_dept?: string;
  owner_name?: string;
  login?: "own" | "sso" | "none" | string;
  network?: "lan" | "internet" | string;
  icon?: string;
  tags?: string[];
  pinned?: boolean;
  status?: PortalStatus;
  status_checked_at?: string | null;
  latency_ms?: number | null;
  status_detail?: string | null;
  how_to_get_access?: string | null;
}

export interface AdminPortal extends Portal {
  health_url?: string | null;
  audience_roles: string[];
  is_active: boolean;
  sort_order?: number;
}

export interface PortalWrite {
  code: string;
  name: string;
  description: string;
  category: string;
  url: string;
  health_url?: string | null;
  owner_dept: string;
  owner_name: string;
  login: string;
  network: string;
  icon: string;
  tags: string[];
  audience_roles: string[];
  how_to_get_access: string;
  is_active: boolean;
  sort_order: number;
}

export interface Alert {
  severity: "red" | "amber";
  title: string;
  detail?: string;
  link?: string;
}

export interface DatasetBrief {
  code: string;
  name: string;
  freshness: Freshness;
  as_of?: string | null;
}

export interface Home {
  greeting_name: string;
  alerts: Alert[];
  pinned_portals: Portal[];
  recent_portals: Portal[];
  datasets: DatasetBrief[];
  ct_summary: { counts: Record<string, number>; refreshed_at?: string | null } | null;
  my_scope: { label: string; store_count: number };
}

export interface Store {
  store_code: string;
  store_name: string;
  state?: string | null;
  zone_code?: string | null;
  region_code?: string | null;
  cluster_code?: string | null;
  cluster_head_ecode?: string | null;
  cluster_head_name?: string | null;
}

export type CtStatus = "FAILED" | "STALE" | "SUSPENDED" | "WARN" | "RUNNING" | "OK" | "UNMONITORED";

export interface TaskRun {
  state: string;
  scheduled?: string | null;
  started?: string | null;
  completed?: string | null;
  duration_s?: number | null;
  error?: string | null;
}

export interface CtReport {
  id: string;
  name: string;
  department: string;
  status: CtStatus | string;
  reasons: string[];
  owner?: string;
  runner?: string;
  schedule_note?: string;
  freshness?: { ts?: string | null; source?: string; age_hours?: number | null; error?: string | null } | null;
  max_age_hours?: number | null;
  last_run?: { state: string; completed?: string | null; error?: string | null } | null;
  next_run?: string | null;
  tasks: string[];
  task_details?: {
    fqn: string;
    name: string;
    state: string;
    health: string;
    schedule_text?: string;
    last_run?: TaskRun | null;
    runs: TaskRun[];
  }[];
}

export interface CtSummary {
  counts_by_status: Record<string, number>;
  by_department: { code: string; name: string; counts: Record<string, number> }[];
  loads?: { lanes: Lane[] } | null;
  refreshed_at?: string | null;
  error?: string | null;
}

export interface Lane {
  lane: string;
  name: string;
  tables: number;
  loaded_24h: number;
  counts: Record<string, number>;
  on_schedule: number;
  last_load?: string | null;
}

export interface LoadTable {
  lane: string;
  lane_name: string;
  table: string;
  status: string;
  reason: string;
  last_start?: string | null;
  last_end?: string | null;
  last_ok?: string | null;
  rows_24h?: number | null;
  success_rate_7d?: number | null;
}

export interface Loads {
  lanes: Lane[];
  tables: LoadTable[];
}

export interface Dfs {
  reports: Record<string, unknown>[];
  jobs: Record<string, unknown>[];
  error?: string | null;
}

export interface Dataset {
  code: string;
  name: string;
  owner_dept?: string;
  source_object?: string;
  cadence_minutes?: number;
  freshness: Freshness;
  as_of?: string | null;
  last_refresh?: {
    started_at?: string | null;
    finished_at?: string | null;
    verdict?: "ok" | "rejected" | "failed" | string;
    rows?: number | null;
    reason?: string | null;
  } | null;
}

export interface RefreshRow {
  started_at?: string | null;
  finished_at?: string | null;
  verdict?: string;
  rows?: number | null;
  as_of?: string | null;
  reason?: string | null;
  [k: string]: unknown;
}

export interface AdminUserRow {
  id: string;
  emp_code: string;
  display_name: string;
  email?: string | null;
  designation?: string | null;
  department?: string | null;
  location_code?: string | null;
  status: string;
  roles: string[];
  last_login_at?: string | null;
}

export interface AdminUserDetail extends AdminUserRow {
  role_grants: { role_code: string; source: "rule" | "manual" | string; valid_to?: string | null; granted_by?: string | null }[];
  scope_grants: { id?: string; grant_id?: string; node: OrgNode; source: string; valid_to?: string | null }[];
  sessions?: { id?: string; created_at?: string; last_seen_at?: string; ip?: string; provider?: string }[];
  has_local_password: boolean;
  effective?: { roles: string[]; permissions: string[]; scope_label: string; departments: string[] } | null;
}

export interface Role {
  code: string;
  name: string;
  description?: string;
  permissions: string[];
  user_count: number;
}

export interface AuditRow {
  ts: string;
  actor_emp_code?: string | null;
  actor_name?: string | null;
  action: string;
  object_type?: string | null;
  object_id?: string | null;
  ip?: string | null;
  details?: unknown;
}

export interface Job {
  code: string;
  name: string;
  schedule?: string;
  last_run?: { status: string; started_at?: string | null; finished_at?: string | null; message?: string | null } | null;
  next_run_at?: string | null;
  enabled: boolean;
}

// ---- Logs (actions + access) ----
export interface ActionLog {
  id: string;
  ts: string;
  actor_emp_code?: string | null;
  actor_name?: string | null;
  action: string;
  outcome: "ok" | "denied" | "failed" | string;
  object_type?: string | null;
  object_id?: string | null;
  ip?: string | null;
  user_agent?: string | null;
  details?: Record<string, unknown> | null;
  request_id?: string | null;
}

export interface AccessLog {
  id: string;
  ts: string;
  actor_emp_code?: string | null;
  actor_name?: string | null;
  kind: "page" | "api" | string;
  method?: string | null;
  path: string;
  query?: string | null;
  status?: number | null;
  ms?: number | null;
  ip?: string | null;
  user_agent?: string | null;
  request_id?: string | null;
}

export interface LogSummary {
  actions: number;
  denied: number;
  failed: number;
  page_views: number;
  api_calls: number;
  active_users: number;
  top_paths: { path: string; n: number }[];
  top_actors: { emp_code: string; name: string; n: number }[];
}

export type MyActivityRow = (ActionLog & { type: "action" }) | (AccessLog & { type: "view" });

// ---- Report library ----
export type ReportKind = "table" | "link" | "portal" | "file" | "control_tower";

export interface TreeRef {
  tree: string;
  name: string;
  can_edit: boolean;
}

export interface Folder {
  id: string;
  parent_id: string | null;
  name: string;
  name_hi?: string | null;
  description?: string | null;
  icon?: string | null;
  sort_order: number;
  audience_roles: string[];
  item_count?: number;
}

export interface ReportBrief {
  code: string;
  name: string;
  kind: ReportKind | string;
  status: string;
  description?: string | null;
  owner_dept?: string | null;
}

export interface FolderItem {
  id: string;
  folder_id: string;
  kind: "report" | "portal" | "link" | string;
  sort_order: number;
  title: string;
  report?: ReportBrief | null;
  portal?: { id: string; code: string; name: string; url: string; status?: PortalStatus } | null;
  url?: string | null;
}

export interface Tree {
  tree: string;
  can_edit: boolean;
  folders: Folder[];
  items: FolderItem[];
}

export interface LibrarySearchHit {
  type: "folder" | "item";
  tree: string;
  folder_id: string;
  path_names: string[];
  title: string;
  report_code?: string | null;
  portal_id?: string | null;
  url?: string | null;
}

export interface ReportParam {
  name: string;
  label?: string;
  type?: "text" | "date" | "select" | "number" | string;
  options?: string[];
  default?: string | null;
  required?: boolean;
}

export interface Report extends ReportBrief {
  layer: "central" | "department" | string;
  query_code?: string | null;
  url?: string | null;
  portal_code?: string | null;
  file_path?: string | null;
  ct_report_id?: string | null;
  audience_roles: string[];
  tags: string[];
  params?: ReportParam[];
  placements?: { tree: string; folder_id: string; path_names: string[] }[];
  ct_status?: CtReport | null;
}

export interface ReportWrite {
  code: string;
  name: string;
  description: string;
  layer: string;
  owner_dept: string;
  kind: string;
  query_code?: string | null;
  url?: string | null;
  portal_code?: string | null;
  file_path?: string | null;
  ct_report_id?: string | null;
  status: string;
  audience_roles: string[];
  tags: string[];
}

export interface ImportNode {
  line: number;
  depth: number;
  type: "folder" | "item";
  name: string;
  ref?: string | null;
  status: "new" | "existing" | "error";
  message?: string | null;
  children: ImportNode[];
}

export interface ImportPreview {
  nodes: ImportNode[];
  counts: { new_folders: number; existing_folders: number; items: number; errors: number };
}

export interface DeptMapRow {
  hr_department_id: number | string;
  hr_department_name: string;
  portal_dept_code: string | null;
  employees: number;
}

export interface RoleRule {
  id: string | number;
  priority: number;
  role_code: string;
  match: Record<string, unknown>;
  note?: string | null;
  is_active: boolean;
  holders: number;
}

export interface JobRun {
  id?: string;
  status: string;
  started_at?: string | null;
  finished_at?: string | null;
  message?: string | null;
  rows?: number | null;
  triggered_by?: string | null;
  [k: string]: unknown;
}
