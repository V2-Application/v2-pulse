"""DC_MJ_TR column family (16-Dec-2026, user: "under MIS workspace in Add columns add one column family DC_MJ_TR, source table
REPORTING.T_DC_MJ_TR, so that in presets we can add its columns in any report").

T_DC_MJ_TR is a company (all stores) figure per maj-cat: TD / L7D / L30D / MTD sale, stock, area, margin, PSF, STR and the
same measures day by day (D0 = the newest day, D30 = 30 days before). A snapshot job empties and refills it; it holds one
row per SEG x DIV x SUB_DIV x MAJ_CAT (a maj-cat under several divisions has several rows - added up here).

The engine (Explorer._meta_ref / src_for) offers the family in EVERY explorer whose table has a maj-cat column. Unlike the
linked columns (XLINK_* tables) nothing is built: the newest snapshot (~1,500 rows) is joined live, only for queries that
show one of its columns.

Rules:
  - every row of a maj-cat carries the maj-cat's company figure; a group / subtotal / total counts each maj-cat ONCE, however
    many stores, articles or days it has there: SUM(DISTINCT k * 10^15 + x) - SUM(DISTINCT k * 10^15), k = the maj-cat's number.
  - ratios are worked out again from their parts for a group (checked against the table, 16-Dec-2026: equal on every row):
      GP-PSF, SALE-PSF, STK-PSF = weighted by area;  STR = 0001 stock value / (sale - margin per day).
  - fixture, density and area per piece are per-maj-cat settings: shown when the group has one value, else blank.
Needs (once, ACCOUNTADMIN): USAGE on V2RETAIL.REPORTING + SELECT on the table for DATA_PLATFORM_ADMIN. Without it the family is
left out and the reports work as before."""
import re
import threading
import time
from datetime import timedelta

TABLE = "V2RETAIL.REPORTING.T_DC_MJ_TR"
KEY, NAME, LEVEL = "dcmjtr", "DC_MJ_TR", "mj"
ID_PREFIX = f"K__{KEY.upper()}__"
MJ_COLS = ("MAJ_CAT", "MAJCAT", "MJ", "MAJOR_CATEGORY")   # the maj-cat column of an explorer's table, first one present
MJ_LABELS = {"MAJCAT", "MJ", "MAJ", "MAJORCATEGORY"}       # else the level called so (allocation sheets: columns C04, C07 ...)
_PX = "RF_DCMJTR_"
_BIG = "1000000000000000"                              # 10^15: above any value, so k * 10^15 + x never meets another maj-cat's
_TTL, _TTL_FAIL = 300, 60
_lock = threading.Lock()
_STATE = {"at": 0.0, "ok": False, "val": None}


def _num(c):
    return f'"{c}"'


def _build():
    """(groups, parts): the family's catalogue and {part: (aggregate, row SQL over the table)} for the join."""
    parts, groups = {}, []

    def part(sql, kind="SUM"):
        for p, v in parts.items():
            if v == (kind, sql):
                return p
        p = f"P{len(parts)}"
        parts[p] = (kind, sql)
        return p

    def total(sql):      # each maj-cat once
        p = part(sql)
        return f"(SUM(DISTINCT {_PX}{p}_K) - SUM(DISTINCT {_PX}{p}_0))", p

    def col(cid, label, fmt, sql, used):
        return {"id": ID_PREFIX + cid, "label": label, "fmt": fmt, "sql": sql, "ref": used}

    def add(c, fmt):
        t, p = total(_num(c))
        return col(_cid(c), c, fmt, f"{t}::FLOAT", [p])

    def ratio(c, num, den, fmt="x"):
        (n, pn), (d, pd) = total(num), total(den)
        return col(_cid(c), c, fmt, f"{n}::FLOAT / NULLIF({d}::FLOAT, 0)", [pn, pd])

    def same(c, fmt):    # a setting: the one value of the group's maj-cats, else blank
        p = part(_num(c), "AVG")
        x = f"{_PX}{p}"
        return col(_cid(c), c, fmt, f"IFF(MIN({x}) = MAX({x}), MAX({x}), NULL)::FLOAT", [p])

    groups.append(("Fixture / density", [same("AVG_FIXTURE", "x"), same("AVG_DENSITY", "x"), same("PER_PC_AREA", "x"),
                                         add("L30D AVG-FIX-PER-PC", "x")]))
    for w in ("TD", "L7D", "L30D", "MTD"):
        area = _num(f"{w} TTL-AREA")
        psf = lambda c, a=area: ratio(c, f"{_num(c)} * {a}", a)   # noqa: E731
        sale, gm, pd_ = (_num(f"{w} {m}") for m in ("TTL-SALES-V", "TTL-GM-V", "PER-AVG-SALE-V"))
        groups.append((w, [
            add(f"{w} TTL-SALES-Q", "q"), add(f"{w} TTL-SALES-V", "v"), add(f"{w} PER-AVG-SALE-Q", "q"), add(f"{w} PER-AVG-SALE-V", "v"),
            add(f"{w} TTL-GM-V", "v"), add(f"{w} 0001-AVG-STK-Q", "q"), add(f"{w} 0001-AVG-STK-V", "v"), add(f"{w} TTL-AREA", "q"),
            psf(f"{w} AVG-GP-PSF"), psf(f"{w} AVG-SALE-PSF"), psf(f"{w} 0001-AVG-STK-PSF"),
            ratio(f"{w} 0001-AVG-STR", _num(f"{w} 0001-AVG-STK-V"), f"({sale} - {gm}) * DIV0({pd_}, {sale})")]))
    for n in range(31):
        d = f"D{n}"
        a, sv, gm = _num(f"{d} SALE_AREA"), _num(f"{d} SALE-V"), _num(f"{d} GM-V")
        groups.append((d, [
            add(f"{d} SALE-Q", "q"), add(f"{d} SALE-V", "v"), add(f"{d} GM-V", "v"),
            add(f"{d} 0001-STK-Q", "q"), add(f"{d} 0001-STK-V", "v"), add(f"{d} 0006-STK-Q", "q"), add(f"{d} 0006-STK-V", "v"),
            add(f"{d} TOTAL-STK-Q", "q"), add(f"{d} TOTAL-STK-V", "v"), add(f"{d} SALE_AREA", "q"),
            ratio(f"{d} STR_K", _num(f"{d} 0001-STK-V"), f"{sv} - {gm}"), ratio(f"{d} SALE_PSF", sv, a), ratio(f"{d} GP_PSF", gm, a),
            ratio(f"{d} TTL_STK_PSF", _num(f"{d} TOTAL-STK-V"), a)]))
    return groups, parts


