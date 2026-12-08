# V2Pulse API — Phase 0 contract

All JSON. Auth is a server-side session: HTTP-only cookie `pulse_sid` (SameSite=Lax).
Every mutating request (POST/PUT/PATCH/DELETE) must send header `X-CSRF-Token` equal to
the `pulse_csrf` cookie (readable by JS). The SPA is served by the same origin, so
`fetch(url, {credentials: "same-origin"})` is enough.

Errors are RFC 9457 problem details: `{type, title, status, detail, trace_id}`.
401 = not signed in (SPA redirects to /login). 403 = signed in but not allowed.

List responses use the envelope:

```json
{ "data": [...], "meta": {"as_of": "...", "freshness": "ok|stale|late|unknown", "dataset": "...", "scope": "..."}, "next_cursor": null }
```

`meta` is present on data endpoints; `as_of` is ISO-8601 UTC. Display times in IST.

## Auth

| Method | Path | Body / query | Returns |
| --- | --- | --- | --- |
| GET | `/auth/providers` | | `{providers: [{id: "entra"|"local"|"dev", label, url?}]}` (url = full-page redirect for entra) |
| GET | `/auth/entra/login?next=/x` | | 302 to Microsoft; callback lands back on `next` |
| POST | `/auth/local/login` | `{emp_code, password}` | `{ok: true}` + cookies; 401 problem on failure; 429 when locked |
| GET | `/auth/dev/users` | dev only | `{users: [{emp_code, display_name, roles: [..], location}]}` |
| POST | `/auth/dev/login` | `{emp_code}` dev only | `{ok: true}` |
| POST | `/auth/logout` | | `{ok: true}` |

## Me

`GET /api/v1/me`

```json
{
  "user": {"id": "uuid", "emp_code": "V23375", "display_name": "Nikhil", "email": "...",
           "designation": "...", "department": "...", "location": {"code": "RH01", "name": "HO-NEW"}},
  "roles": ["PORTAL_ADMIN", "PLATFORM"],
  "permissions": ["portals.view", "ct.view", "..."],
  "scope": {"all": true, "label": "Company · 467 stores", "store_count": 467,
            "nodes": [{"id": "uuid", "type": "company|zone|region|cluster|store|site|dept_root|dept|hr_dept", "code": "V2", "name": "V2 Retail"}]},
  "nav": [{"key": "home", "label": "Home", "path": "/", "icon": "home"}],
  "lang": "en"
}
```

`PUT /api/v1/me/prefs` body `{lang?: "en"|"hi", pinned_portals?: [portal_id]}`.

## Portal directory (the centre of Phase 0)

`GET /api/v1/portals` → only portals the user may open.

```json
{ "data": [{
    "id": "uuid", "code": "report-portal", "name": "Report Portal", "description": "...",
    "category": "Data & Reports", "url": "http://DataCenter.v2rd.com:8874",
    "owner_dept": "PLATFORM", "owner_name": "...", "login": "own|sso|none",
    "network": "lan|internet", "icon": "chart", "tags": ["reports"],
    "pinned": false, "status": "up|down|degraded|unknown|unchecked",
    "status_checked_at": "...", "latency_ms": 120, "status_detail": "HTTP 200",
    "how_to_get_access": "..."
  }],
  "meta": {"categories": ["Data & Reports", "HR & People", "..."]} }
```

`POST /api/v1/portals/{id}/open` → records the click (audit + usage), returns `{url}`; SPA then opens it in a new tab.
`PUT /api/v1/portals/{id}/pin` / `DELETE /api/v1/portals/{id}/pin`.

Admin (`portals.manage`):
`GET /api/v1/admin/portals` (all, incl. inactive + audience), `POST /api/v1/admin/portals`, `PUT /api/v1/admin/portals/{id}`,
`POST /api/v1/admin/portals/{id}/check` (runs the health check now).
Portal write body: `{code, name, description, category, url, health_url?, owner_dept, owner_name, login, network, icon, tags, audience_roles: [role_code] (empty = everyone), how_to_get_access, is_active, sort_order}`.

## Home

`GET /api/v1/home`

```json
{ "greeting_name": "Nikhil",
  "alerts": [{"severity": "red|amber", "title": "...", "detail": "...", "link": "/control-tower"}],
  "pinned_portals": [/* portal objects */], "recent_portals": [/* portal objects */],
  "datasets": [{"code": "store_directory", "name": "...", "freshness": "ok", "as_of": "..."}],
  "ct_summary": {"counts": {"FAILED": 1, "STALE": 2, "OK": 30}, "refreshed_at": "..."} | null,
  "my_scope": {"label": "...", "store_count": 12} }
```

## Org

`GET /api/v1/org/stores?q=&zone=&region=&cluster=&cursor=&limit=` → envelope; rows
`{store_code, store_name, state, zone_code, region_code, cluster_code, cluster_head_ecode, cluster_head_name}`.
Rows are limited by the caller's scope (enforced by Postgres RLS).

## Control Tower (`ct.view` own departments; `ct.view_all` everything)

