"""Retail Support reports in the Retail Operations report design, built from their MIS explorers (15-Dec-2026, user: "check end to
end UI change for retail support reports as a Retail Operations department reports UI").

Every Retail Support report that still opened a MIS explorer grid (/mis/<page>) or a master with a MIS grid inside gets the page
of HR Dashboard One Liner / HIERARCHY TRACKER - MANPOWER PLAN (sopchk.Pack + /sop-checklist/app.js: Dashboard / Table views, a
tab per sheet, Excel-coloured grouped headers, Excel-style column filters, TOTAL / SUB TOTAL, export) at /rs/<slug>, with the data
API /api/v1/rs/<slug>. The sheets are read LIVE through the explorer's own reader and source (nothing new in Snowflake):

    TERRITORY WISE / ZONE WISE / CLUSTER WISE   the explorer's store levels, in the Retail Ops order, a TOTAL row first
    STORE WISE (DETAIL for an employee grain)   one row per the explorer's grain with its leading columns - the Excel itself

Columns = the explorer's measures under their heading bands and in their order. Counts add up in SUB TOTAL; a % is worked out
again from the summed counts ("calc", the explorer's own formula), a share of a parent row (PSUM) or an average is left blank.
The old /mis pages stay as they are; the library entries are switched to the new pages by seed() at start-up (reports) and by
the redirect map in theme/overrides.js (masters).
"""
import hashlib
import re
import time

from fastapi import Depends

from . import rs_hier
from .mis_explorer_engine import psum_sql
from .rs_live import SUMMARY, LivePack, summary_sheet, summary_sql
from .sopchk import Pack

TREE = "custom:retailsupport"
NOT_IN = rs_hier.NOT_IN if hasattr(rs_hier, "NOT_IN") else "NOT IN HIERARCHY"

_DIM_BG = "#FFF2CC"
_BAND_BG = ("#DDEBF7", "#E2EFDA", "#FCE4D6", "#EDEDED", "#D9E1F2", "#FFF2CC")
_RED = [["lt", 0, "bad"]]
_NEG = re.compile(r"SH/EX|SHORT|EXCESS|GAP|DIFF", re.I)
_SKIP_DIMS = {"LAST_REFRESHED", "LAST_CLOSING", "TD_DATE"}
# the Retail Ops hierarchy levels, in its order: (level key of the explorer, sheet key, tab)
_LEVELS = [("TERRITORY", "TERRITORY", "TERRITORY WISE"), ("ZONE", "ZONE", "ZONE WISE"), ("CLUSTER", "CLUSTER", "CLUSTER WISE")]


# ---- SQL -> a Python formula over the summed columns (SUB TOTAL of a %) ----
def _args(s, i):
    """s[i] is just after "(": (list of top-level arguments, index after the closing ")")."""
    depth, out, cur = 1, [], i
    k = i
    while k < len(s):
        ch = s[k]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if not depth:
                out.append(s[cur:k])
                return out, k + 1
        elif ch == "," and depth == 1:
            out.append(s[cur:k])
            cur = k + 1
        k += 1
    raise ValueError("unbalanced")


def _formula(sql, atoms):
    """The explorer's column SQL as a Python expression; every SUM(x) / COUNT(x) becomes a hidden summed column (atoms:
    {SQL of the aggregate: column id}). None when the value cannot be rebuilt from sums (AVG, DISTINCT, PSUM, CASE ...)."""
    up = sql.upper()
    if re.search(r"\b(AVG|MEDIAN|PSUM|DISTINCT|CASE|IFF|MAX|MIN|OVER)\b", up):
        return None
    out, i = [], 0
    while i < len(sql):
        m = re.match(r"(SUM|COUNT|NULLIF|COALESCE|GREATEST|LEAST|ROUND)\s*\(", sql[i:], re.I)
        if m and (i == 0 or not (sql[i - 1].isalnum() or sql[i - 1] == "_")):
            fn = m.group(1).upper()
            args, j = _args(sql, i + m.end())
            if fn in ("SUM", "COUNT"):
                key = " ".join(sql[i:j].split()).upper()
                atoms.setdefault(key, "H_" + hashlib.sha1(key.encode()).hexdigest()[:8].upper())
                out.append(atoms[key])
            else:
                parts = [_formula(a, atoms) for a in args]
                if any(p is None for p in parts):
                    return None
                if fn in ("NULLIF", "COALESCE"):
                    out.append("(%s)" % parts[0])
                else:
                    out.append("%s(%s)" % ({"GREATEST": "max", "LEAST": "min", "ROUND": "round"}[fn], ", ".join(parts)))
            i = j
            continue
        ch = sql[i]
        if ch.isalpha() or ch == "_":   # a bare column name outside an aggregate: not rebuildable
            return None
        out.append(ch)
        i += 1
    return "".join(out)


