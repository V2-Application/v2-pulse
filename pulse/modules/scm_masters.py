"""SCM > LOG-OPS > MASTER: every Logistics master Excel as a report in its library folder, in the ALL VEHICLE MASTER REPORT's format
(16-Dec-2026, V64150: "like vehicle master report i want in same format structure everything same for other folders report").

One page per workbook, /scm-master/<code> (the Retail Ops report page, pulse/rsmp/index.html: a tab per Excel sheet, the Excel's heading
bands and fill colours, Excel-style column filters, freeze / sort / hide, Excel download) with KPI cards on top
(pulse/rsmp/scm-master-kpi.js). Data API /api/v1/scm-master/<code>, read live from V2RETAIL.PULSE.SCM_MASTER_RPT; the tabs / columns /
cards are the spec the loader built from the Excel (snowflake/scm-masters/load_scm_masters.py): read from PULSE.SCM_MASTER_SPEC with the
refresh time, so a reload with changed Excel columns shows without a deploy. scm_masters_spec.json (the same specs, in the repo) gives the
report list at start-up. The 01-VEHICLE MASTER main report stays scm_vehicle_master.py.

KPI cards: GET /api/v1/scm-master/<code>/<sheet>/kpi with the page's own q / f (search, column filters) - counted here over ALL the
sheet's rows those leave (the page draws 200 rows at a time), as the column filters count."""
import datetime
import html
import json
import os
import re
import time
from collections import Counter

from fastapi import Depends, HTTPException

from ..iam.context import Ctx
from .mis_explorer_engine import make_reader
from .rs_live import LivePack
from .sopchk import VIEW, Pack, _apply, _filters, _is_total

TABLE, SPEC_TABLE = "V2RETAIL.PULSE.SCM_MASTER_RPT", "V2RETAIL.PULSE.SCM_MASTER_SPEC"
API, PAGE = "/api/v1/scm-master", "/scm-master"
SPEC_JSON = os.path.join(os.path.dirname(__file__), "scm_masters_spec.json")
_SAFE = re.compile(r"^[A-Za-z0-9-]+$")

_read, _connect = make_reader("scm-masters")


def _norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def _calc_sql(c, j=None):
    """A calculated column (spec "calc" = terms, each a list of VALS indexes multiplied together; the terms added up).
    One term: blank when any factor is blank. More terms: blank when the first is, the others count 0 when blank."""
    # a factor is a VALS index of this sheet's row (a.), or "s<n>" = VALS[n] of the joined SUMMARY row (s., sheet "join" below),
    # or "w" = the joined row's weight: 0.5 on a TOTAL (ONE WAY) row, 1 on TOTAL (ROUND TRIP)
    def f(i):
        if i == "w":
            return "IFF(UPPER(a.VALS[%d]::VARCHAR) LIKE 'TOTAL (ONE WAY)%%', 0.5, 1)" % int(j["loc"])
        return "TRY_TO_DOUBLE(s.VALS[%d]::VARCHAR)" % int(i[1:]) if isinstance(i, str) else "TRY_TO_DOUBLE(a.VALS[%d]::VARCHAR)" % int(i)
    terms = [" * ".join(f(i) for i in t) for t in c["calc"]]
    if len(terms) == 1:
        return "(%s) AS %s" % (terms[0], c["col"])
    return "IFF((%s) IS NULL, NULL, %s) AS %s" % (terms[0], " + ".join("COALESCE(%s, 0)" % t for t in terms), c["col"])


_OWN_TABLE = re.compile(r"^V2RETAIL\.PULSE\.SCM_[A-Z0-9_]+$")
_SQL_COL = re.compile(r"^[A-Z][A-Z0-9_]*$")


