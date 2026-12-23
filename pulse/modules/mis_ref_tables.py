"""Column families taken from the trend snapshots in V2RETAIL.REPORTING (16-Dec-2026, user: "in Add columns add one column family
DC_MJ_TR ... so that in presets we can add its columns in any report", then "add REPORTING.T_ST_MJ_TR also"):

  DC_MJ_TR   T_DC_MJ_TR   company (all stores) per maj-cat: TD / L7D / L30D / MTD totals, averages, PSF, STR + D0..D30
  ST_MJ_TR   T_ST_MJ_TR   store x maj-cat: TD / L7D / L30D / MTD averages + D0..D30
  ST_MJ_GEN_CLR_TR / DC_MJ_GEN_CLR_TR   per generic article x new colour: of each store / of the company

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
import zlib
from datetime import timedelta

# the key columns of an explorer's table: the first of these present, else the level called so (allocation sheets: C04, C07 ...)
KEY_COLS = {"MJ": ("MAJ_CAT", "MAJCAT", "MJ", "MAJOR_CATEGORY"), "ST": ("ST_CD", "STORE_CODE", "STORE"),
            # 18-Dec-2026: ST_MJ_GEN_CLR_TR's generic article x new colour (ST-ARTICLE / the ST-MJ-GEN-CLR tables have them)
            "GEN": ("GEN_ART_NUMBER", "GEN_ART"), "CLR": ("NEW_COLOR_CODE",)}
KEY_LABELS = {"MJ": {"MAJCAT", "MJ", "MAJ", "MAJORCATEGORY"}, "ST": {"STCD", "STORE", "STORECODE"}, "GEN": set(), "CLR": set()}
_SRC_COL = {"MJ": "MAJ_CAT", "ST": "ST_CD", "GEN": "GEN_ART_NUMBER", "CLR": "NEW_COLOR_CODE"}   # the same keys in the snapshots
_BIG = "1000000000000000"                              # 10^15: above any value, so k * 10^15 + x never meets another key's
_TTL, _TTL_FAIL = 300, 60
WINDOWS = ("TD", "L7D", "L30D", "MTD")
_NUM_T = {"NUMBER", "DECIMAL", "NUMERIC", "INT", "INTEGER", "BIGINT", "SMALLINT", "FLOAT", "DOUBLE", "REAL"}
# label / key columns of the snapshots - never offered as values
_NOT_MEASURE = {"ST_CD", "MAJ_CAT", "GEN_ART_NUMBER", "NEW_COLOR_CODE", "SEG", "DIV", "SUB_DIV", "REG", "ST_NM", "SNAPSHOT_DATE", "LOAD_TS"}
# the order window measures are listed in (DC_MJ_TR's); one a snapshot adds later goes after them
_WIN_ORDER = ["TTL-SALES-Q", "TTL-SALES-V", "PER-AVG-SALE-Q", "PER-AVG-SALE-V", "TTL-GM-V", "0001-AVG-STK-Q", "0001-AVG-STK-V", "TTL-AREA",
              "AVG-GP-PSF", "AVG-SALE-PSF", "0001-AVG-STK-PSF", "0001-AVG-STR", "AVG-FIX-PER-PC"]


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

    def __init__(self, key, name, table, level, keys, settings, window, day, more=(), of=None):
        self.key, self.name, self.table, self.level, self.keys = key, name, table, level, tuple(keys)
        self.of = of   # the maj-cat table its PSF is shown as a % of (see pct)
        self.id_prefix, self.px = f"K__{key.upper()}__", f"RF_{key.upper()}_"
        self.spec = (list(settings), list(window), list(day), list(more))
        self._cat = ({}, [], {})   # (parts, groups, by_id) - swapped in one step when the table's columns change
        self.parts, self.groups = {}, []
        self._seen = {}
        self._types, self._colsig = None, None
        self._lock = threading.Lock()
        self._st = {"at": 0.0, "ok": False, "val": None}
        self._dist = re.compile(r"\bSUM\(DISTINCT (" + self.px + r"\w+)\)")
        self._build(*self.spec)   # the catalogue as specified, until the table's own columns are read (see state)
        self._cat = (self.parts, self.groups, {c["id"]: c for _g, cols in self.groups for c in cols})

    @property
    def by_id(self):
        return self._cat[2]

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
        t = (self._types or {}).get(c)
        # a text column (DFS writes the views' STR as text, 'K' without sale): its number, else blank
        p = self._part(_q(c) if t is None or t in _NUM_T else f"TRY_TO_DOUBLE(TO_VARCHAR({_q(c)}))", "AVG")
        x = self.px + p
        return self._col(c, "x", f"IFF(MIN({x}) = MAX({x}), MAX({x}), NULL)::FLOAT", [p])

    def _has(self, *cols):
        return self._types is None or all(c in self._types for c in cols)

    def _build(self, settings, window, day, more):
        """The families. Until the table's columns are known (_types None): exactly as specified. Once known (18-Dec-2026,
        Nikhil: "ST_MJ_TR table is also updated"): only the columns the table has, every ratio worked out from its parts when
        the table has them (else the key's own figure, one key = its value, more = blank), and every other number column the
        snapshot job adds later in a family of its own - no code change for a new column. Column ids never change."""
        have = self._types
        num = (lambda c: c in have and have[c] in _NUM_T) if have is not None else (lambda c: True)
        done = set()

        def pick(c, fn):
            done.add(c)
            return [fn()] if self._has(c) else []
        if have is not None:   # numbers in the table this spec does not name: windows / days pick them up by their prefix
            ws = {m for w in WINDOWS for m in [c[len(w) + 1:] for c in have if c.startswith(w + " ")]}
            window = list(window) + sorted(ws - set(window), key=lambda m: (_WIN_ORDER.index(m) if m in _WIN_ORDER else 99, m))
            ds = {c.split(" ", 1)[1] for c in have if re.match(r"^D\d+ ", c)}
            day = list(day) + sorted(ds - set(day))
            settings = list(settings) + [c for c in ("AVG_FIXTURE", "AVG_DENSITY", "PER_PC_AREA") if c in have and c not in settings and c not in more]
        fix = []
        for c in settings:
            fix += pick(c, lambda c=c: self._same(c))
        for c in more:
            fix += pick(c, lambda c=c: self._add(c, "x") if num(c) else self._same(c))
        self.groups.append(("Fixture / density", fix))
        for w in WINDOWS:
            cols = []
            for m in window:
                c = f"{w} {m}"
                if c in done:   # already under Fixture / density (L30D AVG-FIX-PER-PC)
                    continue
                done.add(c)
                if not self._has(c):
                    continue
                area = f"{w} TTL-AREA"
                sale, gm, per, stk = f"{w} TTL-SALES-V", f"{w} TTL-GM-V", f"{w} PER-AVG-SALE-V", f"{w} 0001-AVG-STK-V"
                if m.endswith("-PSF"):
                    cols.append(self._psf(c, area) if self._has(area) and num(c) else self._same(c))
                elif m.endswith("-STR"):
                    if self._has(sale, gm, per, stk):
                        qs, qg, qp = _q(sale), _q(gm), _q(per)
                        cols.append(self._str(c, _q(stk), qs, f"({qs} - {qg}) * DIV0({qp}, {qs})"))
                    else:
                        cols.append(self._same(c))
                elif num(c):
                    cols.append(self._add(c, "v" if m.endswith("-V") else "q"))
                else:
                    cols.append(self._same(c))
            if cols:
                self.groups.append((w, cols))
        for n in range(31):
            d, cols = f"D{n}", []
            for m in day:
                c = f"{d} {m}"
                done.add(c)
                if not self._has(c):
                    continue
                if m.endswith("_PSF"):
                    cols.append(self._psf(c, f"{d} SALE_AREA") if self._has(f"{d} SALE_AREA") and num(c) else self._same(c))
                elif m == "STR_K":
                    if self._has(f"{d} TOTAL-STK-V", f"{d} SALE-V", f"{d} GM-V"):
                        sale = _q(f"{d} SALE-V")
                        cols.append(self._str(c, _q(f"{d} TOTAL-STK-V"), sale, f"{sale} - {_q(f'{d} GM-V')}"))
                    else:
                        cols.append(self._same(c))
                elif num(c):
                    cols.append(self._add(c, "v" if m.endswith("-V") else "q"))
                else:
                    cols.append(self._same(c))
            if cols:
                self.groups.append((d, cols))
        if have is not None:   # any other number column (not a key, not a window / day one): summed, each key once
            skip = {v for k in self.keys for v in (_SRC_COL[k],)} | _NOT_MEASURE
            other = [self._add(c, "x") for c in have if num(c) and c not in done and c not in skip]
            if other:
                self.groups.append(("Other", other))

    def _refresh_cols(self, read):
        """Read the table's columns; when they changed, build the families again on them (ids stay as they were)."""
        sch, tbl = self.table.split(".")[1:]
        _n, rows = read("SELECT COLUMN_NAME, DATA_TYPE FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = %s"
                        " AND TABLE_NAME = %s ORDER BY ORDINAL_POSITION", [sch, tbl])
        types = {str(r[0]): str(r[1] or "").upper() for r in rows}
        sig = "%x" % zlib.crc32(repr(sorted(types.items())).encode())
        if not types or sig == self._colsig:
            return
        self._types, self.parts, self._seen, self.groups = types, {}, {}, []
        self._build(*self.spec)
        self._cat = (self.parts, self.groups, {c["id"]: c for _g, cols in self.groups for c in cols})
        self._colsig = sig

    def pct(self, on=None):
        """{id: column} of the PSF as a % of the maj-cat's (22-Dec-2026, Nikhil: DFS added TR_<w>__AVG_SALE_PSF_PCT / _GP_PSF_PCT to
        VW_MIS_ST_MJ_GEN_CLR / VW_MIS_DC_MJ_GEN_CLR): 100 x this table's PSF / the PSF of `of`, both as the group's own. `on`: the
        keys of the tables attached - none without `of`. "needs" = the two columns it is worked out from (see join)."""
        if not self.of or (on is not None and self.of.key not in on):
            return {}
        out, mine, base = {}, self.by_id, self.of.by_id
        for w in WINDOWS:
            for m in ("AVG-SALE-PSF", "AVG-GP-PSF"):
                a, b = self.id_prefix + _cid(f"{w} {m}"), self.of.id_prefix + _cid(f"{w} {m}")
                if a in mine and b in base:
                    out[a + "_PCT"] = {"id": a + "_PCT", "label": f"{w} {m}-PCT", "fmt": "p", "needs": [a, b],
                                       "sql": f"100 * ({mine[a]['sql']}) / NULLIF({base[b]['sql']}, 0)"}
        return out

    def families(self, on=None):
        pct = list(self.pct(on).values())
        return [{"group": f"⤓ {self.name} · {self.name} · {g}", "cols": cols,
                 "src": {"key": self.key, "name": self.name, "level": self.level}}
                for g, cols in self._cat[1] + ([("PSF % of maj-cat", pct)] if pct else [])]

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
                self._refresh_cols(read)   # 18-Dec-2026: the families follow the table's columns
                # the snapshot is taken in the morning: its newest day (D0) is the day before
                val = ({"snap": str(snap)[:10], "as_of": str(snap - timedelta(days=1))[:10], "sig": f"{snap}|{ts}|{self._colsig}"}
                       if snap else None)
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
        parts, _groups, by_id = self._cat
        used = list(dict.fromkeys(p for i in ids if i in by_id for p in by_id[i]["ref"]))
        if not used:
            return base
        inner, outer = [], []
        for p in used:
            kind, sql = parts[p]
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
# 18-Dec-2026 (Nikhil: "st-mj-gen-clr-tr columns not showing"): DFS's ST-MJ-GEN-CLR day trend (SILVER.VW_DT_ST_MJ_GEN_CLR_TR,
# snapshot REPORTING.T_ST_MJ_GEN_CLR_TR) per store x maj-cat x generic article x new colour - the window averages, area, PSF and
# STR of each pair. Its columns come from the table (see _build): the lists below only fix their order.
ST_MJ_GEN_CLR_TR = RefTable(
    "stgctr", "ST_MJ_GEN_CLR_TR", "V2RETAIL.REPORTING.T_ST_MJ_GEN_CLR_TR", "stgc", ["ST", "MJ", "GEN", "CLR"],
    settings=["AVG_FIXTURE", "AVG_DENSITY", "PER_PC_AREA"], more=["L30D AVG-FIX-PER-PC"],
    window=["PER-AVG-SALE-Q", "PER-AVG-SALE-V", "0001-AVG-STK-Q", "0001-AVG-STK-V", "TTL-AREA", "AVG-GP-PSF", "AVG-SALE-PSF",
            "0001-AVG-STK-PSF", "0001-AVG-STR"],
    day=(), of=ST_MJ_TR)
# 22-Dec-2026 (Nikhil: "add this family also REPORTING.T_DC_MJ_GEN_CLR_TR"): the same measures for the company (all stores)
DC_MJ_GEN_CLR_TR = RefTable(
    "dcgctr", "DC_MJ_GEN_CLR_TR", "V2RETAIL.REPORTING.T_DC_MJ_GEN_CLR_TR", "gc", ["MJ", "GEN", "CLR"],
    settings=["AVG_FIXTURE", "AVG_DENSITY", "PER_PC_AREA"], more=["L30D AVG-FIX-PER-PC"],
    window=["PER-AVG-SALE-Q", "PER-AVG-SALE-V", "0001-AVG-STK-Q", "0001-AVG-STK-V", "TTL-AREA", "AVG-GP-PSF", "AVG-SALE-PSF",
            "0001-AVG-STK-PSF", "0001-AVG-STR"],
    day=(), of=DC_MJ_TR)
TABLES = [DC_MJ_TR, ST_MJ_TR, ST_MJ_GEN_CLR_TR, DC_MJ_GEN_CLR_TR]


# ══ H/V STATUS (TR) (22-Dec-2026, Nikhil: "H/V status column is there" in both views): TR_NOW__HV_STATUS of DFS's
# VW_MIS_ST_MJ_GEN_CLR / VW_MIS_DC_MJ_GEN_CLR, the same rule and joins - the generic x colour's GP-PSF as % of its maj-cat's; a band
# only when TD, L7D and L30D are all in it, else NA.
HV_COL = "HV_STATUS_TR"
_HV_WINS = ("TD", "L7D", "L30D")


HV_ID = "HV_TR__STATUS"


def add_hv_column(cat, gc):
    """22-Dec-2026 (Nikhil: "H/V status column is not there" - looked for it in the Columns dialog): the status as a column of
    the generic x colour family too, not only a row level. A row's own band; a group of rows with one band shows it, mixed
    bands blank. fmt "f" = a value column holding a word."""
    col = {"id": HV_ID, "label": "TR H/V-STATUS", "fmt": "f", "sql": f"IFF(MIN({HV_COL}) = MAX({HV_COL}), MAX({HV_COL}), NULL)"}
    g = {"group": f"\u2913 {gc.name} \u00b7 {gc.name} \u00b7 H/V status", "cols": [col],
         "src": {"key": gc.key, "name": gc.name, "level": gc.level}}
    cat["groups"] = list(cat["groups"]) + [g]
    cat["byId"] = dict(cat["byId"], **{HV_ID: col})
    if HV_COL not in cat["cols"]:
        cat["cols"] = list(cat["cols"]) + [HV_COL]


def _band(p):
    """The band of a GP-PSF % of the maj-cat's (DFS's TR_NOW__HV_STATUS): D <= 25, VV <= 50, V <= 90, N <= 125, H <= 170, HH <= 200, G above."""
    return ("CASE " + " ".join(f"WHEN {p} <= {n} THEN '{b}'" for n, b in
                               ((25, "D"), (50, "VV"), (90, "V"), (125, "N"), (170, "H"), (200, "HH"))) + f" WHEN {p} > 200 THEN 'G' END")


def _agree(band):
    """A band only when TD, L7D and L30D are all in it, else NA."""
    return f"IFF({band['TD']} = {band['L7D']} AND {band['TD']} = {band['L30D']}, {band['TD']}, 'NA')"


def hv_ok(gc, read):
    return bool(gc.state(read) and gc.of.state(read) and all(t._has(f"{w} AVG-GP-PSF") for t in (gc, gc.of) for w in _HV_WINS))


def hv_status(gc, read, a, names, mj_keys):
    """(select term, joins) adding HV_COL to rows aliased `a`; the term NULL and no join while a snapshot cannot be read. gc: the
    generic x colour table; names: {snapshot key: the rows' column} where they differ; mj_keys: the maj-cat table's row key."""
    if not hv_ok(gc, read):
        return f"NULL::VARCHAR AS {HV_COL}", ""

    def snap(t, keys):
        cols = ", ".join([f"NVL(TRIM({k}), '') AS X_{k}" for k in keys] + [f'"{w} AVG-GP-PSF" AS {w}' for w in _HV_WINS])
        return (f"(SELECT {cols} FROM {t.table} QUALIFY ROW_NUMBER() OVER (PARTITION BY {', '.join(keys)}"
                " ORDER BY SNAPSHOT_DATE DESC, LOAD_TS DESC) = 1)")

    def on(h, keys):   # a name with a "." is already qualified (another table of the query: ST-ARTICLE's pm.NEW_COLOR_CODE)
        ref = {k: names.get(k, k) if "." in names.get(k, k) else f"{a}.{names.get(k, k)}" for k in keys}
        return " AND ".join(f"{h}.X_{k} = NVL(TRIM({ref[k]}), '')" for k in keys)
    k1 = [_SRC_COL[k] for k in gc.keys] + ["SEG"]
    band = {w: _band(f"ROUND(100 * h1.{w} / NULLIF(h2.{w}, 0), 2)") for w in _HV_WINS}
    return (f"{_agree(band)} AS {HV_COL}",
            f" LEFT JOIN {snap(gc, k1)} h1 ON {on('h1', k1)} LEFT JOIN {snap(gc.of, mj_keys)} h2 ON {on('h2', mj_keys)}")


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
    pct = {i: c for t, _on, _st in refs or () for i, c in t.pct().items()}
    ids = [x for i in ids for x in (pct[i]["needs"] if i in pct else [i])]   # a % needs both tables' columns
    for t, on, st in refs or ():
        base = t.join(base, on, ids, st)
    return base


def one_key(sel, m, by, shown=()):
    for t, on, _st in m.get("_ref") or ():
        sel = t.one_key(sel, on, by, shown)
    return sel
