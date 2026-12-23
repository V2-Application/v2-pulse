"""IT > HO IT INFRA REPORT (18-Dec-2026): every head-office IT asset and its status, from the IT Asset Management portal
(https://v2itasset.v2retail.com, its REST API under /api). Head office = the portal's locations of type 'Head Office' (today RH01 GURUGRAM).

Pull: worker job itinfra_pull, daily 07:00 IST (migration 0043; run it by hand from the job list after a deploy). It logs in with a portal
account (env.bat: PULSE_ITASSET_USER / PULSE_ITASSET_PASSWORD; only GET calls after the login, nothing is written to the portal) and
stores every head-office asset in ops.itinfra_snapshot (one row per pull, the newest 30 kept). A failed pull is stored too (error), and
the page keeps showing the last good one with the error in its note.

Report: /it-infra, the Retail Ops report page (sopchk/app.js, template rocards/index.html with a tile strip) on /api/v1/it-infra.
Sheets SUMMARY (category x status / condition / warranty), ASSET DETAIL (one row per asset), EXCEPTIONS (assets that need action).
Tiles = the SUMMARY TOTAL row; each opens the sheet filtered to its rows (?sheet=...&f=...). Gate: reports.view.
Library: IT (dept IT_ADMIN) > IT INFRA REPORT, also linked in Retail Operations > FUNCTION > IT.

Portal fields: status active / maintenance / inactive / retired; condition new / excellent / good / fair / poor / damaged (lower case).
Department, sub-department, employee, assigned date, CPU / RAM / storage, host name and IP are inside notes
("[DEPT:IT][SUBDEPT:][EMP:NOT ASSIGN][ADATE:2026-11-23][SPECS:CPU:..|RAM:..|STYP:SSD|SSIZ:477 GB] Auto-imported from IT Asset Scan: HOPC827 (192.168.148.178)");
the OS is before " | LOC:" in vendor. assigned_to / assigned_user, purchase_date and warranty_expiry are mostly blank in the portal."""
import datetime
import json
import os
import re
import time

import requests
from fastapi import APIRouter, HTTPException

from .. import db
from .sopchk import Pack

BASE = "https://v2itasset.v2retail.com/api"
TITLE = "HO IT INFRA REPORT"
KEEP = 30                 # snapshots kept
WARN_DAYS = 90            # warranty / AMC ending within this many days = an exception
STATUSES = ("active", "maintenance", "inactive", "retired")
BAD_COND = ("poor", "damaged", "not working", "faulty", "bad")
IST = datetime.timedelta(hours=5, minutes=30)
_BG = "#FFF2CC"


# ---------------------------------------------------------------- pull (worker)
def _session():
    user, pw = os.environ.get("PULSE_ITASSET_USER", ""), os.environ.get("PULSE_ITASSET_PASSWORD", "")
    if not user or not pw:
        raise RuntimeError("PULSE_ITASSET_USER / PULSE_ITASSET_PASSWORD are not set in env.bat")
    s = requests.Session()
    r = s.post(BASE + "/auth/login", json={"email": user, "password": pw}, timeout=30)
    if r.status_code != 200 or not (r.json() or {}).get("token"):
        raise RuntimeError("IT asset portal login failed (HTTP %s)" % r.status_code)
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s


def fetch():
    """(head-office location codes, every asset of those locations) - read live from the portal."""
    s = _session()
    r = s.get(BASE + "/auth/stores", timeout=30)
    r.raise_for_status()
    stores = r.json()
    stores = stores if isinstance(stores, list) else stores.get("stores") or stores.get("data") or []
    hos = sorted({str(x.get("c")).strip() for x in stores if x.get("t") == "Head Office" and x.get("c")})
    if not hos:
        raise RuntimeError("the portal lists no 'Head Office' location")
    out, seen = [], set()
    for loc in hos:
        page = 1
        while page <= 200:
            r = s.get(BASE + "/assets", params={"location": loc, "page": page, "limit": 200}, timeout=60)
            r.raise_for_status()
            d = r.json()
            batch = d.get("assets") or []
            for a in batch:
                if a.get("id") not in seen:
                    seen.add(a.get("id"))
                    a.pop("qr_code", None)
                    a.pop("image_url", None)
                    a["_loc"] = loc
                    out.append(a)
            if len(batch) < 200 or len(out) >= int(d.get("total") or 0) * len(hos):
                break
            page += 1
    return hos, out


