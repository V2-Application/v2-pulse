-- =============================================================================================
-- 01_sp_routing_pull.sql  (15-Dec-2026)
--
-- Why: the app's own push (Supabase edge function push-routing-to-snowflake, triggered by
-- SRM_OPS.T_ROUTING_PUSH) has not landed data since 10-Nov. The function loads all ~270k rows
-- (mm_register_item 71k + ur_upload_row 147k + routing) into memory in one go and is killed with
-- "Memory limit exceeded" / "CPU Time exceeded" on every run, so it never logs an error.
-- Manual loads (routing_to_snowflake.py on a PC) were the stop-gap; this replaces them.
--
-- What: Snowflake pulls the same data itself from the function's export mode
-- (?export=1&part=main, ?export=1&part=uploads&page=N), which sends it in parts and works.
-- Same checks as routing_to_snowflake.py:
--   * every part is staged as it arrives (never all rows in memory at once)
--   * staged rows per SRC must equal fetched rows, else nothing is published
--   * a SRC that would drop below 50% of its current rows stops the run (ALLOW_DROP => true to override)
--   * one backup clone per day, BRONZE.ROUTING_APP_RAW_BAK_<YYYYMMDD>, kept (never dropped)
--   * publish is one INSERT OVERWRITE (readers never see a half-loaded table)
-- Nothing is changed in the app. The old push task stays as it is.
--
-- Uses: integration SRM_SUPABASE_ACCESS (already scoped to the v2srm host),
--       secret SRM_OPS.SUPABASE_ANON_KEY (existing), secret SRM_OPS.ROUTING_EXPORT_TOKEN (new; created
--       separately from the loader env file, value not in git).
-- Run as ACCOUNTADMIN, like the other SRM_OPS pull procedures.
-- =============================================================================================

use role accountadmin;
use secondary roles none;

-- create secret V2RETAIL.SRM_OPS.ROUTING_EXPORT_TOKEN type = generic_string secret_string = '<loader token>';

-- The integration only accepts listed secrets: add the new one, keeping the two already there.
alter external access integration SRM_SUPABASE_ACCESS set allowed_authentication_secrets =
  (V2RETAIL.SRM_OPS.SUPABASE_ANON_KEY, V2RETAIL.SRM_OPS.PD_PO_EXPORT_TOKEN, V2RETAIL.SRM_OPS.ROUTING_EXPORT_TOKEN);

create or replace procedure V2RETAIL.SRM_OPS.SP_ROUTING_PULL(DRY boolean default false, ALLOW_DROP boolean default false)
returns varchar
language python
runtime_version = '3.11'
packages = ('snowflake-snowpark-python', 'requests', 'pandas')
handler = 'run'
external_access_integrations = (SRM_SUPABASE_ACCESS)
secrets = ('tok' = V2RETAIL.SRM_OPS.ROUTING_EXPORT_TOKEN, 'key' = V2RETAIL.SRM_OPS.SUPABASE_ANON_KEY)
comment = 'Pulls the routing portal + Add Report/Master uploads (push-routing-to-snowflake export mode) into BRONZE.ROUTING_APP_RAW. Stage per part, count gate, 50% drop gate, daily backup clone, one INSERT OVERWRITE. Replaces the broken in-app push and manual PC loads (15-Dec-2026).'
execute as owner
as
$$
import json
import time
from datetime import datetime, timedelta, timezone

import _snowflake
import pandas as pd
import requests

URL = "https://pymdqnnwwxrgeolvgvgv.supabase.co/functions/v1/push-routing-to-snowflake"
LIVE = "V2RETAIL.BRONZE.ROUTING_APP_RAW"
STG_NAME = "ROUTING_APP_RAW__LOAD"
STG = "V2RETAIL.SRM_OPS." + STG_NAME
IST = timezone(timedelta(hours=5, minutes=30))
MIN_KEEP = 0.5
TIMEOUT_S = 600
MAX_PAGES = 200


def export(query, tok, key):
    headers = {"x-mm-table-token": tok, "Authorization": "Bearer " + key, "apikey": key}
    err = ""
    for attempt in range(3):
        try:
            r = requests.get(URL + "?export=1&" + query, headers=headers, timeout=TIMEOUT_S)
            if r.status_code < 500:
                break
            err = "HTTP %d %s" % (r.status_code, r.text[:300])
        except requests.RequestException as e:
            err = str(e)[:300]
        time.sleep(10 * (attempt + 1))
    else:
        raise RuntimeError("export %s failed after 3 tries: %s" % (query, err))
    if r.status_code >= 400:
        raise RuntimeError("export %s: HTTP %d %s" % (query, r.status_code, r.text[:300]))
    body = r.json()
    if "rows" not in body or "counts" not in body:
        raise RuntimeError("export %s: unexpected body %s" % (query, str(body)[:300]))
    return body


