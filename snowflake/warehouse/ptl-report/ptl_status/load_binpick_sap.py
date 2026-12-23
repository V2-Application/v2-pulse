r"""Refresh recent SAP ZGRT_BINPICK lines into Snowflake for the PTL dashboard (user 30-11-2026: "ZGRT_BINPICK, get the
updated data and update the report").

BRONZE.ZGRT_BINPICK_OD is a nightly copy, so picks made today are not in it. This script reads SAP ZGRT_BINPICK (read-only)
for every picklist >= FROM_PICKLIST (default: 2,000 below the newest picklist in SAP; older picklists rarely change) and
replaces those rows in GOLD.ZGRT_BINPICK_SAP. setup_ptl_status.py prefers these rows over the nightly copy, key
LGNUM + PICKLIST + ITEM. It then rebuilds GOLD.PTL_WAVE_STATUS.
Usage: python load_binpick_sap.py [FROM_PICKLIST]"""
import datetime as dt
import os
import sys
import time

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_bulk_bin_report import sap_call  # noqa: E402
from build_bin_art_report import connect  # noqa: E402
import setup_ptl_status as S  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
T = "V2RETAIL.GOLD.ZGRT_BINPICK_SAP"
F = ["LGNUM", "PICKLIST", "ITEM", "SWERKS", "RWERKS", "LGTYP", "LGPLA", "VERME", "TANUM", "PICKED", "P_TANUM",
     "PICKED_BY", "PICKED_ON", "CREATED_ON", "CAL_TANUM", "CAN_BY", "PICKLIST_TYP", "CRATE"]  # CRATE added 01-12-2026
PAGE = 50000


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(os.path.join(HERE, "binpick_log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def newest():
    r = sap_call("sap_read_table", {"table": "ZGRT_BINPICK", "env": "prod", "fields": ["PICKLIST"],
                                    "where": "LGNUM = 'V2R' AND PICKLIST > '0000028000'", "limit": 1000000})["rows"]
    return max(int(x["PICKLIST"]) for x in r) if r else 28000


def pull_range(a, b):
    """Picklists a..b. RFC offset paging has no ORDER BY (pages overlap / skip rows), so split the range instead."""
    r = sap_call("sap_read_table", {"table": "ZGRT_BINPICK", "env": "prod", "fields": F,
                                    "where": f"LGNUM = 'V2R' AND PICKLIST >= '{a:010d}' AND PICKLIST <= '{b:010d}'",
                                    "limit": PAGE})["rows"]
    if len(r) >= PAGE and b > a:
        m = (a + b) // 2
        return pull_range(a, m) + pull_range(m + 1, b)
    if len(r) >= PAGE:
        raise RuntimeError(f"picklist {a} has >= {PAGE} lines")
    return r


def pull(frm, top):
    rows, step = [], 250
    for a in range(frm, top + 1, step):
        rows += pull_range(a, min(a + step - 1, top))
    seen, out = set(), []
    for x in rows:
        k = (x["PICKLIST"], x["ITEM"])
        if k not in seen:
            seen.add(k)
            out.append([(x.get(c) or "").strip() for c in F])
    log(f"  {len(rows)} rows read, {len(out)} unique lines")
    return out


def main():
    t0 = time.time()
    top = newest()
    frm = int(sys.argv[1]) if len(sys.argv) > 1 else max(top - 2000, 1)
    log(f"newest picklist in SAP {top}; pulling picklist >= {frm}")
    rows = pull(frm, top)
    log(f"SAP rows {len(rows)} in {time.time() - t0:.0f}s")
    con = connect()
    cur = con.cursor()
    cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    cur.execute("USE WAREHOUSE V2_WH")
    cur.execute(f"CREATE TABLE IF NOT EXISTS {T} ({', '.join(c + ' VARCHAR' for c in F)}, "
                "LOADED_AT TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()) "
                "COMMENT = 'Recent SAP ZGRT_BINPICK lines (read-only RFC pull, load_binpick_sap.py), overrides BRONZE.ZGRT_BINPICK_OD'")
    cur.execute(f"ALTER TABLE {T} ADD COLUMN IF NOT EXISTS CRATE VARCHAR")
    cur.execute("BEGIN")
    cur.execute(f"DELETE FROM {T} WHERE TRY_TO_NUMBER(PICKLIST) >= {frm}")
    for i in range(0, len(rows), 16000):
        cur.executemany(f"INSERT INTO {T} ({', '.join(F)}) VALUES ({', '.join(['%s'] * len(F))})", rows[i:i + 16000])
    cur.execute("COMMIT")
    cur.execute(f"INSERT OVERWRITE INTO {S.T} {S.SELECT}")
    log(f"rebuilt {S.T}: {cur.rowcount} rows")
    cur.execute(f"""SELECT DC, SUM(QTY_BGT), SUM(QTY_DONE), SUM(QTY_PENDING), MAX(WAVE_DT) FROM {S.T}
                    WHERE PTL_TYPE = 'PTL-BIN TO BIN' GROUP BY 1 ORDER BY 1""")
    for r in cur.fetchall():
        log(f"  {r}")
    log(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
