import { api, qs } from "./client";
import type {
  AccessLog,
  ActionLog,
  AdminPortal,
  AdminUserDetail,
  AdminUserRow,
  AuditRow,
  CtReport,
  CtSummary,
  Dataset,
  DeptMapRow,
  JobRun,
  RoleRule,
  DevUser,
  Dfs,
  Envelope,
  Folder,
  FolderItem,
  ImportPreview,
  LibrarySearchHit,
  Report,
  ReportWrite,
  Tree,
  TreeRef,
  Home,
  Job,
  Loads,
  LogSummary,
  Me,
  MyActivityRow,
  OrgNode,
  Portal,
  PortalWrite,
  Provider,
  RefreshRow,
  Role,
  Store,
} from "./types";

const V1 = "/api/v1";

export const auth = {
  providers: () => api.get<{ providers: Provider[] }>("/auth/providers", { silent401: true }),
  localLogin: (emp_code: string, password: string) => api.post<{ ok: boolean }>("/auth/local/login", { emp_code, password }),
  devUsers: () => api.get<{ users: DevUser[] }>("/auth/dev/users", { silent401: true }),
  devLogin: (emp_code: string) => api.post<{ ok: boolean }>("/auth/dev/login", { emp_code }),
  logout: () => api.post<{ ok: boolean }>("/auth/logout"),
};

export const me = {
  get: (silent = false) => api.get<Me>(`${V1}/me`, { silent401: silent }),
  prefs: (p: { lang?: "en" | "hi"; pinned_portals?: string[] }) => api.put<unknown>(`${V1}/me/prefs`, p),
};

export const portals = {
  list: () => api.get<Envelope<Portal[]> & { meta?: { categories?: string[] } }>(`${V1}/portals`),
  open: (id: string) => api.post<{ url: string }>(`${V1}/portals/${id}/open`),
  pin: (id: string) => api.put<unknown>(`${V1}/portals/${id}/pin`),
  unpin: (id: string) => api.del<unknown>(`${V1}/portals/${id}/pin`),
};

export const home = {
  get: () => api.get<Home>(`${V1}/home`),
};

export const org = {
  stores: (p: { q?: string; zone?: string; region?: string; cluster?: string; cursor?: string | null; limit?: number }) =>
    api.get<Envelope<Store[]>>(`${V1}/org/stores${qs(p)}`),
};

export const ct = {
  summary: () => api.get<Envelope<CtSummary>>(`${V1}/control-tower/summary`),
  reports: (p: { department?: string; status?: string }) => api.get<Envelope<CtReport[]>>(`${V1}/control-tower/reports${qs(p)}`),
  report: (id: string) => api.get<Envelope<CtReport> | CtReport>(`${V1}/control-tower/reports/${encodeURIComponent(id)}`),
  loads: () => api.get<Envelope<Loads> | Loads>(`${V1}/control-tower/loads`),
  dfs: () => api.get<Envelope<Dfs> | Dfs>(`${V1}/control-tower/dfs`),
};

export const data = {
  datasets: () => api.get<Envelope<Dataset[]>>(`${V1}/data/datasets`),
  refresh: (code: string) => api.post<{ job_run_id: string }>(`${V1}/data/datasets/${code}/refresh`),
  refreshes: (code: string) => api.get<Envelope<RefreshRow[]>>(`${V1}/data/datasets/${code}/refreshes`),
};

export const admin = {
  users: (p: { q?: string; status?: string; cursor?: string | null; limit?: number }) =>
    api.get<Envelope<AdminUserRow[]>>(`${V1}/admin/users${qs(p)}`),
  user: (id: string) => api.get<AdminUserDetail>(`${V1}/admin/users/${id}`),
  addRole: (id: string, body: { role_code: string; valid_to?: string | null; reason: string }) =>
    api.post<unknown>(`${V1}/admin/users/${id}/roles`, body),
  removeRole: (id: string, role: string) => api.del<unknown>(`${V1}/admin/users/${id}/roles/${encodeURIComponent(role)}`),
  addScope: (id: string, body: { node_id: string; valid_to?: string | null; reason: string }) =>
    api.post<unknown>(`${V1}/admin/users/${id}/scopes`, body),
  removeScope: (id: string, grantId: string) => api.del<unknown>(`${V1}/admin/users/${id}/scopes/${grantId}`),
  setPassword: (id: string, password: string) => api.post<unknown>(`${V1}/admin/users/${id}/local-password`, { password }),
  setEmail: (id: string, email: string) => api.put<unknown>(`${V1}/admin/users/${id}/email`, { email }),
  nodes: (p: { type?: string; q?: string }) => api.get<Envelope<OrgNode[]> | OrgNode[]>(`${V1}/admin/org/nodes${qs(p)}`),
  roles: () => api.get<Envelope<Role[]> | Role[]>(`${V1}/admin/roles`),
  audit: (p: { actor?: string; action?: string; from?: string; to?: string; cursor?: string | null }) =>
    api.get<Envelope<AuditRow[]>>(`${V1}/admin/audit${qs(p)}`),
  jobs: () => api.get<Envelope<Job[]> | Job[]>(`${V1}/admin/jobs`),
  runJob: (code: string) => api.post<unknown>(`${V1}/admin/jobs/${code}/run`),
  portals: () => api.get<Envelope<AdminPortal[]> | AdminPortal[]>(`${V1}/admin/portals`),
  createPortal: (body: PortalWrite) => api.post<AdminPortal>(`${V1}/admin/portals`, body),
  updatePortal: (id: string, body: PortalWrite) => api.put<AdminPortal>(`${V1}/admin/portals/${id}`, body),
  checkPortal: (id: string) => api.post<unknown>(`${V1}/admin/portals/${id}/check`),
  departments: () => api.get<{ data: DeptMapRow[]; functional_departments: { code: string; name: string }[] }>(`${V1}/admin/departments`),
  setDepartment: (hrId: string | number, portal_dept_code: string | null) => api.put<unknown>(`${V1}/admin/departments/${hrId}`, { portal_dept_code }),
  roleRules: () => api.get<Envelope<RoleRule[]>>(`${V1}/admin/role-rules`),
  revokeSessions: (id: string) => api.post<unknown>(`${V1}/admin/users/${id}/sessions/revoke`),
  jobRuns: (code: string) => api.get<Envelope<JobRun[]>>(`${V1}/admin/jobs/${code}/runs`),
};