def stage(session, body, fetched):
    rows = body["rows"]
    got = {}
    for r in rows:
        got[r["src"]] = got.get(r["src"], 0) + 1
    for src, n in body["counts"].items():
        if got.get(src, 0) != n:
            raise RuntimeError("export says %s has %d rows but sent %d" % (src, n, got.get(src, 0)))
        fetched[src] = fetched.get(src, 0) + n
    if not rows:
        return 0
    df = pd.DataFrame({
        "SRC": [r["src"] for r in rows],
        "SUB_KEY": [r.get("sub") for r in rows],
        "ROW_NO": [r["n"] for r in rows],
        "DATA": [json.dumps(r["data"], ensure_ascii=False) for r in rows],
    })
    session.write_pandas(df, STG_NAME, database="V2RETAIL", schema="SRM_OPS",
                         auto_create_table=False, overwrite=False)
    return len(rows)


def run(session, dry, allow_drop):
    t0 = time.time()
    tok = _snowflake.get_generic_secret_string("tok")
    key = _snowflake.get_generic_secret_string("key")
    session.sql("create or replace transient table " + STG +
                " (SRC varchar, SUB_KEY varchar, ROW_NO number, DATA varchar)").collect()

    fetched = {}
    stage(session, export("part=main", tok, key), fetched)
    page = 0
    while True:
        body = export("part=uploads&page=%d" % page, tok, key)
        stage(session, body, fetched)
        if not body.get("more"):
            break
        page += 1
        if page >= MAX_PAGES:
            raise RuntimeError("uploads paging runaway at page %d" % page)
    if not fetched or sum(fetched.values()) == 0:
        raise RuntimeError("fetched 0 rows; nothing published")

    live = {r[0]: r[1] for r in session.sql("select SRC, count(*) from " + LIVE + " group by SRC").collect()}
    staged = {r[0]: r[1] for r in session.sql("select SRC, count(*) from " + STG + " group by SRC").collect()}
    table, bad, drops = [], [], []
    for s in sorted(set(live) | set(fetched) | set(staged)):
        l, f, t = live.get(s, 0), fetched.get(s, 0), staged.get(s, 0)
        table.append([s, l, f, t])
        if f != t:
            bad.append(s)
        if l and t < l * MIN_KEEP:
            drops.append(s)
    out = {"dry": dry, "upload_pages": page + 1, "rows": sum(staged.values()),
           "by_src": table}
    if bad:
        raise RuntimeError("REFUSED: staged rows differ from fetched for %s | %s" % (bad, json.dumps(out)))
    if drops and not allow_drop:
        raise RuntimeError("REFUSED: below %d%% of current rows for %s (check, then ALLOW_DROP => true) | %s"
                           % (MIN_KEEP * 100, drops, json.dumps(out)))
    if dry:
        session.sql("drop table if exists " + STG).collect()
        out["published"] = False
        out["seconds"] = round(time.time() - t0, 1)
        return json.dumps(out)

    bak = "%s_BAK_%s" % (LIVE, datetime.now(IST).strftime("%Y%m%d"))
    session.sql("create table if not exists %s clone %s" % (bak, LIVE)).collect()
    session.sql("grant select on table %s to role DATA_PLATFORM_ADMIN" % bak).collect()
    session.sql(
        "insert overwrite into " + LIVE + " (SRC, SUB_KEY, ROW_NO, ROW_DATA, LOADED_AT) "
        "select SRC, SUB_KEY, ROW_NO, parse_json(DATA), "
        "convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz from " + STG).collect()
    total, loaded = session.sql("select count(*), max(LOADED_AT) from " + LIVE).collect()[0]
    session.sql("drop table if exists " + STG).collect()
    out.update({"published": True, "backup": bak, "live_rows": total, "loaded_at": str(loaded),
                "seconds": round(time.time() - t0, 1)})
    return json.dumps(out)
$$;

-- Dry run first (fetch + stage + checks, no backup, no publish):
--   call V2RETAIL.SRM_OPS.SP_ROUTING_PULL(true);
-- Real run:
--   call V2RETAIL.SRM_OPS.SP_ROUTING_PULL();

-- Schedule: 10 minutes after the old push task (09/13/17/20 IST), so the two never overlap.
create task if not exists V2RETAIL.SRM_OPS.T_ROUTING_PULL
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 10 9,13,17,20 * * * Asia/Kolkata'
  user_task_timeout_ms = 3600000
  comment = 'Pulls app routing + upload data into BRONZE.ROUTING_APP_RAW via SP_ROUTING_PULL (15-Dec-2026). Replaces the broken in-app push.'
as
  call V2RETAIL.SRM_OPS.SP_ROUTING_PULL();

alter task V2RETAIL.SRM_OPS.T_ROUTING_PULL resume;