def _sheet_sql(code, s):
    if not (_SAFE.match(code) and _SAFE.match(s["key"])):
        raise HTTPException(400, "Bad report.")
    if s.get("table"):   # 17-Dec-2026: a sheet loaded as its own table (load_scm_masters.py load_tables), one column per Excel column
        if not _OWN_TABLE.match(s["table"]) or not all(_SQL_COL.match(c.get("sql") or "") for c in s["columns"]):
            raise HTTPException(400, "Bad report.")
        sel = ", ".join("%s AS %s" % (c["sql"], c["col"]) for c in s["columns"]) or "NULL AS C001"
        return "SELECT %s FROM %s ORDER BY XL_ROW" % (sel, s["table"])
    j, join = s.get("join"), ""
    sel = ", ".join(_calc_sql(c, j) if c.get("calc") else
                    ("TRY_TO_DOUBLE(a.VALS[%d]::VARCHAR) AS %s" if c.get("sqlnum") else "a.VALS[%d]::VARCHAR AS %s") % (c["i"], c["col"])
                    for c in s["columns"]) or "NULL AS C001"
    if j:   # ALL ROUTES: each route's TOTAL (ONE WAY) and TOTAL (ROUND TRIP) rows joined to its SUMMARY row (SL NO. n = ROUTE-n)
        join = (" LEFT JOIN %s s ON s.REPORT = a.REPORT AND s.SHEET = 'SUMMARY' AND TRY_TO_NUMBER(s.VALS[%d]::VARCHAR) = "
                "TRY_TO_NUMBER(REGEXP_SUBSTR(a.VALS[%d]::VARCHAR, '[0-9]+')) AND (UPPER(a.VALS[%d]::VARCHAR) LIKE 'TOTAL (ROUND TRIP)%%' "
                "OR UPPER(a.VALS[%d]::VARCHAR) LIKE 'TOTAL (ONE WAY)%%')"
                % (TABLE, int(j["sl"]), int(j["route"]), int(j["loc"]), int(j["loc"])))
    return "SELECT %s FROM %s a%s WHERE a.REPORT = '%s' AND a.SHEET = '%s' ORDER BY a.XL_ROW" % (sel, TABLE, join, code, s["key"])


# Default view (17-Dec-2026, V64150: "the default view is this"): the columns a report opens with, on every sheet; the others are
# hidden (spec "xhide") and come back from the page's "Columns" picker (Show all / a tick each / Default view).
DEFAULT_VIEW = {
    "scm-freight-rate-comparison": ["S. No.", "Origin", "Hub Code", "Hub Name", "Hub PIN", "Distance (km)",
                                    "L1 Rate", "L1 Transporter", "L2 Rate", "L2 Transporter", "L3 Rate", "L3 Transporter"],
}


# ... or the columns a report opens without (17-Dec-2026, V64150: "hide the hyperlink column in maker checker report").
DEFAULT_HIDE = {
    "scm-logops-maker-checker": ["HYPERLINK"],
    "scm-logops-tcode-master": ["HL"],   # "also in the t-code report"
    "scm-rdcops-maker-checker": ["HL", "PROCESS TYPE", "PATH", "T-CODE", "SCREEN HL"],   # HL as the LOG-OPS one; the rest hidden in the Excel
}


