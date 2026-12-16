"""Column families taken from the trend snapshots in V2RETAIL.REPORTING (16-Dec-2026, user: "in Add columns add one column family
DC_MJ_TR ... so that in presets we can add its columns in any report", then "add REPORTING.T_ST_MJ_TR also"):

  DC_MJ_TR   T_DC_MJ_TR   company (all stores) per maj-cat: TD / L7D / L30D / MTD totals, averages, PSF, STR + D0..D30
  ST_MJ_TR   T_ST_MJ_TR   store x maj-cat: TD / L7D / L30D / MTD averages + D0..D30

D0 = the newest day, D30 = 30 days before. A snapshot job empties and refills each table. To offer another table, add a
RefTable to TABLES at the bottom (its key columns and measures) and, for a new kind of key, a badge in pages/stmj-explorer.js.

The engine (Explorer._meta_ref / src_for) offers a family in EVERY explorer whose table has the family's key columns. Unlike the
linked columns (XLINK_* tables) nothing is built: the newest snapshot is joined live, only for queries that show its columns.

Rules:
  - every row of a key (maj-cat, or store x maj-cat) carries the key's figure; a group / subtotal / total counts each key ONCE,
    however many rows it has there: SUM(DISTINCT k * 10^15 + x) - SUM(DISTINCT k * 10^15), k = the key's number.
  - ratios are worked out again from their parts for a group: PSF weighted by area; STR = stock value / (sale - margin per day).
    As the views do: STR 0 without stock; blank without sale (the views write 'K' there). The day-wise STR_K uses TOTAL stock
    (its parts are D<n> TOTAL-STK-V), the window STR its own 0001-AVG-STK-V.
  - fixture, density and area per piece are settings: shown when the group has one value, else blank.
Needs SELECT on the REPORTING tables for DATA_PLATFORM_ADMIN. Without it a family is left out; the reports work as before."""
import re
import threading
import time
from datetime import timedelta

# the key columns of an explorer's table: the first of these present, else the level called so (allocation sheets: C04, C07 ...)
KEY_COLS = {"MJ": ("MAJ_CAT", "MAJCAT", "MJ", "MAJOR_CATEGORY"), "ST": ("ST_CD", "STORE_CODE", "STORE")}
KEY_LABELS = {"MJ": {"MAJCAT", "MJ", "MAJ", "MAJORCATEGORY"}, "ST": {"STCD", "STORE", "STORECODE"}}
_SRC_COL = {"MJ": "MAJ_CAT", "ST": "ST_CD"}            # the same keys in the snapshot tables
_BIG = "1000000000000000"                              # 10^15: above any value, so k * 10^15 + x never meets another key's
_TTL, _TTL_FAIL = 300, 60
WINDOWS = ("TD", "L7D", "L30D", "MTD")


def _q(c):
    return f'"{c}"'


def _cid(c):
    return re.sub(r"[^A-Z0-9]+", "_", c.upper())


def key_col(k, cat, levels=None):
    have = set((cat or {}).get("cols") or ())
    hit = next((c for c in KEY_COLS[k] if c in have), None)
    return hit or next((v[1] for v in (levels or {}).values()
                        if v[1] in have and re.sub(r"[^A-Z]", "", str(v[0]).upper()) in KEY_LABELS[k]), None)