def _plain_sum(sql):
    """True when the column is one SUM / COUNT (optionally inside NULLIF(..., 0) / COALESCE(..., 0)): it adds up."""
    s = " ".join(sql.split()).upper()
    s = re.sub(r"^(NULLIF|COALESCE)\((.*),\s*0\)$", r"\2", s)
    return bool(re.fullmatch(r"(SUM|COUNT)\((?:[^()]|\([^()]*\))*\)", s))


class XPack(LivePack):
    """A LivePack whose sheets come from an MIS explorer (ex): its reader, source, meta, levels, grain and leading columns."""

    def __init__(self, slug, title, ex, measures, dims=None, hier=None, sheets=None, source_note="", tiles=None, detail_cols=None,
                 num_dims=(), summary_by=None):
        self.ex, self.hier, self.measures, self.tile_ids = ex, hier, measures, tiles
        # 18-Dec-2026 (V64150: "exact excel columns only nothing else"): detail_cols = the DETAIL / STORE WISE tab shows only these
        # columns, in this order, with no TOTAL / SUB TOTAL row; every other column (hierarchy, the counts) stays in the data, hidden
        # ("omit": not shown or exported), so the one liner's Territory / Zone filters still apply. num_dims: of those, numbers.
        self.detail_cols, self.num_dims = list(detail_cols or []), set(num_dims or ())
        self.dims = [(c, l) for c, l in (dims if dims is not None else ex.first_dims) if c not in _SKIP_DIMS]
        self.slug, self.tag = slug, title
        self.mcols, self.atoms = self._measure_cols()
        self.sheet_defs = sheets or self._default_sheets()
        spec = {"source": source_note or getattr(ex, "source_label", "") or title, "loaded_at": "", "xlsx": True,
                "sheets": [self._sheet_spec(d) for d in self.sheet_defs]}
        sqls = {d["key"]: (lambda d=d: self._build_sql(d)) for d in self.sheet_defs}
        # 16-Dec-2026: the SUMMARY tab first (KPI tiles + Territory > Zone), where the explorer has both levels (rs_live.summary_sql)
        lv = ex.levels
        self.sum_tz = (lv["TERRITORY"][1], lv["ZONE"][1]) if "TERRITORY" in lv and "ZONE" in lv else None
        if self.sum_tz:
            spec["sheets"].insert(0, summary_sheet("%s - Summary (territory and zone)" % title, self._tiles(self.mcols, self.tile_ids)))
            sqls[SUMMARY] = self._summary_sql
        # 18-Dec-2026 (V64150: "one liner of these two reports", DIV / SSN WISE SPACE VS SALE CONTRIBUTION - no territory / zone in
        # their data): summary_by = (column, heading) - the SUMMARY tab is ALL STORES: TOTAL + one row per DIV (or SSN), CONT% the
        # share of all stores, as the Excel's ALL STORES rows. ol_detail: the tab the one liner shows under it (the first tab).
        self.sum_by, self.ol_detail = (summary_by if not self.sum_tz else None), None
        if self.sum_by:
            spec["sheets"].insert(0, self._by_sheet(title))
            sqls[SUMMARY] = self._by_sql
            self.ol_detail = self.sheet_defs[0]["key"]
        code = "rsx" + re.sub(r"[^a-z0-9]", "", slug)[:12]
        super().__init__(code, "/api/v1/rs/" + slug, "/rs/" + slug, spec, title,
                         lambda sql, p=None: ex.read(sql, p), sqls, "", tree=TREE)

    # ---- SUMMARY tab ----
    @staticmethod
    def _tiles(mcols, ids=None):
        """The measure columns, the headline ones marked "tile": the measure ids given (ids), else a column with no band or in
        a TOTAL / GRAND TOTAL band, else the first 6; at most 8. A PSUM share (of a parent row) has no meaning here: left out."""
        cols = [dict(c) for c in mcols if "PSUM(" not in c["_sql"].upper()]
        shown = [c for c in cols if not c.get("omit") and not re.search(r"AGEING|\bAGE\b|AVG|AVERAGE|RANK", c["name"], re.I)]   # a sum of ages means nothing
        head = [c for c in shown if not c.get("groups") or re.search(r"TOTAL|GRAND|OVERALL|SUMMARY", " ".join(c["groups"]), re.I)]
        if ids:
            want = ["M_" + re.sub(r"[^A-Z0-9]+", "_", i.upper()) for i in ids]
            head = sorted([c for c in shown if c["col"] in want], key=lambda c: want.index(c["col"]))
        picked = (head or shown[:6])[:8]
        one = len({tuple(c.get("groups") or []) for c in picked}) == 1   # one band for all: the tiles need only the column names
        for c in picked:
            c["tile"] = " · ".join(([] if one else [g for g in c.get("groups") or [] if g and not re.search(r"GRAND|TOTAL", g, re.I)]) + [c["name"]])
        return cols

    def _summary_sql(self):
        t, z = self.sum_tz
        sel = ["%s AS %s" % (c["_sql"], c["col"]) for c in self.mcols if "PSUM(" not in c["_sql"].upper()]
        return summary_sql("(SELECT * FROM %s) rsx_s" % self._src(), t, z, sel, terr_rows=False)

    _BY_TILES = ("SPACE", "MTD SALE", "TD SALE", "SPACE CONT%", "MTD SALE CONT%", "DIFF (MTD SALE% - SPACE%)")

    def _by_sheet(self, title):
        col, lab = self.sum_by
        cols = [{"col": "S_DIM", "groups": [], "name": lab, "fmt": "text", "bg": _DIM_BG},
                {"col": "S_STORES", "groups": [], "name": "STORES", "fmt": "num", "dp": 0, "bg": _DIM_BG, "tile": "STORES"}]
        for c in self.mcols:
            if c.get("omit"):
                continue
            c2 = {k: v for k, v in c.items() if k not in ("sum", "calc", "nosum", "ratio") and not k.startswith("_")}
            if c["name"] in self._BY_TILES:
                c2["tile"] = c["name"]
            cols.append(c2)
        return {"key": SUMMARY, "sheet": SUMMARY, "kind": "one", "title": "%s - Summary (all stores, %s wise)" % (title, lab),
                "depth": 2, "store_col": None, "rows": 1000, "export": True, "nosub": True, "columns": cols}

    def _by_sql(self):
        col = self.sum_by[0]
        g = "GROUPING(%s)" % col
        sel = ["%s AS %s" % (psum_sql(c["_sql"], g), c["col"]) for c in self.mcols if not c.get("omit")]
        return ("SELECT * FROM (SELECT IFF({g} = 1, 'TOTAL', TO_VARCHAR({c})) AS S_DIM, {g} AS S_G, COUNT(DISTINCT ST_CD) AS S_STORES, "
                "{sel} FROM (SELECT * FROM {src}) rsx_s GROUP BY GROUPING SETS ((), ({c}))) ORDER BY S_G DESC, S_DIM"
                ).format(g=g, c=col, sel=", ".join(sel), src=self._src())

    # ---- columns ----
    def _measure_cols(self):
        cols, atoms, last, n = [], {}, None, -1
        for m in self.measures:
            band = m.get("band") or ""
            if band != last:
                n, last = n + 1, band
            bg = _BAND_BG[n % len(_BAND_BG)]
            cid = "M_" + re.sub(r"[^A-Z0-9]+", "_", m["id"].upper())
            sql = " ".join(str(m["sql"]).split())
            fmt = m.get("fmt") or "q"
            c = {"col": cid, "groups": [band] if band else [], "name": m["label"], "fmt": "num", "bg": bg, "gbg": [bg] if band else [],
                 "_sql": sql}
            if not band:
                c["sum"] = True
            if fmt == "p":   # the explorer's % are x 100; the page shows a fraction as %
                c.update(fmt="pct", _sql="(%s) / 100" % sql)
            elif fmt in ("x", "d"):
                c["dp"] = 2 if fmt == "x" else 1
            else:
                c["dp"] = 0
            if "PSUM(" in sql.upper():
                c["nosum"] = True
            elif not _plain_sum(sql):
                f = _formula(sql, atoms)
                if f is None:
                    c["nosum"] = True
                else:
                    c["calc"] = "(%s) / 100" % f if fmt == "p" else f
            if _NEG.search(m["label"]) or _NEG.search(band):
                c["rules"] = _RED
            cols.append(c)
        for key, hid in atoms.items():
            cols.append({"col": hid, "groups": [], "name": hid, "fmt": "num", "sum": True, "omit": True, "_sql": key})
        return cols, atoms

    def _default_sheets(self):
        lv = self.ex.levels
        out, path = [], []
        for k, key, tab in _LEVELS:
            if k not in lv:
                continue
            _lab, val, name = lv[k]
            path.append((val, name))
            out.append({"key": key, "tab": tab, "grp": [p[0] for p in path],
                        "flat": [(p[0], p[0]) for p in path[:-1]] + [(val, val)] + ([(name, name)] if name else [])})
        grain = list(self.ex.grain)
        emp = any(g in ("E_CODE", "EMP_CODE", "EMP_ID") for g in grain)
        out.append({"key": "DETAIL" if emp else "STORE", "tab": "DETAIL" if emp else "STORE WISE", "grp": grain, "flat": None,
                    "store": "ST_CD" if "ST_CD" in grain or any(c == "ST_CD" for c, _l in self.dims) else None})
        return out

    def _labels(self):
        return dict(self.dims)

    def _excel(self, d):
        """The row-level tab (DETAIL / STORE WISE) of a pack with the Excel's own column list."""
        return bool(self.detail_cols) and d.get("flat") is None

    def _flat(self, d):
        """[(SQL, alias, heading)] of a sheet's leading columns."""
        labels = self._labels()
        if d.get("flat") is not None:
            return [("TO_VARCHAR(%s)" % c if c in d["grp"] else "TO_VARCHAR(MAX(%s))" % c, c, labels.get(c, c.replace("_", " ")))
                    for c, _a in d["flat"]]
        out, seen = [], set()
        for c in self.detail_cols + list(d["grp"]) + [c for c, _l in self.dims]:
            if c in seen:
                continue
            seen.add(c)
            v = c if c in d["grp"] else "MAX(%s)" % c
            out.append((v if c in self.num_dims else "TO_VARCHAR(%s)" % v, c, labels.get(c, c.replace("_", " "))))
        if not self.detail_cols and out and out[0][1] != "S_N" and "S_N" in seen:   # the Excel's S.N. first
            out.sort(key=lambda x: x[1] != "S_N")
        return out

    def _sheet_spec(self, d):
        cols = [{"col": a, "groups": [], "name": h, "fmt": "num" if a in self.num_dims else "text", "bg": _DIM_BG}
                for _s, a, h in self._flat(d)]
        for c in cols:
            if c["fmt"] == "num":
                c["dp"] = 0
        mc = [{k: v for k, v in c.items() if not k.startswith("_")} for c in self.mcols]
        excel = self._excel(d)
        if excel:   # only the Excel's columns are shown
            for c in cols:
                if c["col"] not in self.detail_cols:
                    c["omit"] = True
            mc = [dict(c, omit=True) for c in mc]
        out = {"key": d["key"], "sheet": d["tab"], "kind": "one", "title": "%s - %s" % (self.tag, d["tab"].title()),
               "depth": 2, "store_col": d.get("store") if d.get("flat") is None else None, "rows": 20000 if d.get("flat") is None else 2000,
               "export": True, "columns": cols + mc}
        if d.get("flat") is not None or excel:   # 18-Dec-2026 (V64150): TERRITORY / ZONE / CLUSTER WISE - the TOTAL row only, no SUB TOTAL row
            out["nosub"] = True
        return out

    # ---- data ----
    def _ready(self):
        try:
            return (self.ex.meta_fn(False) or {}).get("ready")
        except Exception:  # noqa: BLE001
            return None

    def _src(self):
        src = self.ex.source(self._ready())
        if self.hier:
            src = rs_hier.over(src, self.hier)
        return src

    def _build_sql(self, d):
        flat = self._flat(d)
        grp = d["grp"]
        parent = grp[:-1]
        first = flat[0][1]
        msel_t = ["%s AS %s" % (psum_sql(c["_sql"], None), c["col"]) for c in self.mcols]
        msel_r = ["%s AS %s" % (psum_sql(c["_sql"], parent or None), c["col"]) for c in self.mcols]
        tot = ["0 AS ROW_NO"] + ["%s AS %s" % ("'TOTAL'" if a == first else "NULL", a) for _s, a, _h in flat] + msel_t
        cols = {a for _s, a, _h in flat}
        if "S_N" in cols and d.get("flat") is None:
            order = "MIN(S_N)"
        else:
            hier = [c for c in ("TERRITORY", "ZONE", "CLUSTER") if c in cols or c in grp]
            order = ", ".join(["IFF(%s = '%s', 1, 0), %s" % (("MAX(%s)" % c) if c not in grp else c, NOT_IN, ("MAX(%s)" % c) if c not in grp else c)
                               for c in hier] + list(grp))
        body = ["ROW_NUMBER() OVER (ORDER BY %s) AS ROW_NO" % order] + ["%s AS %s" % (s, a) for s, a, _h in flat] + msel_r
        if self._excel(d):   # the Excel's rows only: no TOTAL row
            return ("WITH rsx_b AS (SELECT * FROM %s) SELECT %s FROM rsx_b GROUP BY %s ORDER BY ROW_NO"
                    % (self._src(), ", ".join(body), ", ".join(grp)))
        return ("WITH rsx_b AS (SELECT * FROM %s) SELECT %s FROM rsx_b UNION ALL SELECT %s FROM rsx_b GROUP BY %s ORDER BY ROW_NO"
                % (self._src(), ", ".join(tot), ", ".join(body), ", ".join(grp)))

    def _columns(self, s, d, uid):
        """Headings the explorer works out per load (HIGH ATTRITION: the 13 month names) - from its catalogue."""
        try:
            by = (((self.ex.meta_fn(False) or {}).get("cat") or {}).get("byId")) or {}
        except Exception:  # noqa: BLE001
            by = {}
        if not by:
            return s["columns"]
        lab = {"M_" + re.sub(r"[^A-Z0-9]+", "_", k.upper()): v.get("label") for k, v in by.items()}
        out = []
        for c in s["columns"]:
            new = lab.get(c["col"]) or c["name"]
            c2 = dict(c, name=new)
            if c.get("tile"):   # a SUMMARY tile names the column as the page does (HIGH ATTRITION: the month, not a_01)
                c2["tile"] = c["tile"].replace(c["name"], new) if c["name"] in c["tile"] else new
            out.append(c2)
        return out

    def _meta(self, uid, d=None):
        hit = Pack._MEM.get(("meta", self.code, None))
        if hit and time.time() - hit[0] < 300:
            return hit[1]
        r = self._ready() or {}
        ref = str(r.get("finished_at") or r.get("run_id") or r.get("as_of") or "").replace("T", " ")[:16] or "-"
        out = ({"title": self.tag}, ref)
        Pack._MEM[("meta", self.code, None)] = (time.time(), out)
        return out


