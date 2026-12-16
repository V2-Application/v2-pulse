"""Load finance's DIV, SUB-DIV and Nature labels from their daily creditors file ("09-CREDITORS-REPORT-WISE-YYYY-MM-DD.xlsb")
into V2RETAIL.GOLD.CREDITORS_FIN_MAP, which PULSE.V_FIN_CREDITORS uses for DIVISION, SUB_DIVISION and NATURE (2026-12-15).
Replaces load_creditors_div_map.py (DIV only, same day).

Why: SAP's creditors report fills these from its own logic and finance relabels them in their file. On 14-Dec the file
and SAP differed on DIV for 5,295 of 16,721 lines (BILL DISCOUNTING = recon 1320000013, CHITTA, NONTRADING ...), on
SUB-DIV for 4,487 and on Nature for 7,623.

How the map is built (file lines matched to our GOLD.CREDITORS_OPEN_ITEM snapshot of the same date on
vendor + document + posting date, because the file carries no SAP value of its own), per attribute:
  - a vendor with ONE value on all its lines in the file -> row (ATTR, VENDOR, '*', value)
  - a vendor with several values                         -> row per (ATTR, VENDOR, SAP value, file's most common value)
  - a document whose file value differs from the pick above -> row (ATTR, VENDOR, SAP value, value, DOC_NO, POSTING_DATE)
  - DUE: a document whose file DUE DATE differs from SAP -> row ('DUE', VENDOR, SAP due, file due or DRS/HOLD/SOR/TBC, doc, date)
  - EXCLUDE: a document open in GOLD on the file date but not in the file -> row ('EXCLUDE', ..., doc, date); the view drops it
The view takes the document row, else the vendor row, else the vendor + SAP value row, else SAP's value (vendors new since the file).
14-Dec check before document rows: DIV 16,594 / 16,731 lines right (APPS vs NON-APPS is chosen per document),
SUB-DIV 16,728 / 16,731, Nature 16,731 / 16,731. Document rows (2026-12-15) close those gaps.

Usage: python -I load_creditors_fin_map.py <file.xlsb> <snapshot date YYYY-MM-DD> [--dry]
Delete + insert in one transaction, so a re-run with finance's next file replaces the whole map."""
import collections
import datetime as dt
import os
import sys

from pyxlsb import open_workbook

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sf_admin  # noqa: E402

HEADER_ROW = 6   # CR_REPORT_O row 6: S.No, B Area, B DESC, Nature, DIV, SUB-DIV, VEND_CD, ... Document Number (col 30)
C_NATURE, C_DIV, C_SUBDIV, C_VENDOR, C_POSTING, C_DUE, C_DOC = 3, 4, 5, 6, 11, 15, 30
# attribute -> (file column, GOLD.CREDITORS_OPEN_ITEM column holding SAP's value)
ATTRS = {"DIV": (C_DIV, "DIVISION"), "SUB_DIV": (C_SUBDIV, "SUB_DIVISION"), "NATURE": (C_NATURE, "NATURE")}


def s(x):
    if x is None:
        return ""
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return str(x).strip()


def posting(x):
    if isinstance(x, (int, float)):
        return (dt.date(1899, 12, 30) + dt.timedelta(days=int(x))).isoformat()
    return s(x)


