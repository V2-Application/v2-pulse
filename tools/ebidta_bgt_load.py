"""Load finance's budget for the EBIDTA report (Retail Operations > HO > EBIDTA) into V2RETAIL.PULSE.EBIDTA_BGT.

Source: the finance workbook GL-WISE-MRDC-MRST-<yyyy>-<mm>_UPDATED_P&L*.xlsb (\\\\File\\01-central- reports\\01-DAILY\\
28-FINANCE-REPORT\\09-TRAIL-BALANCE\\<FY>\\<MON-YYYY>\\). Read as data only (pyxlsb), never committed.

Rows written (Rs lakh, credits negative, as the workbook), one FY replaced at a time:
  "GROUP-GL-WISE    store x month x P&L head x group GL, BGT-MTH (01. SALE, 02.COGS, 04.OTR INCOME, 05.EXP ...)
  ST-MTH-WISE SHEET 07.HO-COST / 08.DC-COST / HUB-COST budget per store x month (BGT-MTH; GROUP_GL = the head)
                    00.AREA / AREA: the store's area that month in lakh sq ft (the "sale 26-27 AREA" column), the weight finance shares
                    HO / DC / HUB / finance cost out by. A store in the sheet with no area that month (not open yet) gets no share.

Usage (the app's Snowflake key, PULSE_SVC_ROLE, from the repo root):
  set PYTHONPATH=. && venv\\Scripts\\python.exe tools\\ebidta_bgt_load.py <workbook.xlsb> [--fy 2026-27] [--dry-run]
"""
import argparse
import os
import sys
from datetime import date, datetime, timedelta, timezone

from pyxlsb import open_workbook

MON = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
TABLE = "V2RETAIL.PULSE.EBIDTA_BGT"
ALLOC = ("07.HO-COST", "08.DC-COST", "HUB-COST")


def _mth(v):
    """'NOV-26' -> date(2026, 11, 1)."""
    try:
        m, y = str(v).strip().upper().split("-")
        return date(2000 + int(y), MON[m], 1)
    except (ValueError, KeyError):
        return None


def _num(v):
    return float(v) if isinstance(v, (int, float)) else None


def _rows(path):
    """{(month, loc, pnl, group): lakh} from the workbook."""
    out = {}

    def add(k, v):
        out[k] = out.get(k, 0.0) + v
    with open_workbook(path) as wb:
        with wb.get_sheet('"GROUP-GL-WISE') as sh:
            for i, row in enumerate(sh.rows()):
                v = [c.v for c in row] + [None] * 30
                if i < 6 or not v[0] or not _mth(v[7]):
                    continue
                b = _num(v[15])
                if b:
                    add((_mth(v[7]), str(v[0]).strip().upper(), str(v[9]).strip(), str(v[10]).strip()), b)
        with wb.get_sheet("ST-MTH-WISE SHEET") as sh:
            for i, row in enumerate(sh.rows()):
                v = [c.v for c in row] + [None] * 60
                if i < 12 or not v[0] or not _mth(v[15]):
                    continue
                m, loc, head = _mth(v[15]), str(v[0]).strip().upper(), str(v[17]).strip()
                if head in ALLOC and _num(v[35]):
                    add((m, loc, head, head), _num(v[35]))
                if head == "01. SALE" and _num(v[20]):
                    add((m, loc, "00.AREA", "AREA"), _num(v[20]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsb")
    ap.add_argument("--fy", default="2026-27")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    y0 = int(a.fy[:4])
    rows = {k: v for k, v in _rows(a.xlsb).items() if date(y0, 4, 1) <= k[0] <= date(y0 + 1, 3, 1)}
    tot = {}
    for (m, _l, p, _g), v in rows.items():
        tot[(m, p)] = tot.get((m, p), 0.0) + v
    for k in sorted(tot):
        print(k[0].strftime("%b-%y"), k[1], round(tot[k], 2))
    print("rows", len(rows))
    if a.dry_run:
        return
    from pulse.data import snowflake as sf
    now = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).replace(tzinfo=None, microsecond=0)
    src, who = os.path.basename(a.xlsb)[:300], (os.environ.get("USERNAME") or "tools")[:100]
    data = [(a.fy, m.isoformat(), loc, p, g, round(v, 6), src, now.isoformat(sep=" "), who) for (m, loc, p, g), v in sorted(rows.items())]
    conn = sf.connect()
    cur = conn.cursor()
    try:
        cur.execute("begin")
        cur.execute("delete from %s where FY = %%s" % TABLE, (a.fy,))
        for i in range(0, len(data), 5000):
            cur.executemany("insert into %s (FY, MTH, LOC_CD, PNL_GROUP, GROUP_GL, BGT_LAKH, SRC_FILE, LOADED_AT, LOADED_BY)"
                            " values (%%s, %%s, %%s, %%s, %%s, %%s, %%s, %%s, %%s)" % TABLE, data[i:i + 5000])
        cur.execute("commit")
    except Exception:
        cur.execute("rollback")
        raise
    cur.execute("select count(*), round(sum(iff(PNL_GROUP = '01. SALE', BGT_LAKH, 0)), 2) from %s where FY = %%s" % TABLE, (a.fy,))
    print("loaded", cur.fetchone())


if __name__ == "__main__":
    sys.exit(main())
