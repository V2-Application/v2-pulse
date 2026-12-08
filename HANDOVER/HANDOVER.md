# V2Pulse MIS: handover (as of 16-Nov-2026)

Written for a colleague who will take over or share V2Pulse MIS work from **Nikhil Vig (RTNR63)**.
After the setup steps below you can do what Nikhil does: change the MIS explorers, deploy them, and
manage their Snowflake builds, presets and permissions, either by hand or with Claude Code.

Folder contents:

| Path | What |
|---|---|
| `HANDOVER.md` | This file: access, how things work, how to deploy, open items |
| `CLAUDE.md` | Standing instructions for Claude Code. Put it where your Claude reads it (step 6). |
| `START_PROMPT.md` | The first message to paste into Claude Code |
| `knowledge/*.md` | Detailed notes per report or feature: decisions, table names, traps, dates. **Read these before changing anything.** |
| `tools/pulse_fetch.sh`, `tools/pulse_deploy.sh` | Safe edit-and-deploy scripts (conflict check + automatic backup) |

---

## 1. What V2Pulse MIS is

- **URL:** http://v2pulse.v2retail.com:8881 (same as 192.168.151.27:8881). MIS workspace: `/mis`.
  Health check: `GET /healthz` returns `{"ok":true,"db":true}`.
- **Server:** DataCenter (192.168.151.27). It runs three Windows services (NSSM): `V2Pulse` (API + web, port 8881),
  `V2PulseWorker` (background jobs and explorer builds) and `V2PulseDB` (Postgres 16, localhost:5435 only).
- **Live code = the share** `\\DataCenter\Python\v2pulse` (on the server: `C:\nikhil-project\v2pulse`).
  **There is no git.** Other developers (Akash, Mahesh, the T&A and CEO-cockpit work) edit the same files, sometimes on the same day.
  So: always start from the live file, never from an old copy. Back up before every change (`_pulsebak\<stamp>-<label>`).
- **Data:** Snowflake `V2RETAIL`. V2Pulse's own objects are in schema **`V2RETAIL.PULSE`**, owned by role **`DATA_PLATFORM_ADMIN` (DPA)**.
  The app connects as `PULSE_SVC` / `PULSE_SVC_ROLE`. Its source data is the DFS-published views in `SILVER`, `AKS_SILVER`, `AKS_GOLD` and `BRONZE`.
