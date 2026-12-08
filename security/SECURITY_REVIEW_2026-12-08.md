# V2Pulse security review — 08-Dec-2026

Scope: the whole `pulse/` application on branch `security-hardening` (made from `dev`), the IIS site config and the
live server at v2pulse.v2retail.com. Methods:

- **SAST**: bandit 1.9.4 over `pulse/` (excluding the built bundle `pulse/static`), pip-audit over `requirements.txt`,
  pyflakes on every changed file.
- **White box**: manual review of every route module, split in five areas (auth/IAM/core, MIS engine/data/dumps,
  modules a–l, modules m–z, hand-written front-end JS/HTML). All 3,762 routes were enumerated from the app; every API
  route requires sign-in plus a permission (only `/auth/*` sign-in endpoints, `/healthz` and static page shells are
  public).
- **Grey box**: permission model, object ownership (IDOR), store scope, maker/approver flows, exports.
- **Black box** (non-destructive, from the server): headers, TLS, methods, CORS, path traversal, soft-404s, error
  verbosity, login responses.

## Fixed in this branch

| Severity | Area | Fix |
|---|---|---|
| High | `modules/admin.py` grant role | A user manager could grant any role (except PORTAL_ADMIN), including to themselves. Now checks that the granter holds every permission of the role. Only PORTAL_ADMIN can remove PORTAL_ADMIN; deleting a role applies the same check. |
| High | `mis_engine/routes/sf_vert_inv_art.py` `_norm_dim` | SQL injection through a `PM:<col>` dimension name (reached from vert-inv-art and inv-report run/values/export). Names containing `"` are refused. |
| High | `modules/masters.py` export | Store-scoped users downloading a master got the prebuilt all-stores file. The prebuilt file is now used only for unscoped masters or company-scope users. |
| Medium | `modules/assist.py` | "Ask" on a report/BI dataset ran with only mis.view/analytics.view; now needs reports.view. |
| Medium | `auth/routes.py`, `auth/entra.py` | Login timing enumeration (dummy PBKDF2 for unknown users); Entra sign-in state bound to the browser (login CSRF); previous session revoked on sign-in; logout requires the CSRF token; `exp/iat/aud/iss` required in id tokens; `safe_next` rejects control characters; error text no longer put in redirect URLs. |
| Medium | Exports (CSV / XLSX) | Formula injection: cells starting `= + - @` written as text in masters, reports, SOP checklist, admin logs, MIS explorers, MIS engine (xlsxwriter `strings_to_formulas: False`, openpyxl cells forced to text, CSV prefixed `'`), and the client-side CSV exports in 10 pages. |
| Medium | Front-end | Stored XSS in report-builder saved views, attribute XSS on the gap page, `javascript:` URLs in data-driven links (rodash, retail-ops nav, stmj, pd-nomfab, nomfab-weave, pd-weave-wise), ~30 unescaped values; every `esc()` now also encodes `'`. |
| Low | `web.py` | Added Permissions-Policy, Cross-Origin-Opener-Policy, Cross-Origin-Resource-Policy, X-Permitted-Cross-Domain-Policies, `Cache-Control: no-cache` on HTML. |
| Low | `deploy/iis-site/web.config` | Removed `Server` and `X-Powered-By` banners; TRACE/TRACK refused (tested on a temporary IIS site). |
| Low | misc | SPA path check separator (`app.py`), portal `health_url` scheme check, announcement links reject `//host`, store-master upload type/size check, `assert` used for validation replaced, built-by/operator taken from the signed-in user, export filename sanitised, md5/sha1 cache keys marked `usedforsecurity=False`, cookie deletion carries Secure/HttpOnly/SameSite. |

## Scanner results

- bandit HIGH: 11 → 0. Remaining hits (874 × B608, 40 × B110, 2 × B112, 2 × B101) were each traced by hand: SQL
  strings join only module constants or allow-listed identifiers, values are bound. They are recorded in
  `security/bandit-baseline.json`; re-scan with `bandit -r pulse -x pulse/static -b security/bandit-baseline.json` to
  see only new findings.
- pip-audit: only `filelock 3.32.7` (40 advisories), pulled in by `snowflake-connector-python 4.8.0` which requires
  `filelock<4`. Connector 5.2.0 drops filelock but rewrites key-pair auth in native code, which breaks the app's
  clock-skew patch in `data/snowflake.py` (tested). See decisions.

## Open — needs a decision (not changed)

Server / infrastructure:
1. TLS certificate `*.v2retail.com` expires **21-Dec-2026**.
2. TLS 1.2 accepts weak suites (CBC-SHA1 and non-forward-secret RSA: AES128-SHA, AES128-SHA256, AES256-GCM-SHA384,
   ECDHE-RSA-AES128-SHA). Fix in Windows Schannel cipher order; affects every IIS site on the server.
3. Port 8881 answers plain HTTP on the LAN (firewall rule "V2Pulse 8881"). IIS proxies to 127.0.0.1, so uvicorn can
   bind 127.0.0.1 and the rule can go — unless something calls 8881 directly.
4. HSTS `max-age=86400` → `31536000` (env.bat `PULSE_HSTS_MAX_AGE_S`). uvicorn `--no-server-header`.
5. Sessions never expire (`session_never_expire=True`, user decision 23-Nov).
6. filelock / Snowflake connector 5.x (needs the server clock fixed first, then the clock patch removed).

Application:
7. MIS explorers have no store/region row scope (anyone with mis.view sees all stores).
8. Private MIS report definitions readable/runnable by slug by any mis.view user (schedules depend on slug lookups).
9. Dump Scheduler output folder can be any drive or UNC path (NTLM leak / arbitrary write for dumps.manage users).
10. User managers can set passwords / re-link email / grant scope for users with more permissions; can force-sign-out admins.
11. Entra account linking by email/UPN claims (guest-user takeover risk) — link on `oid` or require tenant + non-guest.
12. Audit cockpit company-wide data behind reports.view only; gap action history not store-scoped.
13. Weave photo approvals: same user can approve L1/L2/FINAL and their own upload.
14. SCM custom SQL runs on the normal MIS role (no read-only role / schema allow-list); `GET /custom/{slug}` open to mis.view.
15. Smaller: simulation rebuild open to simulation.view; favourites show titles of items the user can't open;
    `/values` and some caches unbounded; template upload has no owner check; dump CSVs not formula-escaped;
    PBKDF2 310k → 600k; default DB credentials in `config.py`; `pdbody_edit` editor hard-coded to one employee code.