# Column layout (17-Dec-2026, V64150: "fix the table row and columns and text allignment properly for these 3 reports"):
# heading -> (width px, align c / l). Codes, serial numbers, types and times centred; long text left, wrapped inside its width.
_C, _L = "c", "l"
LAYOUT = {
    "scm-logops-maker-checker": {
        "S. NO": (55, _C), "LOC NAME": (140, _L), "LOC CODE": (80, _C), "DEPT": (90, _C), "SUB DEPARTMENT-1": (140, _L),
        "SUB DEPARTMENT-2": (140, _L), "SUBJECT": (170, _L), "PARAMETERS": (200, _L), "RPT SN.": (60, _C),
        "REPORT NAME": (260, _L), "PATH": (100, _C), "HYPERLINK": (100, _C),
        "EMP-CD": (85, _C), "NAME": (150, _L), "USER ID": (210, _L), "USER TYPE": (95, _C),
    },
    "scm-logops-tcode-master": {
        "S.NO": (55, _C), "USER ID OWNER-EMP CD LOCATION": (130, _C), "DEPT": (90, _C), "SUB DEPARTMENT": (140, _L),
        "SUBJECT": (160, _L), "REPORT NAME": (240, _L), "TIER TYPE": (90, _C), "PROCESS TYPE": (110, _C),
        "PROCESS S.NO": (80, _C), "PROCESS NAME": (220, _L), "APPLICATION NAME": (120, _C), "HL": (80, _C),
        "T-CODE": (220, _L), "T-CODE PURPOSE": (300, _L),
    },
    "scm-logops-yes-no": {
        "S. NO.": (55, _C), "LOC CODE": (80, _C), "DEPT": (80, _C), "SUB DEPT": (120, _L), "DESG": (100, _C),
        "NAME": (150, _L), "E-CODE": (80, _C), "KRA": (320, _L), "TASK TYPE": (110, _C), "REPORT REVIEW": (260, _L),
        "FREQ": (90, _C), "FROM": (80, _C), "TO": (80, _C), "TIME (HR)": (80, _C), "DAY": (90, _C),
    },
    "scm-rdcops-maker-checker": {   # RDC-OPS > MAKER/CHECKER, same day
        "S.NO": (65, _C), "USER ID OWNER- LOCATION": (110, _C), "DEPT": (110, _C), "SUB DEPT-1": (120, _L), "SUB DEPT-2": (140, _L),
        "SUBJECT": (250, _L), "PROCESS TYPE": (110, _C), "PROCESS S.NO": (95, _C), "PROCESS NAME": (230, _L),
        "APPLICATION NAME": (130, _C), "PATH": (110, _C), "HL": (65, _C), "STATUS": (105, _C), "AUTOMATION PRIOR": (135, _C),
        "T-CODE": (190, _L), "FREQUENCY": (115, _C), "USER ID LOC": (95, _C), "USER ID OWNER-EMP CD": (115, _C),
        "USER ID OWNER": (160, _L), "USER ID": (150, _L), "USER TYPE": (105, _C), "T_CD CHECKLIST": (125, _C), "MODULE": (100, _C),
        "SCREEN HL": (85, _C), "OPERATIONAL": (125, _C), "PRIORITY": (100, _C), "GROUP": (95, _C),
    },
    "scm-rdcops-yes-no": {   # RDC-OPS > Y/N, same day: the DAILY KRA list
        "LOC": (140, _L), "EMP NAME": (160, _L), "E-CODE": (85, _C), "Department": (100, _C), "Sub Department": (120, _L),
        "SUB-DEPT": (90, _C), "Title": (380, _L), "Task Type": (95, _C), "Frequency": (95, _C), "DAY": (100, _C),
    },
    "scm-logops-frk-cla-hr": {   # LOG-OPS > HR, same day
        "S NO.": (60, _C), "DESIGNATION": (220, _L), "NAME": (180, _L), "E-CODE": (90, _C), "RESPONSIBILITY": (320, _L),
        "SHIFT": (90, _C), "IN TIME": (85, _C), "OUT TIME": (85, _C),
    },
}


# Calculated columns (17-Dec-2026, V64150, ROUTE MASTER MXL / SXL SUMMARY): "int day * PER DAY/VEH.RENT", "int day * PER DAY/DRV.SALY."
# and Total Route Cost RT = itself + those two. Worked out when the page reads the rows (not stored), so they follow every reload.
# sheet key -> [(new heading or an existing one to replace, [[factor headings], ...] added up)]
_ROUTE_CALC = [
    ("INT DAY VEH.RENT (₹)", [["INT DAY", "PER DAY/VEH.RENT"]]),
    ("INT DAY DRV.SALY. (₹)", [["INT DAY", "PER DAY/DRV.SALY."]]),
    ("Total Route Cost RT (₹)", [["Total Route Cost RT (₹)"], ["INT DAY", "PER DAY/VEH.RENT"], ["INT DAY", "PER DAY/DRV.SALY."]]),
]
# ALL ROUTES (same day, "its should also replicate in the all routes tabs also the total will match with the summary total"): the same
# two columns on each route's TOTAL (ROUND TRIP) row, from its SUMMARY row ("S>" = a SUMMARY heading); that row's Total Route Cost RT
# = the Excel's + both, so it equals the SUMMARY's. Milestone rows stay as in the Excel.
# TOTAL (ONE WAY) row (same day, "will be the half of TOTAL (ROUND TRIP) for these two coulmns"): both columns at half ("W" = 0.5 there,
# 1 on ROUND TRIP), and its total gets the halves too, so it stays half of the ROUND TRIP total as in the Excel.
_ROUTE_ALL_CALC = [
    ("INT DAY VEH.RENT (₹)", [["W", "S>INT DAY", "S>PER DAY/VEH.RENT"]]),
    ("INT DAY DRV.SALY. (₹)", [["W", "S>INT DAY", "S>PER DAY/DRV.SALY."]]),
    ("Total Route Cost RT (₹)", [["Total Route Cost RT (₹)"], ["W", "S>INT DAY", "S>PER DAY/VEH.RENT"],
                                 ["W", "S>INT DAY", "S>PER DAY/DRV.SALY."]]),
]
_ROUTE_ALL_JOIN = {"sl": "S>SL NO.", "route": "ROUTE NO.", "loc": "Milestone / Location"}
CALC = {code: {"SUMMARY": _ROUTE_CALC, "ALL-ROUTES": _ROUTE_ALL_CALC} for code in ("scm-route-master", "scm-route-master-sxl")}
JOIN = {code: {"ALL-ROUTES": _ROUTE_ALL_JOIN} for code in ("scm-route-master", "scm-route-master-sxl")}