- **Settings/secrets:** `env.bat` on the share (Snowflake keys in `keys\`, Postgres and SMTP passwords). Never copy it anywhere, never print it.

### MIS tabs that are live (core.js `MIS.VISIBLE`)

| Tab (URL `/mis/<id>`) | Python module (`pulse/modules/`) | Snowflake table(s) | Built by |
|---|---|---|---|
| ST-MJ Explorer `stmj-explorer` | `mis_stmj_explorer.py` | `PULSE.STMJ_EXP` (+`_META`, `_CONFIG`, `_CONFIG_VIEWS`) | worker job, about 05:30 IST |
| ST-ARTICLE `st-art-explorer` | `mis_st_art_explorer.py` | `PULSE.ST_ART_EXP`, side tables `ST_ART_X_*`, view `VW_ST_ART_COMBINED` | worker job, plus task `TASK_REFRESH_ST_ART_X` |
| ST-MJ Vertical `inv-vert-explorer` / ALL-GRID `inv-grid-explorer` | `mis_inv_vert_explorer.py` | `PULSE.INV_MRST_VERT_DAY`, `INV_MRST_VERT_ALL_GRID` | task `TASK_REFRESH_INV_MRST_VERT` (+`_RETRY`) |
| Day Wise Trend `day-trend-explorer` | `mis_day_trend_explorer.py` | `PULSE.DT_TREND_EXP`, `DT_TREND_KPI`, `DT_TREND_CAL` | worker job |
| PO Variant `po-var-explorer` | `mis_po_var_explorer.py` | `PULSE.PO_VAR_EXP` (+`_BASE`, `PO_VAR_PLAN`) | task `TASK_REFRESH_PO_VAR_EXP` |
| T&A Routing `tna-rtng-explorer` | `mis_tna_rtng_explorer.py` | (another developer's) | – |

They all share one engine, **`mis_explorer_engine.py`** (Tree/Detail views, group by, presets, formats, calc columns, exports),
and one front-end page, **`pulse/mis_ui/pages/stmj-explorer.js`** (each explorer is a `register(id, spec)` block at the bottom)
plus `sx-format.js` (Excel-style formatting), `core.js` (MIS shell, tabs, routing) and `mis.css`.
Static files are versioned in `pulse/mis_ui/index.html` (`?v=YYYYMMDDx`). Bump the stamp when you change a .js/.css file.

**Schedule rule (user):** every report has to be rebuilt **before 07:30 IST**. Morning only, no hourly or midday reruns
(DFS loads finish by about 05:00). Current schedule: explorers about 05:30, PO 05:00 and 07:00, vertical 06:45 + retry 07:15, ST_ART_X 07:00 and 07:20.

---

## 2. Access you need (Nikhil or an admin grants these)

| # | Access | Who grants / how | Needed for |
|---|---|---|---|
| 1 | Read/write on `\\DataCenter\Python\v2pulse` | IT / server admin (Windows share + NTFS) | editing code |
| 2 | RDP to DataCenter as a **local Administrator** | IT | running `deploy\update.bat`, reading logs |
| 3 | V2Pulse roles: **PORTAL_ADMIN** + a role with **mis.admin** (PLATFORM or MIS_CENTRAL), and scope **company:V2** | Nikhil / V00743 in V2Pulse **Admin › Users** (Claude is blocked from granting permissions) | admin config saves "for everyone", Rebuild button, scope over all stores |
| 4 | Snowflake login with role **DATA_PLATFORM_ADMIN** (plus read on SILVER/AKS_*/BRONZE) | Snowflake ACCOUNTADMIN (Akash) | creating or altering PULSE tables, procs and tasks with the right owner |
| 5 | **Claude Code** + the shared **`v2` MCP server** (`https://universal-mcp.akash-bab.workers.dev`, header `X-API-Key`) | get your own API key from Akash; do **not** reuse Nikhil's | `sf_query` / `sf_describe_table` / SAP RFC tools from Claude |
| 6 | Claude in Chrome extension, signed in to V2Pulse in that Chrome | yourself | Claude can check pages, the admin API and the access log |

Add the MCP server (in a terminal, using your own key):
```
claude mcp add --transport http --scope user v2 https://universal-mcp.akash-bab.workers.dev --header "X-API-Key: <YOUR_KEY>"
```

---

## 3. How a change is made (the routine)

1. **Read** the matching `knowledge/*.md` note and the live file(s).
2. **Fetch** the files into a work folder (Git Bash):
   `bash tools/pulse_fetch.sh ~/work/<label> pulse/mis_ui/pages/stmj-explorer.js pulse/modules/mis_explorer_engine.py`
3. **Edit** under `~/work/<label>/new/...`. Test locally where you can: `python -c "import ast;ast.parse(open(f).read())"`, `node --check file.js`,
   and try a generated SQL statement on Snowflake with `LIMIT` first.
4. **Deploy:** `bash tools/pulse_deploy.sh ~/work/<label> <label>`. It stops if someone changed a live file meanwhile.
   In that case re-fetch and re-apply your edit; do **not** force it.
5. **If .py/.sql changed:** check that no build is running first:
   `SELECT * FROM V2RETAIL.PULSE.<X>_META ORDER BY STARTED_AT DESC LIMIT 3` (no `BUILDING` row). Then RDP to DataCenter
   and run `C:\nikhil-project\v2pulse\deploy\update.bat` **as Administrator**. It stops the services, installs requirements, migrates and restarts.
   Then check `/healthz`. If the API won't start (502), read the tail of `logs\api.log` first. A failing seed step blocks the whole startup.
6. **If only .js/.css changed:** bump `?v=` in `pulse/mis_ui/index.html`. No restart; Ctrl+F5 in the browser.
7. **Verify** in Chrome (page opens, numbers match the source, no console errors).
8. **Karma:** log the work in your own Karma (Nikhil's habit: one row per feature, subject at least 25 characters, remarks at least 150 words, plain business language).

Rollback = copy the files from `_pulsebak\<stamp>-<label>\` back, then run update.bat if any were .py files.

**Snowflake DDL:** objects created through the `v2` MCP (`sf_query` with `allow_write:true`) end up owned by **ACCOUNTADMIN**.
The DPA tasks and the app then fail with "Unknown user-defined function" or "not authorized". After creating any PULSE object that way, always run:
```sql
GRANT OWNERSHIP ON <TABLE|VIEW|PROCEDURE ...> V2RETAIL.PULSE.<name> TO ROLE DATA_PLATFORM_ADMIN COPY CURRENT GRANTS;
GRANT USAGE ON PROCEDURE ... TO ROLE PULSE_SVC_ROLE;   -- if the app calls it
```

---

## 4. Rules agreed with the business owner (do not break)

1. **No rebuilds unless the user asks.** Never press Rebuild, insert META rows or call build procs "to test". Say a rebuild is needed and wait.
2. **Only Snowflake + Postgres in V2Pulse.** Never write to DFS SQL Server, HRMS or SAP. Never edit DFS-owned SILVER/GOLD views.
3. **No new Snowflake roles or warehouses.** Reuse DATA_PLATFORM_ADMIN. Warehouse size is a cost decision for the owner.
4. **Writes only behind `mis.admin`** and an explicit confirmation in the UI.
5. **Table look is fixed:** Calibri 8 pt, compact, 1.5px black grid lines, headings wrap, rows on one line, every new control 8 pt / 24 px.
   No per-viewer "display settings" panels (built once and rejected).
6. **Decide technical details yourself** (grain, build strategy, columns): investigate, choose sensible defaults, build, and state what you decided.
   Ask the owner only about business/UX choices.
7. **Admin formats/layout apply to everyone.** Per-user state is presets (`<cfg>_VIEWS` table) plus localStorage.
   V00743 (Yogesh Kumar, MIS) is also PORTAL_ADMIN + mis.admin, so their saves change everyone's layout too.
8. **Never total stock across all sources** in the vertical reports (CL_Q double-counts SAP + WM). Show it per source.
9. Store-level pulls include DCs/hubs (WERKS). ZONE `'NA'` is a string. `VW_PRODUCT_MASTER` "major category" is really MC_DESC; use DIM_PRODUCT_V2 / SLV_PRODUCT_MASTER_SNAP.

---

## 5. Known traps

- **Builds stuck in BUILDING:** a worker restart (update.bat, a crash, or TLS/SSL drops to Snowflake, frequent mid-Nov) leaves a META row `BUILDING` for up to 3 h.
  Check `QUERY_HISTORY`. If the CTAS finished but no swap followed, set that META row to `FAILED`. The live table is untouched and the schedule retries.
- **META ids are not monotonic** (AUTOINCREMENT gave 1,101,102,2…). Always `ORDER BY STARTED_AT`.
- **`VW_ST_ART_COMBINED` breaks** when the ST_ART_EXP column count changes ("declared N columns but view produces M").
  The fix is `CALL PULSE.SP_RECREATE_VW_ST_ART_COMBINED()`. A new side table must exist **before** the recreate runs.
- **DFS republishes source views** on every save, sometimes with a filter (an 872-row build from one store) or with column blocks missing.
  The builds refuse to swap in a table with less than 50% of the rows or stores. Grants on DFS views can disappear after a DFS re-create.
- **sf_query MCP** runs on an X-Small COMPUTE_WH. Slow queries come back as **empty rows, not an error**, and DATEs come back as epoch-day integers.
- **"Report X not showing for user Y":** check permissions (Admin API `/api/v1/admin/users/{id}` → `effective`), then the access log
  (`/api/v1/admin/logs/access?actor=EMP`), then UI visibility. Fix the data last.
- `\\192.168.151.21\…` and `\\file\…` shares are not reachable from the DataCenter service account (dump schedules write under `\mis\01-MIS\SnowFlake\…`).
- Google Fonts are blocked on the network. Don't add external font or CDN links.

---

## 6. Open items (16-Nov-2026)

- Day Trend KPI (`DT_TREND_KPI`, "Space & STR · last 31 days") and the ST-ART "Day Trend (article)" side table: deployed 16-Nov. Check that the first scheduled builds stay green.
- 43 DFS presets in ST-ART: re-map them to exact attribute keys (VND, CLR_CODE, ART_DESC, M_*, ART_TYPE filter) now that the attribute columns are built.
- Mapping the 172 columns of the MR-ST-ART Excel template onto the ST-ARTICLE config: not done (many template columns are derived "DRAG" columns with no source).
- Variant Explorer (`mis_var_explorer.py`) still orders META by id (latent bug, fixed elsewhere). Hidden tab, not asked for.
- Resilience gap: one job's Snowflake connection error can crash the worker and cancel builds that are running.
- HTTPS: the IIS :443 binding works, but the cookie isn't set secure yet. The certificate on the server expired 4-Jun-2026.

See `knowledge/` for the full history of each item.