All return the envelope with `meta.as_of` = when the snapshot was taken.

- `GET /api/v1/control-tower/summary` → `{data: {counts_by_status, by_department: [{code, name, counts}], loads: {lanes: [...]}, refreshed_at, error}}`
- `GET /api/v1/control-tower/reports?department=&status=` → rows `{id, name, department, status (FAILED|STALE|SUSPENDED|WARN|RUNNING|OK|UNMONITORED), reasons[], owner, runner, schedule_note, freshness: {ts, source, age_hours, error}, max_age_hours, last_run: {state, completed, error}, next_run, tasks[]}`
- `GET /api/v1/control-tower/reports/{id}` → one report with `task_details: [{fqn, name, state, health, schedule_text, last_run, runs: [{state, scheduled, started, completed, duration_s, error}]}]`
- `GET /api/v1/control-tower/loads` → `{lanes: [{lane, name, tables, loaded_24h, counts, on_schedule, last_load}], tables: [{lane, lane_name, table, status (FAILED|STUCK|LATE|PARTIAL|RUNNING|OK|RETIRED), reason, last_start, last_end, last_ok, rows_24h, success_rate_7d}]}` (`ct.view_all` only)
- `GET /api/v1/control-tower/dfs` → `{reports: [...], jobs: [...], error}` (`ct.view_all` only)

## Data platform (`data.view`; refresh needs `data.refresh`)

- `GET /api/v1/data/datasets` → rows `{code, name, owner_dept, source_object, cadence_minutes, freshness: ok|stale|late|unknown, as_of, last_refresh: {started_at, finished_at, verdict: ok|rejected|failed, rows, reason}}`
- `POST /api/v1/data/datasets/{code}/refresh` → 202 `{job_run_id}`
- `GET /api/v1/data/datasets/{code}/refreshes` → envelope of refresh log rows

## Admin

- `GET /api/v1/admin/users?q=&status=&cursor=&limit=` (`admin.users.view`) → rows `{id, emp_code, display_name, email, designation, department, location_code, status, roles[], last_login_at}`
- `GET /api/v1/admin/users/{id}` → user + `role_grants: [{role_code, source: rule|manual, valid_to, granted_by}]`, `scope_grants: [{node, source, valid_to}]`, `sessions`, `has_local_password`
- `POST /api/v1/admin/users/{id}/roles` `{role_code, valid_to?, reason}` / `DELETE /api/v1/admin/users/{id}/roles/{role_code}` (`admin.users.manage`)
- `POST /api/v1/admin/users/{id}/scopes` `{node_id, valid_to?, reason}` / `DELETE /api/v1/admin/users/{id}/scopes/{grant_id}`
- `POST /api/v1/admin/users/{id}/local-password` `{password}` → sets break-glass password
- `PUT /api/v1/admin/users/{id}/email` `{email}` → manual email link for Entra sign-in
- `GET /api/v1/admin/org/nodes?type=&q=` → nodes for scope pickers
- `GET /api/v1/admin/roles` → `[{code, name, description, permissions[], user_count}]`
- `GET /api/v1/admin/audit?actor=&action=&from=&to=&cursor=` (`admin.audit.view`) → rows `{ts, actor_emp_code, actor_name, action, object_type, object_id, ip, details}`
- `GET /api/v1/admin/jobs` (`admin.jobs.view`) → `[{code, name, schedule, last_run: {status, started_at, finished_at, message}, next_run_at, enabled}]`
- `POST /api/v1/admin/jobs/{code}/run` → 202

## Health

`GET /healthz` → `{ok, db, version}` (no auth).

## Logs (every action and every view)

API calls are logged server-side automatically. The SPA additionally reports page views.

- `POST /api/v1/log/view` body `{path, title, csrf?}` → 202. Sent on every SPA route change after
  login, de-duplicated client-side (same path within 2 s). Sent with `navigator.sendBeacon`
  when available — beacons cannot set headers, so **this one endpoint accepts the CSRF token
  in the body as `csrf`**; with `fetch` (keepalive) the normal `X-CSRF-Token` header is sent.
- `GET /api/v1/admin/logs/summary?from=&to=` (`admin.audit.view`) →
  `{actions, denied, failed, page_views, api_calls, active_users, top_paths: [{path, n}], top_actors: [{emp_code, name, n}]}`
  (bare object or envelope; the SPA accepts both).
- `GET /api/v1/admin/logs/actions?actor=&action=&q=&outcome=&object_type=&object_id=&request_id=&from=&to=&cursor=&limit=` →
  envelope rows `{id, ts, actor_emp_code, actor_name, action, outcome (ok|denied|failed), object_type, object_id, ip, user_agent, details (object), request_id}`.
  `action` is a prefix filter (e.g. `admin.` or `auth.login`); the SPA sends its Action box as `action`.
- `GET /api/v1/admin/logs/access?actor=&kind=page|api&path=&status=&request_id=&from=&to=&cursor=&limit=` →
  envelope rows `{id, ts, actor_emp_code, actor_name, kind, method, path, query, status, ms, ip, user_agent, request_id}`.