def _calc_cols(code, spec):
    own = lambda s: {_norm(c["name"]).upper(): c["i"] for c in s["columns"] if not c.get("calc")}   # noqa: E731  (the Excel's own columns)
    summ = next((own(s) for s in spec.get("sheets", []) if s.get("key") == "SUMMARY"), {})

    def pos(n, idx):   # a heading -> its VALS index; "S>heading" -> "s<index>" on the SUMMARY sheet; "W" -> the row weight "w"
        if n == "W":
            return "w"
        return "s%d" % summ[_norm(n[2:]).upper()] if n.startswith("S>") else idx[_norm(n).upper()]

    for s in spec.get("sheets", []):
        todo = CALC.get(code, {}).get(s.get("key"))
        if not todo:
            continue
        cols = s["columns"]
        idx = own(s)
        jn = JOIN.get(code, {}).get(s.get("key"))
        if jn:
            try:
                s["join"] = {k: int(str(pos(v, idx)).lstrip("s")) for k, v in jn.items()}
            except KeyError:
                continue   # a heading it joins on is gone: the tab stays as in the Excel
        for name, terms in todo:
            try:
                calc = [[pos(n, idx) for n in t] for t in terms]
            except KeyError:
                continue   # the Excel no longer has a factor: leave the column out
            old = next((c for c in cols if _norm(c["name"]).upper() == _norm(name).upper()), None)
            if old is not None:
                old["calc"] = calc
                continue
            last = cols[-1]
            n = max(int(c["col"][1:]) for c in cols) + 1
            cols.append({"col": "C%03d" % n, "i": -1, "name": name, "groups": [], "fmt": "num", "bg": last.get("bg"), "fg": last.get("fg"),
                         "sqlnum": True, "dp": 2, "calc": calc})
    return spec


def _default_view(code, spec):
    spec = _calc_cols(code, spec)
    show = {_norm(n).upper() for n in DEFAULT_VIEW.get(code, [])}
    hide = {_norm(n).upper() for n in DEFAULT_HIDE.get(code, [])}
    lay = {_norm(k).upper(): v for k, v in LAYOUT.get(code, {}).items()}
    if not show and not hide and not lay:
        return spec
    for s in spec.get("sheets", []):
        for c in s.get("columns", []):
            n = _norm(c.get("name")).upper()
            if (show and n not in show) or n in hide:
                c["xhide"] = True
            if n in lay:
                c["cw"], c["al"] = lay[n]
    return spec