# ---- the Retail Support reports ----
_HR_HIER = {"TERRITORY": "TERRITORY", "ZONE": "ZONE", "ZM_NM": "ZM_NM", "CLUSTER": "CLUSTER", "CM_NAME": "CM_NM", "ST_NM": "ST_NM"}
PACKS = {}      # slug -> XPack
REPORTS = {}    # rpt.report code -> (page, old urls)
MASTERS = {}    # mst.master code -> page
HR_ONLY = set()
GND_SLUG, GND_TITLE = "installed-vs-current-gnd-gap", "Installed vs Current GND Gap Report"   # was GND GAP - DETAILED GRID (/mis/gnd-gap)


def _add(slug, pack, reports=None, masters=None, hr=False):
    PACKS[slug] = pack
    for code, old in (reports or {}).items():
        REPORTS[code] = ("/rs/" + slug, old)
    for code in masters or []:
        MASTERS[code] = "/rs/" + slug
    if hr:
        HR_ONLY.add(slug)


def _build():
    from . import (mis_fbcj_gap_explorer as fb, mis_hr_attrition_explorer as at, mis_hr_gender_explorer as ge,
                   mis_hr_smasm_gap_explorer as sm, mis_hr_bgv_gap_explorer as bg, mis_hr_local_bgv_explorer as lb,
                   mis_space_sale_gap_explorer as ss, mis_hr_gap_explorers as hg)
    _add("fbcj-entry-gap", XPack("fbcj-entry-gap", "FBCJ Entry Gap Report", fb.EXP, fb.MEASURES),
         reports={"fbcj-entry-gap": ["/mis/fbcj-entry-gap"]})
    _add("high-attrition-store-gap", XPack("high-attrition-store-gap", "High Attrition Store Gap Report", at.EXP, at.MEASURES),
         reports={"hr-high-attrition-gap": ["/mis/hr-attrition-gap"]}, hr=True)
    _add("gender-ratio-gap", XPack("gender-ratio-gap", "Gender Ratio Gap Report", ge.EXP, ge.MEASURES),
         reports={"hr-gender-ratio-tree": ["/mis/hr-gender-ratio"]}, hr=True)
    _add("sm-asm-ecode-release-gap", XPack("sm-asm-ecode-release-gap", "SM-ASM E-Code Release Gap Report", sm.EXP, sm.MEASURES),
         reports={"hr-smasm-gap": ["/mis/hr-smasm-gap"]}, hr=True)
    _add("bgv-bgt-vs-act", XPack("bgv-bgt-vs-act", "BGV BGT vs ACT Report Review", bg.EXP, bg.MEASURES),
         reports={"hr-bgv-gap": ["/mis/hr-bgv-gap"]}, hr=True)
    _add("local-staff-bgv-gap", XPack("local-staff-bgv-gap", "Local Staff BGV Gap Report", lb.EXP, lb.MEASURES),
         masters=["hr-local-staff-bgv-gap-report"], hr=True)
    # DIV / SSN WISE SPACE VS SALE CONTRIBUTION: CONT% = a row's share of its parent (the store, or store x SSN), as the Excel
    sd = dict(ss.EXP.first_dims)
    st = [("ST_CD", "ST_CD"), ("ST_NM", "ST_NM"), ("STATE", "STATE")]

    def sheet(key, tab, grp):
        return {"key": key, "tab": tab, "grp": ["ST_CD"] + grp, "flat": st + [(g, g) for g in grp], "store": None}
    for slug, title, rcode, rpt, sheets, by in (
            ("div-space-vs-sale", "DIV Wise Space vs Sale Contribution", "div-ssn-space-sale-gap", "div-dw",
             [sheet("DIV", "DIV WISE", ["DIV_NM"]), sheet("SSN_DIV", "SSN DIV WISE", ["SSN", "DIV_NM"])], "DIV_NM"),
            ("ssn-space-vs-sale", "SSN Wise Space vs Sale Contribution", "ssn-div-space-sale-gap", "ssn-sw",
             [sheet("SSN", "SSN WISE", ["SSN"]), sheet("SSN_DIV", "SSN DIV WISE", ["SSN", "DIV_NM"])], "SSN")):
        p = XPack(slug, title, ss.EXP, ss.MEASURES, dims=[(c, sd.get(c, c)) for c in ("ST_CD", "ST_NM", "STATE", "SSN", "DIV_NM")],
                  sheets=sheets, summary_by=(by, sd.get(by, by)))
        _add(slug, p, reports={rcode: ["/mis/space-sale-gap?rpt=" + rpt]})
    # the Retail HR gap masters (SEAT / NAPS / GEO / PUNCH / MANAGEMENT / NON MANAGEMENT), Retail Ops hierarchy for store rows
    for slug, title, spec, master in (
            ("seat-bgt-vs-act", "Seat BGT vs ACT Manpower - Gap Report", "hr-gap-seat", "hr-seat-bgt-vs-act"),
            ("naps-bgt-vs-act", "NAPS BGT vs ACT Gap Report", "hr-gap-naps", "hr-naps-bgt-vs-act"),
            ("geo-attendance-gap", "Geo Facing Attendance Gap Report", "hr-gap-geo", "hr-geo-attendance"),
            ("punch-location-gap", "Based Location vs Punch Location Gap Report", "hr-gap-punch", "hr-punch-location-gap"),
            ("management-gap", "Management Gap Report", "hr-gap-mngmt", "hr-mngmt-gap-report"),
            ("non-management-gap", "Non Management Gap Report", "hr-gap-nonmngmt", "hr-non-mngmt-gap-report"),
            # 18-Dec-2026 (V64150): HRMS inactive vs last punch, > 7 days with no leave = absconding; Retail Ops store staff only
            ("inactive-lpunch-absconding-gap", "HRMS Inactive vs Last Punch - Absconding Gap Report", "hr-gap-absc",
             "hr-inactive-lpunch-absc-gap")):
        s = hg.SPECS[spec]
        dcols = {c for c, _l in s.dims}
        hier = {c: f for c, f in _HR_HIER.items() if c in dcols} if "ST_CD" in dcols and "TERRITORY" in dcols else None
        if getattr(s, "own_hier", False):   # the view already keeps only Retail Ops hierarchy stores, with their hierarchy (25 s saved)
            hier = None
        _add(slug, XPack(slug, title, hg.EXPLORERS[spec], s.measures, dims=s.dims, hier=hier,
                         detail_cols=getattr(s, "detail_cols", None), num_dims=getattr(s, "num_dims", ())), masters=[master])
    # 16-Dec-2026 (V64150: "change the structure and format of GND GAP - DETAILED GRID as the NAPS BGT vs ACT Gap Report ... name
    # Installed vs Current GND Gap Report"): the MIS grid /mis/gnd-gap in this design. Its source already maps the Retail Ops
    # hierarchy (rs_hier). The library entry keeps its url; app.py redirects /mis/gnd-gap here (no library write from a local run).
    from . import mis_gnd_gap_explorer as gg
    flag_lab = {"FLAG1": "FLAG (INST vs CUR)", "DIR2": "DIRECTION (CUR vs ALC)", "FLAG2": "FLAG (CUR vs ALC)",
                "SE3": "SHORT / EXCESS (CUR vs BGT)", "SE4": "SHORT / EXCESS (BGT vs ALC)", "FLAG4": "FLAG (BGT vs ALC)"}
    _add(GND_SLUG, XPack(GND_SLUG, GND_TITLE, gg.EXP, gg.MEASURES, dims=[(c, flag_lab.get(c, l)) for c, l in gg.DIMS],
                         tiles=["m_g1", "m_g2", "m_g3", "m_g4"]))


try:
    _build()
except Exception as _e:  # noqa: BLE001  - one bad explorer must not stop the rest of the portal
    import logging
    logging.getLogger("pulse.rs_xpack").exception("Retail Support Retail-Ops pages: %s", _e)


def include(app):
    """The API routers (HR reports: HR / EXEC / PLATFORM only, as their explorers)."""
    from .mis_hr_retail_explorer import hr_only
    for slug, p in PACKS.items():
        app.include_router(p.router, dependencies=[Depends(hr_only)] if slug in HR_ONLY else [])


def seed(cur, rid=None):
    """Library entries open the new pages (only while they still point at the old MIS page)."""
    for code, (page, olds) in REPORTS.items():
        for old in olds:
            cur.execute("update rpt.report set url = %s where code = %s and url in (%s, %s)",
                        (page, code, old, "https://v2pulse.v2retail.com" + old))
