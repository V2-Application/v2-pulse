"""
routing_to_snowflake.py - load the routing portal + "Add Report / Master" uploads into
V2RETAIL.BRONZE.ROUTING_APP_RAW (same job as Pratham's local loader).

Source : Supabase project v2srm, edge function push-routing-to-snowflake, export mode
         (?export=1&part=main, ?export=1&part=uploads&page=N). Needs the loader token
         (header x-mm-table-token, hash kept in nsorouting.mm_ingest_key).
Target : V2RETAIL.BRONZE.ROUTING_APP_RAW (SRC, SUB_KEY, ROW_NO, ROW_DATA, LOADED_AT), current
         state only. Published with one INSERT OVERWRITE from a temporary table.

Safety:
  * Backup first: zero-copy clone BRONZE.ROUTING_APP_RAW_BAK_<YYYYMMDD> (kept, never dropped).
  * Rows per SRC in the temporary table must equal the rows fetched, else nothing is published.
  * A SRC that would drop below MIN_KEEP of its current row count stops the run
    (use --allow-drop only after checking why).
  * --dry-run does everything except the backup and the INSERT OVERWRITE.

Settings (environment variables; nothing secret is stored in this file):
  ROUTING_EXPORT_TOKEN   loader token (required)
  SUPABASE_ANON_KEY      v2srm anon key (the function has verify_jwt on) (required)
  SNOWFLAKE_CONNECTION_NAME  optional: named connection in ~/.snowflake/connections.toml
                         (e.g. v2, key-pair login); if set, the next three are not needed
  SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER (required without a connection name)
  SNOWFLAKE_AUTHENTICATOR  default externalbrowser (own login, SSO)
  SNOWFLAKE_ROLE         default DATA_PLATFORM_ADMIN
  SNOWFLAKE_WAREHOUSE    default COMPUTE_WH

Usage:
  pip install "snowflake-connector-python[pandas]"
  python routing_to_snowflake.py --dry-run
  python routing_to_snowflake.py
"""
import argparse
import datetime as dt
import json
import os
import sys
import urllib.request

import pandas as pd
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas

FN_URL = os.environ.get(
    "ROUTING_EXPORT_URL",
    "https://pymdqnnwwxrgeolvgvgv.supabase.co/functions/v1/push-routing-to-snowflake",
)
DB, SCHEMA = "V2RETAIL", "BRONZE"
LIVE = f"{DB}.{SCHEMA}.ROUTING_APP_RAW"
TMP = "TMP_ROUTING_APP_RAW"
MIN_KEEP = 0.5
TIMEOUT_S = 600


def need(name):
    v = os.environ.get(name, "").strip()
    if not v:
        sys.exit(f"missing environment variable {name}")
    return v


def export(query, token, anon):
    req = urllib.request.Request(
        f"{FN_URL}?export=1&{query}",
        headers={
            "x-mm-table-token": token,
            "Authorization": f"Bearer {anon}",
            "apikey": anon,
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
        body = json.load(r)
    if "rows" not in body:
        sys.exit(f"export {query} failed: {str(body)[:300]}")
    return body


def fetch(token, anon):
    rows, counts = [], {}

    def add(body):
        rows.extend(body["rows"])
        for k, v in body["counts"].items():
            counts[k] = counts.get(k, 0) + v

    b = export("part=main", token, anon)
    add(b)
    print(f"main: {b['total_rows']} rows")
    page = 0
    while True:
        b = export(f"part=uploads&page={page}", token, anon)
        add(b)
        print(f"uploads page {page}: {b['total_rows']} rows")
        if not b.get("more"):
            break
        page += 1
    return rows, counts


def connect_snowflake():
    """SNOWFLAKE_CONNECTION_NAME (a [name] in ~/.snowflake/connections.toml, e.g. key-pair login)
    wins; otherwise account/user/authenticator from the environment."""
    role = os.environ.get("SNOWFLAKE_ROLE", "DATA_PLATFORM_ADMIN")
    named = os.environ.get("SNOWFLAKE_CONNECTION_NAME", "").strip()
    if named:
        return snowflake.connector.connect(
            connection_name=named, role=role, database=DB, schema=SCHEMA
        )
    return snowflake.connector.connect(
        account=need("SNOWFLAKE_ACCOUNT"),
        user=need("SNOWFLAKE_USER"),
        authenticator=os.environ.get("SNOWFLAKE_AUTHENTICATOR", "externalbrowser"),
        role=role,
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
        database=DB,
        schema=SCHEMA,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--allow-drop", action="store_true")
    args = ap.parse_args()

    token, anon = need("ROUTING_EXPORT_TOKEN"), need("SUPABASE_ANON_KEY")
    rows, counts = fetch(token, anon)
    if not rows:
        sys.exit("fetched 0 rows; nothing published")

    df = pd.DataFrame(
        {
            "SRC": [r["src"] for r in rows],
            "SUB_KEY": [r.get("sub") for r in rows],
            "ROW_NO": [r["n"] for r in rows],
            "DATA": [json.dumps(r["data"], ensure_ascii=False) for r in rows],
        }
    )

    con = connect_snowflake()
    cur = con.cursor()
    try:
        cur.execute(f"select SRC, count(*) from {LIVE} group by SRC")
        live = {s: n for s, n in cur.fetchall()}

        cur.execute(
            f"create or replace temporary table {TMP} "
            "(SRC varchar, SUB_KEY varchar, ROW_NO number, DATA varchar)"
        )
        ok, _, n, _ = write_pandas(con, df, TMP, database=DB, schema=SCHEMA)
        if not ok or n != len(df):
            sys.exit(f"stage load failed: {n} of {len(df)} rows")

        cur.execute(f"select SRC, count(*) from {TMP} group by SRC")
        staged = {s: n for s, n in cur.fetchall()}

        bad, drops = [], []
        print(f"\n{'SRC':28}{'live':>10}{'fetched':>10}{'staged':>10}")
        for s in sorted(set(live) | set(counts)):
            l, f, t = live.get(s, 0), counts.get(s, 0), staged.get(s, 0)
            print(f"{s:28}{l:>10}{f:>10}{t:>10}")
            if f != t:
                bad.append(s)
            if l and t < l * MIN_KEEP:
                drops.append(s)
        if bad:
            sys.exit(f"REFUSED: staged rows differ from fetched for {bad}")
        if drops and not args.allow_drop:
            sys.exit(f"REFUSED: below {MIN_KEEP:.0%} of current rows for {drops} (check, then --allow-drop)")
        if args.dry_run:
            print("\ndry run: nothing published")
            return

        bak = f"{LIVE}_BAK_{dt.date.today():%Y%m%d}"
        cur.execute(f"create table if not exists {bak} clone {LIVE}")
        print(f"backup: {bak}")

        cur.execute(
            f"insert overwrite into {LIVE} (SRC, SUB_KEY, ROW_NO, ROW_DATA, LOADED_AT) "
            "select SRC, SUB_KEY, ROW_NO, parse_json(DATA), "
            "convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz "
            f"from {TMP}"
        )
        cur.execute(f"select count(*), max(LOADED_AT) from {LIVE}")
        total, loaded = cur.fetchone()
        print(f"published: {total} rows, LOADED_AT {loaded}")
    finally:
        cur.close()
        con.close()


if __name__ == "__main__":
    main()