def pull():
    """Worker job itinfra_pull: one snapshot of the head-office assets into ops.itinfra_snapshot."""
    try:
        hos, rows = fetch()
        err = None
    except Exception as e:  # noqa: BLE001 - stored, the page shows the last good pull
        hos, rows, err = [], [], "%s: %s" % (type(e).__name__, str(e)[:500])
    with db.tx() as cur:
        cur.execute("insert into ops.itinfra_snapshot (locations, total, rows, error) values (%s,%s,%s::jsonb,%s)",
                    (",".join(hos), len(rows), json.dumps(rows, default=str), err))
        cur.execute("delete from ops.itinfra_snapshot where id not in (select id from ops.itinfra_snapshot order by id desc limit %s)", (KEEP,))
    if err:
        raise RuntimeError(err)
    return {"locations": hos, "assets": len(rows)}


def _latest():
    """(newest good snapshot row or None, newest error text or None)."""
    hit = _CACHE.get("snap")
    if hit and time.time() - hit[0] < 300:
        return hit[1]
    with db.tx() as cur:
        cur.execute("select id, pulled_at, locations, total, rows from ops.itinfra_snapshot where error is null order by id desc limit 1")
        good = cur.fetchone()
        cur.execute("select pulled_at, error from ops.itinfra_snapshot order by id desc limit 1")
        last = cur.fetchone()
    err = last["error"] if last and last["error"] else None
    out = (good, err)
    _CACHE["snap"] = (time.time(), out)
    return out


_CACHE = {}


# ---------------------------------------------------------------- one asset -> report fields
_TAG = re.compile(r"\[([A-Z]+):([^\]]*)\]")
_SCAN = re.compile(r"IT Asset Scan:\s*(\S+)\s*\(([^)]*)\)")


_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")   # control characters some portal records carry (break the Excel export)


def _clean(v):
    v = str(v or "").strip()
    return "" if v in ("0", "-", "NA", "N/A", "null", "None") else v


def _brand(v):
    v = re.sub(r"[\s.]+$", "", _clean(v)).upper()
    return {"LENAVO": "LENOVO", "I-BALL": "IBALL", "ASSAMBLED": "ASSEMBLED"}.get(v, v)


def _day(v):
    v = str(v or "")[:10]
    return v if re.match(r"^\d{4}-\d{2}-\d{2}$", v) else ""


def _asset(a, today):
    notes = str(a.get("notes") or "")
    tags = {k: v.strip() for k, v in _TAG.findall(notes)}
    specs = dict(p.split(":", 1) for p in (tags.get("SPECS") or "").split("|") if ":" in p)
    scan = _SCAN.search(notes)
    remark = _SCAN.sub("", _TAG.sub("", notes)).replace("Auto-imported from", "").strip(" .;-")
    vend = str(a.get("vendor") or "")
    os_ = vend.split("|")[0].strip() if "|" in vend and "LOC:" in vend.split("|", 1)[1] else ""
    emp = tags.get("EMP", "")
    w = _day(a.get("warranty_expiry"))
    wd = (datetime.date.fromisoformat(w) - today).days if w else None
    status = str(a.get("status") or "").strip().lower()
    cond = str(a.get("condition") or "").strip().lower()
    return {
        "TAG": a.get("asset_tag") or "", "NAME": a.get("name") or "", "CAT": (a.get("category_name") or "OTHER").upper(),
        "BRAND": _brand(a.get("brand")), "MODEL": _clean(a.get("model")), "SERIAL": _clean(a.get("serial_number")),
        "LOC": a.get("_loc") or "", "DEPT": tags.get("DEPT", "").upper(), "SUBDEPT": tags.get("SUBDEPT", "").upper(),
        "EMP": "" if emp.upper() in ("NOT ASSIGN", "NOT ASSIGNED") else emp, "USER": a.get("assigned_user") or "",
        "HOST": scan.group(1) if scan else "", "IP": scan.group(2) if scan else "", "OS": os_,
        "CPU": specs.get("CPU", ""), "RAM": specs.get("RAM", ""),
        "DISK": " ".join(x for x in (specs.get("SSIZ", ""), specs.get("STYP", "")) if x),
        "STATUS": status.upper(), "COND": cond.upper(), "BUY": _day(a.get("purchase_date")), "WTY": w, "WDAYS": wd,
        "ADATE": _day(tags.get("ADATE")), "UPD": _day(a.get("updated_at")), "REMARK": remark,
        "_s": status, "_c": cond,
    }