- Both list endpoints accept `&format=csv` and stream a CSV (max 100,000 rows; the export is itself logged).
  `from`/`to` are `YYYY-MM-DD` IST dates, inclusive; the SPA defaults both to today (IST).
- `GET /api/v1/me/activity?cursor=` → envelope of the signed-in user's own actions and page views,
  rows carry `type: "action"|"view"` plus the fields above, newest first.

## Report library

Nav item `reports` (path `/reports`, permission `reports.view`). Catalog admin needs `reports.manage`.
Per-tree editing is decided by the API (`can_edit`), not by a permission string.

- `GET /api/v1/reports/trees` → `{data: [{tree: "central"|"dept:HR", name, can_edit}]}`
- `GET /api/v1/reports/tree?tree=central` → `{data: {tree, can_edit, folders: [{id, parent_id, name, name_hi, description, icon, sort_order, audience_roles, item_count}], items: [{id, folder_id, kind: report|portal|link, sort_order, title, report?: {code, name, kind, status, description, owner_dept}, portal?: {id, code, name, url, status}, url?}]}}`
  — only folders and items the user may see. Unlimited depth.
- `GET /api/v1/reports/search?q=` → `{data: [{type: folder|item, tree, folder_id, path_names: [...], title, report_code?, portal_id?, url?}]}` (SPA searches from 2 characters).
- `GET /api/v1/reports/catalog?q=&kind=&layer=&owner_dept=` → envelope of reports.
- `GET /api/v1/reports/{code}` → report `{code, name, description, kind: table|link|portal|file|control_tower, status: draft|live|deprecated, layer, owner_dept, query_code?, url?, portal_code?, file_path?, ct_report_id?, audience_roles, tags, params?: [{name, label?, type: text|date|number|select, options?, default?, required?}], placements: [{tree, folder_id, path_names}], ct_status?: <control-tower report object>}`
  (`params` drives the viewer's filter form; `ct_status` is optional — without it the SPA calls `/control-tower/reports/{ct_report_id}`).
- `GET /api/v1/reports/{code}/data?<param>=..&sort=col&dir=asc|desc&cursor=&limit=` → envelope
  `{data: rows, meta: {as_of, freshness, columns: [{name, type: number|text|date}], row_count?}, next_cursor}` (kind=table only);
  `&format=csv` streams CSV.
- `POST /api/v1/reports/{code}/open` → `{url}` (logged). For kind=portal the server resolves the portal URL.
- `GET /api/v1/reports/{code}/file` → file download (kind=file).

Folder edits (need `can_edit` on the tree; all logged):

- `POST /api/v1/reports/folders` `{tree, parent_id|null, name, name_hi?, description?, icon?, audience_roles?}` → folder
- `PUT /api/v1/reports/folders/{id}` `{name?, name_hi?, description?, icon?, audience_roles?}`
- `POST /api/v1/reports/folders/{id}/move` `{parent_id|null, sort_order}` — **`sort_order` is the 0-based target
  position among the new siblings after the move**; the server renumbers siblings. Moving into its own subtree → 409.
- `DELETE /api/v1/reports/folders/{id}` → archives the subtree.
- `POST /api/v1/reports/folders/{id}/items` `{kind, report_code?|portal_id?|url?, title?}`
- `PUT /api/v1/reports/items/{id}` `{title?, sort_order?, folder_id?}` — `sort_order` is the 0-based target position, as above.
- `DELETE /api/v1/reports/items/{id}`
- `POST /api/v1/reports/import/preview` `{tree, target_folder_id|null, mode: merge|replace, text}` →
  `{data: {nodes: [{line, depth, type: folder|item, name, ref?, status: new|existing|error, message?, children: [...]}], counts: {new_folders, existing_folders, items, errors}}}`
- `POST /api/v1/reports/import/apply` (same body) → `{data: {import_id, counts}}`; 422 if the design has errors.

Paste-design formats (parsed server-side; the mock implements the same rules):

```
Indented outline (2 spaces or a tab per level):
Sales
  Daily
    TD-MTD sales | report:RXL_TDMTD
    Store dashboard | https://example/x
  Monthly
Stock
  Ageing | portal:report-portal

Excel paste: columns Level1 ⇥ Level2 ⇥ …; the last cell may be "Title | ref".
Rows give full paths; blank leading cells repeat the row above.
ref = report:<code> | portal:<code> | https?://url
```

A line with a `| ref` is an item; a line without is a folder. A file is treated as an Excel
paste when any line has a tab after non-whitespace text. Errors: indentation jumping more than
one level, an unknown report/portal code, a malformed ref, an item with children.

Admin catalog (`reports.manage`): `POST /api/v1/admin/reports`, `PUT /api/v1/admin/reports/{code}` with body
`{code, name, description, layer: central|department, owner_dept, kind, query_code?|url?|portal_code?|file_path?|ct_report_id?, status: draft|live|deprecated, audience_roles, tags}`.
The SPA sends only the field belonging to the chosen kind (others null); `url` is also allowed for `control_tower` as an optional "open report" link.