def _cid(c):
    return re.sub(r"[^A-Z0-9]+", "_", c.upper())


GROUPS, PARTS = _build()
BY_ID = {c["id"]: c for _g, cols in GROUPS for c in cols}


def state(read, refresh=False):
    """{"snap", "as_of", "sig"} of the newest snapshot, or None (no grant / empty / never read). Cached five minutes; a
    failed read keeps the last good answer and is tried again after a minute."""
    s = _STATE
    if time.time() - s["at"] < (_TTL if s["ok"] and not refresh else _TTL_FAIL if not s["ok"] else 5):
        return s["val"]
    with _lock:
        if time.time() - s["at"] < 5:
            return s["val"]
        try:
            _n, rows = read(f"SELECT MAX(SNAPSHOT_DATE), TO_VARCHAR(MAX(LOAD_TS)) FROM {TABLE}", [])
            snap, ts = rows[0] if rows else (None, None)
            # the snapshot is taken in the morning: its newest day (D0) is the day before
            val = {"snap": str(snap)[:10], "as_of": str(snap - timedelta(days=1))[:10], "sig": f"{snap}|{ts}"} if snap else None
            s.update(at=time.time(), ok=True, val=val)
        except Exception as e:  # noqa: BLE001 - the family is left out, the reports stay
            print(f"DC_MJ_TR columns not read ({str(e)[:200]})", flush=True)
            s.update(at=time.time(), ok=False)
        return s["val"]


def maj_col(cat, levels=None):
    have = set((cat or {}).get("cols") or ())
    hit = next((c for c in MJ_COLS if c in have), None)
    return hit or next((v[1] for v in (levels or {}).values()
                        if v[1] in have and re.sub(r"[^A-Z]", "", str(v[0]).upper()) in MJ_LABELS), None)


def one_key(sel, m, by):
    """SELECT terms for a query grouped by columns `by`: when the maj-cat column is one of them, every row of a group carries the
    same figure, so the DISTINCT sums (slow on crores of rows) become a plain MAX - the same answer."""
    if not (m.get("_ref") and m["_ref"]["mj"] in by):
        return sel
    return [re.sub(r"\bSUM\(DISTINCT (" + _PX + r"\w+)\)", r"MAX(\1)", t) for t in sel]


def groups():
    return [{"group": f"⤓ {NAME} · {NAME} · {g}", "cols": cols, "src": {"key": KEY, "name": NAME, "level": LEVEL}} for g, cols in GROUPS]


def join(base, mj, ids, st):
    """`base` LEFT JOINed on its maj-cat column to the newest snapshot, carrying only the parts the columns `ids` use."""
    used = list(dict.fromkeys(p for i in ids if i in BY_ID for p in BY_ID[i]["ref"]))
    if not used:
        return base
    inner, outer = [], []
    for p in used:
        kind, sql = PARTS[p]
        if kind == "SUM":
            inner.append(f"SUM({sql})::NUMBER(38,4) AS {p}")
            outer += [f"r.K * {_BIG} + r.{p} AS {_PX}{p}_K", f"IFF(r.{p} IS NULL, NULL, r.K * {_BIG}) AS {_PX}{p}_0"]
        else:
            inner.append(f"{kind}({sql}) AS {p}")
            outer.append(f"r.{p} AS {_PX}{p}")
    ref = (f"SELECT UPPER(TRIM(MAJ_CAT)) AS MJ, ROW_NUMBER() OVER (ORDER BY UPPER(TRIM(MAJ_CAT))) AS K, {', '.join(inner)}"
           f" FROM {TABLE} WHERE SNAPSHOT_DATE = '{st['snap']}'::DATE AND NULLIF(TRIM(MAJ_CAT), '') IS NOT NULL GROUP BY 1")
    return f"(SELECT t.*, {', '.join(outer)} FROM {base} t LEFT JOIN ({ref}) r ON r.MJ = UPPER(TRIM(TO_VARCHAR(t.{mj}))))"