class RefTable:
    """One snapshot table offered as a column family. keys: its canonical keys ("ST", "MJ"); level: the page's badge (LV_BADGE);
    settings / window / day: the measures it has, window and day ones without their "TD " / "D0 " prefix."""

    def __init__(self, key, name, table, level, keys, settings, window, day, more=()):
        self.key, self.name, self.table, self.level, self.keys = key, name, table, level, tuple(keys)
        self.id_prefix, self.px = f"K__{key.upper()}__", f"RF_{key.upper()}_"
        self.parts, self.groups = {}, []
        self._seen = {}
        self._lock = threading.Lock()
        self._st = {"at": 0.0, "ok": False, "val": None}
        self._dist = re.compile(r"\bSUM\(DISTINCT (" + self.px + r"\w+)\)")
        self._build(settings, window, day, more)
        self.by_id = {c["id"]: c for _g, cols in self.groups for c in cols}

    # ── catalogue ──
    def _part(self, sql, kind="SUM"):
        if (kind, sql) not in self._seen:
            self._seen[(kind, sql)] = f"P{len(self.parts)}"
            self.parts[self._seen[(kind, sql)]] = (kind, sql)
        return self._seen[(kind, sql)]

    def _total(self, sql):      # each key once
        p = self._part(sql)
        return f"(SUM(DISTINCT {self.px}{p}_K) - SUM(DISTINCT {self.px}{p}_0))::FLOAT", p

    def _col(self, c, fmt, sql, used):
        return {"id": self.id_prefix + _cid(c), "label": c, "fmt": fmt, "sql": sql, "ref": used}

    def _add(self, c, fmt):
        t, p = self._total(_q(c))
        return self._col(c, fmt, t, [p])

    def _psf(self, c, area):
        (n, pn), (d, pd) = self._total(f"{_q(c)} * {_q(area)}"), self._total(_q(area))
        return self._col(c, "x", f"{n} / NULLIF({d}, 0)", [pn, pd])

    def _str(self, c, stock, sale, cost):
        (k, pk), (s, ps), (g, pg) = self._total(stock), self._total(sale), self._total(cost)
        return self._col(c, "x", f"IFF({k} <= 0, 0, IFF({s} <= 0, NULL, {k} / NULLIF({g}, 0)))", [pk, ps, pg])

    def _same(self, c):         # a setting: the one value of the group's keys, else blank
        p = self._part(_q(c), "AVG")
        x = self.px + p
        return self._col(c, "x", f"IFF(MIN({x}) = MAX({x}), MAX({x}), NULL)::FLOAT", [p])

    def _build(self, settings, window, day, more):
        self.groups.append(("Fixture / density", [self._same(c) for c in settings] + [self._add(c, "x") for c in more]))
        for w in WINDOWS:
            cols = []
            for m in window:
                c = f"{w} {m}"
                if m.endswith("-PSF"):
                    cols.append(self._psf(c, f"{w} TTL-AREA"))
                elif m.endswith("-STR"):
                    sale, gm, per = _q(f"{w} TTL-SALES-V"), _q(f"{w} TTL-GM-V"), _q(f"{w} PER-AVG-SALE-V")
                    cols.append(self._str(c, _q(f"{w} 0001-AVG-STK-V"), sale, f"({sale} - {gm}) * DIV0({per}, {sale})"))
                else:
                    cols.append(self._add(c, "v" if m.endswith("-V") else "q"))
            self.groups.append((w, cols))
        for n in range(31):
            d, cols = f"D{n}", []
            for m in day:
                c = f"{d} {m}"
                if m.endswith("_PSF"):
                    cols.append(self._psf(c, f"{d} SALE_AREA"))
                elif m == "STR_K":
                    sale = _q(f"{d} SALE-V")
                    cols.append(self._str(c, _q(f"{d} TOTAL-STK-V"), sale, f"{sale} - {_q(f'{d} GM-V')}"))
                else:
                    cols.append(self._add(c, "v" if m.endswith("-V") else "q"))
            self.groups.append((d, cols))

    def families(self):
        return [{"group": f"⤓ {self.name} · {self.name} · {g}", "cols": cols,
                 "src": {"key": self.key, "name": self.name, "level": self.level}} for g, cols in self.groups]

    # ── the newest snapshot ──
    def state(self, read, refresh=False):
        """{"snap", "as_of", "sig"} of the newest snapshot, or None (no grant / empty / never read). Cached five minutes; a
        failed read keeps the last good answer and is tried again after a minute."""
        s = self._st
        if time.time() - s["at"] < (_TTL_FAIL if not s["ok"] else 5 if refresh else _TTL):
            return s["val"]
        with self._lock:
            if time.time() - s["at"] < 5:
                return s["val"]
            try:
                _n, rows = read(f"SELECT MAX(SNAPSHOT_DATE), TO_VARCHAR(MAX(LOAD_TS)) FROM {self.table}", [])
                snap, ts = rows[0] if rows else (None, None)
                # the snapshot is taken in the morning: its newest day (D0) is the day before
                val = {"snap": str(snap)[:10], "as_of": str(snap - timedelta(days=1))[:10], "sig": f"{snap}|{ts}"} if snap else None
                s.update(at=time.time(), ok=True, val=val)
            except Exception as e:  # noqa: BLE001 - the family is left out, the reports stay
                print(f"{self.name} columns not read ({str(e)[:200]})", flush=True)
                s.update(at=time.time(), ok=False)
            return s["val"]

    def match(self, cat, levels):
        """{canonical key: the explorer's column} or None when the explorer's table lacks one of the keys."""
        out = {k: key_col(k, cat, levels) for k in self.keys}
        return out if all(out.values()) else None

    # ── SQL ──
    def join(self, base, on, ids, st):
        """`base` LEFT JOINed on its key columns to the newest snapshot, carrying only the parts the columns `ids` use."""
        used = list(dict.fromkeys(p for i in ids if i in self.by_id for p in self.by_id[i]["ref"]))
        if not used:
            return base
        inner, outer = [], []
        for p in used:
            kind, sql = self.parts[p]
            if kind == "SUM":
                inner.append(f"SUM({sql})::NUMBER(38,8) AS {p}")
                outer += [f"r.K * {_BIG} + r.{p} AS {self.px}{p}_K", f"IFF(r.{p} IS NULL, NULL, r.K * {_BIG}) AS {self.px}{p}_0"]
            else:
                inner.append(f"{kind}({sql}) AS {p}")
                outer.append(f"r.{p} AS {self.px}{p}")
        kx = {k: f"UPPER(TRIM({_SRC_COL[k]}))" for k in self.keys}
        ref = (f"SELECT {', '.join(f'{x} AS KEY_{k}' for k, x in kx.items())}, ROW_NUMBER() OVER (ORDER BY {', '.join(kx.values())}) AS K,"
               f" {', '.join(inner)} FROM {self.table} WHERE SNAPSHOT_DATE = '{st['snap']}'::DATE"
               f" AND {' AND '.join(x + ' <> ' + chr(39) * 2 for x in kx.values())} GROUP BY {', '.join(kx.values())}")
        cond = " AND ".join(f"r.KEY_{k} = UPPER(TRIM(TO_VARCHAR(t.{on[k]})))" for k in self.keys)
        return f"(SELECT t.*, {', '.join(outer)} FROM {base} t LEFT JOIN ({ref}) r ON {cond})"

    def one_key(self, sel, on, by, shown):
        """SELECT terms for a query grouped by columns `by`: when they hold the family's keys, every row of a group carries the
        same figure, so the DISTINCT sums (slow on crores of rows) become a plain MAX - the same answer. The maj-cat may also be
        only `shown` (an article row shows its one maj-cat); a store must be in the grouping itself."""
        if not all(on[k] in by or (k == "MJ" and on[k] in shown) for k in self.keys):
            return sel
        return [self._dist.sub(r"MAX(\1)", t) for t in sel]