def _safe(a):
    return {k: (_CTRL.sub("", v).strip() if isinstance(v, str) else v) for k, v in a.items()}


# ---------------------------------------------------------------- sheets
def _c(col, name, fmt="text", grp=None, bg=None):
    c = {"col": col, "groups": [grp] if grp else [], "name": name, "fmt": fmt}
    if bg:
        c["bg"] = bg
    return c


SUMMARY_COLS = [
    _c("CAT", "CATEGORY", bg=_BG), _c("N", "TOTAL\nASSETS", "num"),
    _c("ACTIVE", "ACTIVE", "num", "STATUS"), _c("MAINTENANCE", "MAINTE-\nNANCE", "num", "STATUS"),
    _c("INACTIVE", "INACTIVE", "num", "STATUS"), _c("RETIRED", "RETIRED", "num", "STATUS"),
    _c("ACT_PCT", "ACTIVE %", "pct", "STATUS"),
    _c("C_OK", "NEW / GOOD", "num", "CONDITION"), _c("C_BAD", "POOR /\nDAMAGED", "num", "CONDITION"),
    _c("W_EXP", "EXPIRED", "num", "WARRANTY / AMC"), _c("W_SOON", "ENDS IN\n%d DAYS" % WARN_DAYS, "num", "WARRANTY / AMC"),
    _c("W_NA", "NOT\nRECORDED", "num", "WARRANTY / AMC"),
]
DETAIL_COLS = [
    _c("SNO", "S NO.", "num"), _c("TAG", "ASSET\nTAG", bg=_BG), _c("NAME", "ASSET NAME"), _c("CAT", "CATEGORY"),
    _c("BRAND", "MAKE"), _c("MODEL", "MODEL"), _c("SERIAL", "SERIAL NO."),
    _c("LOC", "LOCATION", grp="ALLOCATION"), _c("DEPT", "DEPT", grp="ALLOCATION"), _c("SUBDEPT", "SUB DEPT", grp="ALLOCATION"),
    _c("EMP", "EMPLOYEE", grp="ALLOCATION"), _c("ADATE", "ASSIGNED\nDATE", "date", "ALLOCATION"),
    _c("HOST", "HOST NAME", grp="SYSTEM"), _c("IP", "IP", grp="SYSTEM"), _c("OS", "OS", grp="SYSTEM"),
    _c("CPU", "CPU", grp="SYSTEM"), _c("RAM", "RAM", grp="SYSTEM"), _c("DISK", "STORAGE", grp="SYSTEM"),
    _c("STATUS", "STATUS", grp="STATUS"), _c("COND", "CONDITION", grp="STATUS"),
    _c("BUY", "PURCHASE\nDATE", "date", "WARRANTY / AMC"), _c("WTY", "WARRANTY\nEND", "date", "WARRANTY / AMC"),
    _c("UPD", "LAST UPDATED\n(PORTAL)", "date"), _c("REMARK", "REMARKS"),
]
EXC_COLS = [
    _c("SNO", "S NO.", "num"), _c("EXC", "EXCEPTION", bg=_BG), _c("TAG", "ASSET\nTAG"), _c("CAT", "CATEGORY"),
    _c("BRAND", "MAKE"), _c("MODEL", "MODEL"), _c("SERIAL", "SERIAL NO."), _c("DEPT", "DEPT"), _c("EMP", "EMPLOYEE"),
    _c("HOST", "HOST NAME"), _c("STATUS", "STATUS"), _c("COND", "CONDITION"), _c("WTY", "WARRANTY\nEND", "date"),
    _c("WDAYS", "DAYS TO\nWARRANTY END", "num"), _c("UPD", "LAST UPDATED\n(PORTAL)", "date"),
]
EXC_TYPES = ("UNDER MAINTENANCE", "INACTIVE", "POOR / DAMAGED CONDITION", "WARRANTY EXPIRED", "WARRANTY ENDS IN %d DAYS" % WARN_DAYS)