class MasterPack(LivePack):
    """A Logistics master workbook: LivePack whose spec follows the latest load (PULSE.SCM_MASTER_SPEC) and with KPI cards."""

    def __init__(self, spec):
        code = spec["code"]
        self.master = code
        super().__init__("scmm-" + code, "%s/%s" % (API, code), "%s/%s" % (PAGE, code), _default_view(code, spec), spec["title"],
                         lambda sql, p=None: _read(sql, p), self._sql_for, "", tree="dept:WAREHOUSE")

    def _sql_for(self, key):   # not used: _sql reads the current spec
        return _sheet_sql(self.master, self.sheet(key))

    def _sql(self, key):
        return _sheet_sql(self.master, self.sheet(key))

    def _set_spec(self, spec):
        spec = _default_view(self.master, spec)
        self.spec = spec
        self.by_key = {s["key"]: s for s in spec["sheets"]}

    def _meta(self, uid, d=None):
        hit = Pack._MEM.get(("meta", self.code, None))
        if hit and time.time() - hit[0] < 300:
            return hit[1]
        _names, raw = self._run("meta", "SELECT TO_VARCHAR(LOADED_AT, 'YYYY-MM-DD HH24:MI'), SPEC FROM %s WHERE REPORT = '%s'"
                                % (SPEC_TABLE, self.master), {}, [], 1, uid)
        ref = "-"
        if raw:
            ref = str(raw[0][0] or "-")
            try:
                spec = json.loads(raw[0][1])
                if spec.get("sheets"):
                    self._set_spec(spec)
            except (TypeError, ValueError):
                pass
        out = ({"title": self.tag}, ref)
        Pack._MEM[("meta", self.code, None)] = (time.time(), out)
        return out

    def _routes(self):
        super()._routes()

        @self.router.get("/{key}/kpi")
        def kpi(key: str, q: str = "", f: str = "", ctx: Ctx = Depends(VIEW)):
            self._meta(ctx.user_id)
            s = self.sheet(key)
            rows = [r for r in _apply(s, self._data(s, key, ctx), q, _filters(f, len(s["columns"]))) if not _is_total(r)]
            return {"key": key, "tiles": tiles(s, rows)}


# ---- KPI cards (the kinds: snowflake/scm-masters/load_scm_masters.py, above REPORTS)
def _idx(cols, pat):
    band, _, name = pat.rpartition(">")
    try:
        return [i for i, c in enumerate(cols) if re.fullmatch(name, _norm(c["name"]), re.I)
                and (not band or any(re.fullmatch(band, _norm(g), re.I) for g in c.get("groups") or []))]
    except re.error:
        return []


def _date_idx(cols, pat):
    """A band name = its date columns; else the columns the pattern names."""
    band = [i for i, c in enumerate(cols) if c["fmt"] == "date" and any(_norm(g).upper() == _norm(pat).upper() for g in c.get("groups") or [])]
    return band or _idx(cols, pat)


_PH = {"", "-", "_", "--", "NA", "N/A", "NIL", "#N/A"}   # placeholders count as blank (a "-" vehicle is no vehicle)


def _blank(v):
    return v is None or str(v).strip().upper() in _PH


def _num(v):
    try:
        return float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _iso(v):
    s = "" if v is None else str(v).strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}", s):
        return s[:10]
    if re.fullmatch(r"\d{5}(\.0+)?", s) and 20000 < float(s) < 80000:   # an Excel date serial
        return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(float(s)))).isoformat()
    return None


def inr(x, dp=0):
    """Indian digit grouping: 12,34,567."""
    neg, x = x < 0, abs(x)
    s = ("%.*f" % (dp, x)) if dp else "%d" % round(x)
    whole, _, frac = s.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        whole = head + "," + tail
    return ("-" if neg else "") + whole + ("." + frac if frac else "")