def read_file(path):
    out = []
    with open_workbook(path) as wb:
        with wb.get_sheet("CR_REPORT_O") as sh:
            for i, row in enumerate(sh.rows()):
                v = [c.v for c in row] + [None] * 40
                if i == HEADER_ROW:
                    got = [s(v[C_NATURE]), s(v[C_DIV]), s(v[C_SUBDIV]), s(v[C_VENDOR]), s(v[C_DOC])]
                    if got != ["Nature", "DIV", "SUB-DIV", "VEND_CD", "Document Number"]:
                        raise SystemExit("unexpected header in CR_REPORT_O row %d: %s" % (i, got))
                if i <= HEADER_ROW + 2 or s(v[C_VENDOR]) == "":
                    continue
                vals = {a: s(v[c]).upper() for a, (c, _) in ATTRS.items()}
                vals["_DUE"] = posting(v[C_DUE]).upper()   # a date (YYYY-MM-DD) or DRS / HOLD / SOR / TBC
                out.append((s(v[C_VENDOR]).lstrip("0"), s(v[C_DOC]).lstrip("0"), posting(v[C_POSTING]), vals))
    return out


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    dry = "--dry" in sys.argv
    if len(a) != 2:
        raise SystemExit(__doc__)
    path, snap = a[0], dt.date.fromisoformat(a[1]).isoformat()
    lines = read_file(path)
    print("file lines", len(lines), "vendors", len({x[0] for x in lines}))
    if not lines:
        raise SystemExit("refused: no lines read from the file")

    conn = sf_admin.connect("DHYANU_SVC", "PROGRAMMER_DEV_ROLE")
    cur = conn.cursor()
    cur.execute("select ltrim(VENDOR,'0'), ltrim(DOC_NO,'0'), POSTING_DATE::varchar, "
                + ", ".join("coalesce(upper(trim(%s)),'')" % col for _, col in ATTRS.values())
                + ", coalesce(DUE_DATE::varchar, '')"
                + " from V2RETAIL.GOLD.CREDITORS_OPEN_ITEM where SNAP_DATE = %(d)s", {"d": snap})
    sap = {}
    for r in cur.fetchall():
        sap.setdefault((r[0], r[1], r[2]), dict(zip(list(ATTRS) + ["_DUE"], r[3:])))
    if not sap:
        raise SystemExit("refused: GOLD.CREDITORS_OPEN_ITEM has no snapshot for %s" % snap)
    matched = sum(1 for x in lines if (x[0], x[1], x[2]) in sap)
    print("matched to GOLD %s: %d of %d lines" % (snap, matched, len(lines)))
    if matched < len(lines) * 0.95:
        raise SystemExit("refused: under 95%% of the file's lines match GOLD %s - wrong date?" % snap)

    rows = []
    for attr in ATTRS:
        by_vendor = collections.defaultdict(set)
        by_pair = collections.defaultdict(collections.Counter)
        for vend, doc, pdate, vals in lines:
            by_vendor[vend].add(vals[attr])
            k = (vend, doc, pdate)
            if k in sap:
                by_pair[(vend, sap[k][attr])][vals[attr]] += 1
        single = {v for v, vals in by_vendor.items() if len(vals) == 1}
        rows += [(attr, v, "*", next(iter(by_vendor[v])), None, None) for v in single]
        pairs = [(attr, v, sv, cnt.most_common(1)[0][0], None, None) for (v, sv), cnt in by_pair.items() if v not in single]
        rows += pairs
        # 2026-12-15 (4): document rows where the file differs from the vendor / vendor + SAP value pick
        # (finance splits APPS vs NON-APPS per document; e.g. BRITE 202491 doc 1200306870 = APPS, other bills NON-APPS).
        pick = {(r[1], r[2]): r[3] for r in rows if r[0] == attr}
        by_doc = collections.defaultdict(collections.Counter)
        for vend, doc, pdate, vals in lines:
            if (vend, doc, pdate) in sap:
                by_doc[(vend, doc, pdate)][vals[attr]] += 1
        docs = []
        for (vend, doc, pdate), cnt in by_doc.items():
            want, sv = cnt.most_common(1)[0][0], sap[(vend, doc, pdate)][attr]
            got = pick.get((vend, "*"), pick.get((vend, sv), sv))
            if want != got:
                docs.append((attr, vend, sv, want, doc, pdate))
        rows += docs
        print("%-8s vendor-level %d, vendor + SAP value %d, document %d" % (attr, len(single), len(pairs), len(docs)))

    # 2026-12-15 (5) user: "use DUE DATE ... match the overdue, advance and other amounts to the excel".
    # DUE: the file DUE DATE per document where it differs from SAP (finance NEW CR TERM, or text DRS / HOLD / SOR / TBC).
    # EXCLUDE: documents open in GOLD on this date that finance left out of the file (e.g. financier KA/SA offset pairs).
    by_due = collections.defaultdict(collections.Counter)
    for vend, doc, pdate, vals in lines:
        by_due[(vend, doc, pdate)][vals["_DUE"]] += 1
    dues = [("DUE", k[0], sap[k]["_DUE"], cnt.most_common(1)[0][0], k[1], k[2])
            for k, cnt in by_due.items() if k in sap and cnt.most_common(1)[0][0] != sap[k]["_DUE"]]
    excl = [("EXCLUDE", k[0], "", "NOT IN FINANCE FILE", k[1], k[2]) for k in sap if k not in by_due]
    if len(excl) > len(sap) * 0.02:
        raise SystemExit("refused: %d of %d GOLD documents are not in the file - wrong file or date?" % (len(excl), len(sap)))
    rows += dues + excl
    print("DUE      document %d (text %d), EXCLUDE document %d"
          % (len(dues), sum(1 for r in dues if not r[3][:1].isdigit()), len(excl)))
    if dry:
        return

    src = os.path.basename(path).replace("'", "")
    now = (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d %H:%M:%S")
    cur.execute("begin")
    cur.execute("delete from V2RETAIL.GOLD.CREDITORS_FIN_MAP where true")
    cur.executemany("insert into V2RETAIL.GOLD.CREDITORS_FIN_MAP (ATTR, VENDOR, SAP_VALUE, FIN_VALUE, DOC_NO, POSTING_DATE, "
                    "SRC_FILE, SRC_DATE, LOADED_AT) "
                    "values (%s, %s, %s, %s, %s, %s, '" + src + "', '" + snap + "', '" + now + "')", rows)
    cur.execute("commit")
    cur.execute("select ATTR, count(*), count_if(SAP_VALUE = '*' and DOC_NO is null), count_if(DOC_NO is not null) "
                "from V2RETAIL.GOLD.CREDITORS_FIN_MAP group by 1 order by 1")
    print("loaded", cur.fetchall())


if __name__ == "__main__":
    main()
