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


def _sheet_sql(code, s):
    if not (_SAFE.match(code) and _SAFE.match(s["key"])):
        raise HTTPException(400, "Bad report.")
    sel = ", ".join(("TRY_TO_DOUBLE(VALS[%d]::VARCHAR) AS %s" if c.get("sqlnum") else "VALS[%d]::VARCHAR AS %s") % (c["i"], c["col"])
                    for c in s["columns"]) or "NULL AS C001"
    return "SELECT %s FROM %s WHERE REPORT = '%s' AND SHEET = '%s' ORDER BY XL_ROW" % (sel, TABLE, code, s["key"])


class MasterPack(LivePack):
    """A Logistics master workbook: LivePack whose spec follows the latest load (PULSE.SCM_MASTER_SPEC) and with KPI cards."""

    def __init__(self, spec):
        code = spec["code"]
        self.master = code
        super().__init__("scmm-" + code, "%s/%s" % (API, code), "%s/%s" % (PAGE, code), spec, spec["title"],
                         lambda sql, p=None: _read(sql, p), self._sql_for, "", tree="dept:WAREHOUSE")

    def _sql_for(self, key):   # not used: _sql reads the current spec
        return _sheet_sql(self.master, self.sheet(key))

    def _sql(self, key):
        return _sheet_sql(self.master, self.sheet(key))

    def _set_spec(self, spec):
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
            .replace("/reports?tree=custom:retailsupport\">Back to Retail Support", "/reports?tree=dept:WAREHOUSE\">Back to SCM")
            .replace("</head>", "<style>.tabgrp.one>b{display:none}"   # just the Excel's sheet tabs
                     ".rs-tile.xwarn{background:#FFF2CC;color:#7A5200}.rs-tile.xwarn .l{color:#7A5200}"
                     ".rs-tile.sm .v{font-size:14px;padding-top:4px;line-height:1.3}"
                     "</style></head>", 1)
            .replace('<script src="/rsmp/rs-grid.js"></script>',
                     '<script src="/rsmp/rs-grid.js"></script><script src="/rsmp/scm-master-kpi.js"></script>', 1))