_DAY = ("SALE-Q", "SALE-V", "GM-V", "0001-STK-Q", "0001-STK-V", "0006-STK-Q", "0006-STK-V", "TOTAL-STK-Q", "TOTAL-STK-V", "SALE_AREA",
        "STR_K", "SALE_PSF", "GP_PSF")
DC_MJ_TR = RefTable(
    "dcmjtr", "DC_MJ_TR", "V2RETAIL.REPORTING.T_DC_MJ_TR", "mj", ["MJ"],
    settings=["AVG_FIXTURE", "AVG_DENSITY", "PER_PC_AREA"], more=["L30D AVG-FIX-PER-PC"],
    window=["TTL-SALES-Q", "TTL-SALES-V", "PER-AVG-SALE-Q", "PER-AVG-SALE-V", "TTL-GM-V", "0001-AVG-STK-Q", "0001-AVG-STK-V", "TTL-AREA",
            "AVG-GP-PSF", "AVG-SALE-PSF", "0001-AVG-STK-PSF", "0001-AVG-STR"],
    day=_DAY + ("TTL_STK_PSF",))
ST_MJ_TR = RefTable(
    "stmjtr", "ST_MJ_TR", "V2RETAIL.REPORTING.T_ST_MJ_TR", "stmj", ["ST", "MJ"],
    settings=["AVG_FIXTURE", "AVG_DENSITY"],
    window=["PER-AVG-SALE-V", "0001-AVG-STK-Q", "0001-AVG-STK-V"], day=_DAY)
TABLES = [DC_MJ_TR, ST_MJ_TR]


# ── what the engine calls ──
def attach(m, levels, read, refresh=False):
    """[(table, its key columns here, its snapshot)] this explorer's meta can show."""
    if not (m or {}).get("ready") or not m.get("cat"):
        return []
    out = []
    for t in TABLES:
        on = t.match(m["cat"], levels)
        st = t.state(read, refresh) if on else None
        if st:
            out.append((t, on, st))
    return out


def join(base, refs, ids):
    for t, on, st in refs or ():
        base = t.join(base, on, ids, st)
    return base


def one_key(sel, m, by, shown=()):
    for t, on, _st in m.get("_ref") or ():
        sel = t.one_key(sel, on, by, shown)
    return sel