def _sheet(key, label, kind, title, cols, rows):
    return {"key": key, "sheet": label, "kind": kind, "title": "%s · %s" % (TITLE, title), "group": "", "link_title": "%s — %s" % (TITLE, title),
            "depth": 1 + max(len(c["groups"]) for c in cols), "store_col": None, "rows": rows, "export": True, "nosub": True, "columns": cols}


SPEC = {"source": "IT Asset Management portal (v2itasset.v2retail.com), head-office locations, pulled daily 07:00 IST", "loaded_at": "",
        "xlsx": True,
        "sheets": [_sheet("SUMMARY", "SUMMARY", "one", "Summary (category wise)", SUMMARY_COLS, 50),
                   _sheet("DETAIL", "ASSET DETAIL", "detail", "Asset detail", DETAIL_COLS, 5000),
                   _sheet("EXCEPTIONS", "EXCEPTIONS", "detail", "Exceptions (needs action)", EXC_COLS, 5000)]}


def _summary(assets):
    def add(g, a):
        g["N"] += 1
        if a["_s"] in STATUSES:
            g[a["_s"].upper()] += 1
        g["C_BAD" if a["_c"] in BAD_COND else "C_OK"] += 1
        if a["WDAYS"] is None:
            g["W_NA"] += 1
        elif a["WDAYS"] < 0:
            g["W_EXP"] += 1
        elif a["WDAYS"] <= WARN_DAYS:
            g["W_SOON"] += 1
    keys = ["N", "ACTIVE", "MAINTENANCE", "INACTIVE", "RETIRED", "C_OK", "C_BAD", "W_EXP", "W_SOON", "W_NA"]
    by, tot = {}, dict.fromkeys(keys, 0)
    for a in assets:
        add(by.setdefault(a["CAT"], dict.fromkeys(keys, 0)), a)
        add(tot, a)

    def line(label, g):
        return [label if c["col"] == "CAT" else (g["ACTIVE"] / g["N"] if g["N"] else None) if c["col"] == "ACT_PCT" else g[c["col"]]
                for c in SUMMARY_COLS]
    return [line("TOTAL", tot)] + [line(k, by[k]) for k in sorted(by, key=lambda k: (-by[k]["N"], k))], tot


def _exceptions(assets):
    out = []
    for a in assets:
        why = []
        if a["_s"] == "maintenance":
            why.append(EXC_TYPES[0])
        if a["_s"] == "inactive":
            why.append(EXC_TYPES[1])
        if a["_c"] in BAD_COND and a["_s"] != "retired":
            why.append(EXC_TYPES[2])
        if a["WDAYS"] is not None and a["_s"] not in ("retired",):
            if a["WDAYS"] < 0 and a["_s"] == "active":
                why.append(EXC_TYPES[3])
            elif 0 <= a["WDAYS"] <= WARN_DAYS:
                why.append(EXC_TYPES[4])
        for w in why:
            out.append(dict(a, EXC=w))
    out.sort(key=lambda a: (EXC_TYPES.index(a["EXC"]), a["CAT"], a["TAG"]))
    return out