/** Some contract endpoints return a bare array/object, others an envelope; normalise both. */
export function unwrap<T>(r: Envelope<T> | T): { data: T; meta?: Envelope<T>["meta"]; next_cursor?: string | null } {
  if (r && typeof r === "object" && "data" in (r as object) && !Array.isArray(r)) {
    const e = r as Envelope<T>;
    return { data: e.data, meta: e.meta, next_cursor: e.next_cursor };
  }
  return { data: r as T };
}

export type ActionFilter = {
  actor?: string;
  action?: string;
  outcome?: string;
  object_type?: string;
  object_id?: string;
  from?: string;
  to?: string;
  q?: string;
  request_id?: string;
  cursor?: string | null;
  limit?: number;
};
export type AccessFilter = {
  actor?: string;
  kind?: string;
  path?: string;
  status?: string;
  from?: string;
  to?: string;
  request_id?: string;
  cursor?: string | null;
  limit?: number;
};

export const logs = {
  actions: (p: ActionFilter) => api.get<Envelope<ActionLog[]>>(`${V1}/admin/logs/actions${qs(p)}`),
  access: (p: AccessFilter) => api.get<Envelope<AccessLog[]>>(`${V1}/admin/logs/access${qs(p)}`),
  summary: (p: { from?: string; to?: string }) => api.get<LogSummary | Envelope<LogSummary>>(`${V1}/admin/logs/summary${qs(p)}`),
  csvUrl: (tab: "actions" | "access", p: Record<string, string | number | undefined | null>) =>
    `${V1}/admin/logs/${tab}${qs({ ...p, cursor: undefined, format: "csv" })}`,
  myActivity: (cursor?: string | null) => api.get<Envelope<MyActivityRow[]>>(`${V1}/me/activity${qs({ cursor })}`),
};

export interface FolderWrite {
  name?: string;
  name_hi?: string | null;
  description?: string | null;
  icon?: string | null;
  audience_roles?: string[];
}

export const library = {
  trees: () => api.get<Envelope<TreeRef[]>>(`${V1}/reports/trees`),
  tree: (tree: string) => api.get<Envelope<Tree>>(`${V1}/reports/tree${qs({ tree })}`),
  search: (q: string) => api.get<Envelope<LibrarySearchHit[]>>(`${V1}/reports/search${qs({ q })}`),
  catalog: (p: { q?: string; kind?: string; layer?: string; owner_dept?: string }) => api.get<Envelope<Report[]>>(`${V1}/reports/catalog${qs(p)}`),
  report: (code: string) => api.get<Report | Envelope<Report>>(`${V1}/reports/${encodeURIComponent(code)}`),
  data: (code: string, p: Record<string, string | number | undefined | null>) =>
    api.get<Envelope<Record<string, unknown>[]>>(`${V1}/reports/${encodeURIComponent(code)}/data${qs(p)}`),
  csvUrl: (code: string, p: Record<string, string | number | undefined | null>) =>
    `${V1}/reports/${encodeURIComponent(code)}/data${qs({ ...p, cursor: undefined, format: "csv" })}`,
  fileUrl: (code: string) => `${V1}/reports/${encodeURIComponent(code)}/file`,
  open: (code: string) => api.post<{ url: string }>(`${V1}/reports/${encodeURIComponent(code)}/open`),
  createFolder: (b: FolderWrite & { tree: string; parent_id: string | null; name: string }) => api.post<Folder>(`${V1}/reports/folders`, b),
  updateFolder: (id: string, b: FolderWrite) => api.put<Folder>(`${V1}/reports/folders/${id}`, b),
  moveFolder: (id: string, parent_id: string | null, sort_order: number) => api.post<Folder>(`${V1}/reports/folders/${id}/move`, { parent_id, sort_order }),
  deleteFolder: (id: string) => api.del<unknown>(`${V1}/reports/folders/${id}`),
  addItem: (folderId: string, b: { kind: string; report_code?: string; portal_id?: string; url?: string; title?: string }) =>
    api.post<FolderItem>(`${V1}/reports/folders/${folderId}/items`, b),
  updateItem: (id: string, b: { title?: string; sort_order?: number; folder_id?: string }) => api.put<FolderItem>(`${V1}/reports/items/${id}`, b),
  deleteItem: (id: string) => api.del<unknown>(`${V1}/reports/items/${id}`),
  importPreview: (b: { tree: string; target_folder_id: string | null; mode: "merge" | "replace"; text: string }) =>
    api.post<Envelope<ImportPreview>>(`${V1}/reports/import/preview`, b),
  importApply: (b: { tree: string; target_folder_id: string | null; mode: "merge" | "replace"; text: string }) =>
    api.post<Envelope<{ import_id: string; counts: ImportPreview["counts"] }>>(`${V1}/reports/import/apply`, b),
  adminCreate: (b: ReportWrite) => api.post<Report>(`${V1}/admin/reports`, b),
  adminUpdate: (code: string, b: ReportWrite) => api.put<Report>(`${V1}/admin/reports/${encodeURIComponent(code)}`, b),
};