def tiles(s, rows):
    cols = s["columns"]
    now = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)   # India's calendar day
    t0, t30 = now.date().isoformat(), (now.date() + datetime.timedelta(days=30)).isoformat()
    out = []
    for k in s.get("kpi") or []:
        kind, label = k[0], k[1]
        pat = k[2] if len(k) > 2 else None
        arg = k[3] if len(k) > 3 else None
        opt = k[4] if len(k) > 4 and isinstance(k[4], dict) else {}
        rs = rows
        if opt.get("w"):
            wi = _idx(cols, opt["w"])
            rs = [r for r in rows if any(not _blank(r[i]) for i in wi)]
        ii = (_date_idx(cols, pat) if kind in ("expired", "due30") else _idx(cols, pat)) if pat else []
        if pat and not ii:
            continue   # the Excel no longer has that column
        v, cls, tip = "", "", ""
        if kind == "count":
            v = inr(len(rs))
        elif kind == "distinct":
            v = inr(len({_norm(r[ii[0]]).upper() for r in rs if not _blank(r[ii[0]])}))
        elif kind in ("sum", "avg", "max", "sum_inr", "avg_inr"):
            xs = [x for x in (_num(r[ii[0]]) for r in rs) if x is not None]
            base = kind.split("_")[0]
            x = sum(xs) if base == "sum" else (sum(xs) / len(xs) if xs else 0) if base == "avg" else (max(xs) if xs else 0)
            dp = 1 if base == "avg" and abs(x) < 1000 and x % 1 else 0
            v = ("₹ " if kind.endswith("_inr") else "") + inr(x, dp)
        elif kind == "eq":
            want = {w.strip().upper() for w in str(arg or "").split("|")}
            v = inr(sum(1 for r in rs if any(_norm(r[i]).upper() in want for i in ii)))
        elif kind == "has":
            rx = re.compile(str(arg or ""), re.I)
            v = inr(sum(1 for r in rs if any(not _blank(r[i]) and rx.search(str(r[i])) for i in ii)))
        elif kind == "nonblank":
            v = inr(sum(1 for r in rs if any(not _blank(r[i]) for i in ii)))
        elif kind in ("expired", "due30"):
            n = 0
            for r in rs:
                ds = [d for d in (_iso(r[i]) for i in ii) if d]
                ex = any(d < t0 for d in ds)
                if (kind == "expired" and ex) or (kind == "due30" and not ex and any(t0 <= d <= t30 for d in ds)):
                    n += 1
            names = ", ".join(_norm(cols[i]["name"]) for i in ii)
            v = inr(n)
            if kind == "expired":
                cls, tip = (" xbad" if n else " xgood"), "Rows with a date before today in: " + names
            else:
                cls, tip = (" xwarn" if n else ""), "Rows with a date in the next 30 days (none past) in: " + names
        elif kind == "top":
            cnt = Counter(_norm(r[ii[0]]).upper() for r in rs if not _blank(r[ii[0]]))
            v = " · ".join("%s %s" % (a, inr(b)) for a, b in cnt.most_common(3)) or "-"
            cls = " sm"
        else:
            continue
        out.append({"l": label, "v": v, "c": cls, "t": tip})
    return out


# ---- the reports (from the repo spec; each one's spec is refreshed from Snowflake when its page reads it)
def _load_specs():
    try:
        with open(SPEC_JSON, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as e:
        print("SCM master reports: no spec (%s)" % e, flush=True)
        return {}


PACKS = {code: MasterPack(spec) for code, spec in _load_specs().items()}
routers = [p.router for p in PACKS.values()]


def page_body(body, code):
    """The Retail Ops report page (rsmp/index.html, as app.py serves it) for one master report: its API, title, the SCM back link, the
    KPI cards script."""
    p = PACKS[code]
    title = html.escape(p.spec["title"])
    src = html.escape("Logistics master · %s · " % os.path.basename(p.spec.get("file") or p.spec.get("source") or ""))
    return (body.replace("/api/v1/hr-manpower-plan", "%s/%s" % (API, code))
            .replace("Hierarchy Tracker - Manpower Plan", title)
            .replace("BGT vs ACT vs EXCESS per role · territory / zone / cluster / store · ", src)
            .replace("custom:retailsupport|Retail Support", "dept:WAREHOUSE|SCM")
            .replace("<body ", "<body data-colpick ", 1)   # 17-Dec-2026: the "Columns" picker (show / hide columns) on every SCM master
            .replace("/reports?tree=custom:retailsupport\">Back to Retail Support", "/reports?tree=dept:WAREHOUSE\">Back to SCM")
            .replace("</head>", "<style>.tabgrp.one>b{display:none}"   # just the Excel's sheet tabs
                     ".rs-tile.xwarn{background:#FFF2CC;color:#7A5200}.rs-tile.xwarn .l{color:#7A5200}"
                     ".rs-tile.sm .v{font-size:14px;padding-top:4px;line-height:1.3}"
                     "</style></head>", 1)
            .replace('<script src="/rsmp/rs-grid.js"></script>',
                     '<script src="/rsmp/rs-grid.js"></script><script src="/rsmp/scm-master-kpi.js"></script>', 1))