def build():
    """{sheet key: rows in the spec's column order}, tiles, the snapshot's time - from the newest good pull (cached per snapshot)."""
    snap, err = _latest()
    if not snap:
        raise HTTPException(503, "The IT asset data has not been pulled yet%s." % ((" (last pull failed: %s)" % err) if err else ""))
    hit = _CACHE.get("built")
    if hit and hit[0] == snap["id"]:
        return hit[1]
    today = (datetime.datetime.utcnow() + IST).date()
    assets = sorted((_safe(_asset(a, today)) for a in (snap["rows"] or [])), key=lambda a: (a["CAT"], a["TAG"]))
    summ, tot = _summary(assets)
    exc = _exceptions(assets)
    rows = {"SUMMARY": summ,
            "DETAIL": [[n if c["col"] == "SNO" else a[c["col"]] for c in DETAIL_COLS] for n, a in enumerate(assets, 1)],
            "EXCEPTIONS": [[n if c["col"] == "SNO" else a[c["col"]] for c in EXC_COLS] for n, a in enumerate(exc, 1)]}
    di = {c["col"]: i for i, c in enumerate(DETAIL_COLS)}
    ei = {c["col"]: i for i, c in enumerate(EXC_COLS)}
    n_exc = {t: sum(1 for a in exc if a["EXC"] == t) for t in EXC_TYPES}

    def f(sheet, col, vals):
        return {"sheet": sheet, "f": {str(col): vals}}
    tiles = [
        dict(label="TOTAL ASSETS", value=tot["N"], sheet="DETAIL"),
        dict(label="ACTIVE", value=tot["ACTIVE"], sub="%.1f%%" % (100.0 * tot["ACTIVE"] / tot["N"]) if tot["N"] else "", tone="good",
             **f("DETAIL", di["STATUS"], ["ACTIVE"])),
        dict(label="UNDER MAINTENANCE", value=tot["MAINTENANCE"], tone="warn", **f("DETAIL", di["STATUS"], ["MAINTENANCE"])),
        dict(label="INACTIVE", value=tot["INACTIVE"], tone="warn", **f("DETAIL", di["STATUS"], ["INACTIVE"])),
        dict(label="POOR / DAMAGED", value=tot["C_BAD"], tone="bad", **f("EXCEPTIONS", ei["EXC"], [EXC_TYPES[2]])),
        dict(label="WARRANTY ENDS IN %d DAYS" % WARN_DAYS, value=n_exc[EXC_TYPES[4]], tone="warn", **f("EXCEPTIONS", ei["EXC"], [EXC_TYPES[4]])),
        dict(label="WARRANTY EXPIRED (ACTIVE)", value=n_exc[EXC_TYPES[3]], tone="bad", **f("EXCEPTIONS", ei["EXC"], [EXC_TYPES[3]])),
        dict(label="RETIRED", value=tot["RETIRED"], **f("DETAIL", di["STATUS"], ["RETIRED"])),
    ]
    when = snap["pulled_at"] + IST if snap["pulled_at"].tzinfo is None else snap["pulled_at"].astimezone(datetime.timezone(IST))
    out = (rows, tiles, when.strftime("%d-%b-%Y %H:%M"), snap["locations"], err)
    _CACHE["built"] = (snap["id"], out)
    return out


class InfraPack(Pack):
    """The report on the Retail Ops report page; rows worked out here from the newest pull (no Snowflake read)."""

    def __init__(self):
        super().__init__("itinfra", "/api/v1/it-infra", "/it-infra", SPEC, {"": "IT INFRA REPORT"}, [], "IT Infra",
                         tree="IT_ADMIN", new_folders=True)

    def _levels(self, s):
        return False

    def _meta(self, uid, d=None):
        rows, tiles, when, locs, err = build()
        note = "Head office (%s) IT assets from the IT Asset Management portal, pulled %s IST." % (locs, when)
        if err:
            note += " The latest pull failed (%s); this is the last good one." % err
        return {"title": "%s — %s" % (TITLE, when[:11]), "td": when[:11], "note": note}, when

    def _data(self, s, key, ctx, d=None):
        return build()[0][key]

    def _extra(self, ctx, d):
        return {"tiles": build()[1]}

    def seed(self, cur):
        super().seed(cur)
        _link_retail_ops(cur)


def _link_retail_ops(cur):
    """The same sheet links in Retail Operations > FUNCTION > IT (the folder made by ro_layout.py), when that folder exists."""
    cur.execute("select f.id from nav.folder f join nav.folder p on p.id = f.parent_id"
                " where f.tree = 'dept:RETAIL_OPS' and f.section = 'reports' and lower(f.name) = 'it' and lower(p.name) = 'function'"
                " and not f.is_archived and not p.is_archived order by f.created_at limit 1")
    f = cur.fetchone()
    if not f:
        return
    for n, s in enumerate(SPEC["sheets"]):
        cur.execute("select id from rpt.report where code = %s", ("itinfra-" + s["key"].lower(),))
        r = cur.fetchone()
        if r:
            cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], r["id"]))
            if not cur.fetchone():
                cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,%s)", (f["id"], r["id"], 500 + n))


PACK = InfraPack()
router = APIRouter()
router.routes.extend(PACK.router.routes)


def seed(cur):
    PACK.seed(cur)
