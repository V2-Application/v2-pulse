"""BD > MASTER: SD REPORT (/bd-sd-report) and SD AREA MISMATCH GAP (/bd-sd-area-gap), TERRITORY / ZONE / REGION / STORE wise, 22-Dec-2026.

User (BD manager's ask): the SD report territory > zone > region > store wise, people's names instead of T1-Z1 codes, a filter on each
column, dropdowns (store type, RM, state, SD status) over the whole page, and the columns of PULSE-FORMAT-UPDATES.xlsx.

  Data     PULSE.V_BD_SD_REPORT_SITE (one row per site, the source of the SD REPORT dashboards) + PULSE.V_ORG_STORE_HIERARCHY (heads).
           Read once; the wise sheets are added up here, so every tab has the same total. No new Snowflake object.
  Gap      PULSE.V_BD_SD_AREA_GAP, one row per mismatch (MOU AREA / FINAL AREA): sites are counted once, and the sq ft are added up
           without their sign (as V_BD_SD_AREA_GAP_SUMMARY), so a plus and a minus do not cancel out.
  Cards    the sheet list also carries the SD report's cards and charts ("summary"), under the dropdowns' picks.
  Dates    PULSE.V_BD_SD_LAST_PAYMENT (snowflake/bd-sd-report/07): without it the ageing chart says so, the rest works.
  Landlord LANDLORD WISE: vendor codes of the VENDOR CODE MASTER and the PAN INDIA RENT MASTER, names of the latter. BD gives no share per
           landlord, so SD amounts are shown only where a site has one landlord; they are never split by a guess.
  REGION   the store master has no region yet (blank for every store): the cluster and its head are shown under REGION.
  Mapping  a site that is not in the store master (upcoming / cancelled) is "Not mapped", never dropped.
  Filters  ?x={"type": ["UPC"], "rm": [...]} on every read and export (dropdowns: bdsd/filters.js); none = all. The sheet list
           carries each dropdown's values, counted under the other dropdowns' picks.
  Format   the 16 columns, their order and names are the Excel's (three are called DIFF); PSF RENT of a total = MOU RENT / MOU AREA.
  Scope    head office: all sites; a store-scoped login: its own stores, on every sheet, totals included."""
import contextvars
import datetime
import json
import re
import time

from fastapi import APIRouter, Depends, HTTPException

from . import sopchk

NOT_MAPPED = "Not mapped"
_picks = contextvars.ContextVar("bdsd_picks", default={})

_SQL = """select r.*, h.TERRITORY_CODE T_CD, h.TERRITORY_EMP_NAME T_NM, h.ZONE_CODE Z_CD, h.ZONE_EMP_NAME Z_NM,
       h.CLUSTER_CODE C_CD, h.CLUSTER_EMP_NAME C_NM
from V2RETAIL.PULSE.%s r
left join V2RETAIL.PULSE.V_ORG_STORE_HIERARCHY h on h.STORE_CODE = r.SITE_CODE
order by %s"""

PLACE = [("TERRITORY", "T"), ("ZONE", "Z"), ("REGION", "C")]
# the measures of the wise sheets: (heading, site rows -> value)
def _psf(rs):
    a, r = _add(rs, "MOU_AREA"), _add(rs, "MOU_RENT")
    return _num(r / a) if a and r is not None else None


FORMAT = [("PSF RENT", "PSF_RENT"), ("MOU AREA", "MOU_AREA"), ("AFTER MEASUREMENT AREA", "AFTER_MEASUREMENT_AREA"), ("DIFF", "AREA_DIFF"),
          ("MOU RENT", "MOU_RENT"), ("REVISE RENT", "REVISE_RENT"), ("DIFF", "RENT_DIFF"), ("SD COUNT", "SD_COUNT"), ("TTL SD PAID", "TTL_SD_PAID"),
          ("TTL SD AS PER REVISE RENT", "TTL_SD_AS_PER_REVISE_MEASUREMENT_AREA"), ("DIFF", "SD_DIFF"), ("RECOVERY SD AMOUNT", "RECOVERY_SD_AMOUNT")]
SUMS = [("SITES", len)] + [(n, _psf if c == "PSF_RENT" else (lambda rs, c=c: _add(rs, c))) for n, c in FORMAT]
# STORE WISE: (heading, view column, format, added up in the totals): the Excel's columns, then the view's other details
STORE = [("STORE TYPE", "STORE_TYPE", "text", 0), ("SITE NAME", "SITE_NAME", "text", 0), ("RM NAME", "BD_MANAGER_NM", "text", 0), ("SITE CODE", "SITE_CODE", "text", 0)]
STORE += [(n, c, "num", c != "PSF_RENT") for n, c in FORMAT]
STORE += [("STATE", "STATE", "text", 0), ("MEASUREMENT STATUS", "MEASUREMENT_STATUS", "text", 0), ("SUPPLEMENTARY STATUS", "SUPPLEMENTARY_STATUS", "text", 0),
          ("MGMT SIGN", "MGMT_SIGN", "text", 0), ("DATA NOTE", "DATA_NOTE", "text", 0), ("LAST PAID", "LAST_PAID", "date", 0)]

# the dropdowns: one spelling per RM (_full_names) / state (the cells keep BD's own text)
STATES = {"UP": "UTTAR PRADESH", "GUJRAT": "GUJARAT", "MAHARASTRA": "MAHARASHTRA", "UTTRAKHAND": "UTTARAKHAND", "MEGHALAY": "MEGHALAYA",
          "J&K": "JAMMU & KASHMIR"}


def _one(col, same=None):
    def get(r):
        v = " ".join(str(r[col] or "").split()).upper()
        return (same or {}).get(v, v) or "(blank)"
    return get


def _full_names(rows, col="BD_MANAGER_NM", to="RM_FULL"):
    """RM_FULL: the RM's name; a name of one word is the only longer name that starts with that word, where there is just one."""
    at = _one(col)
    names = {at(r) for r in rows}
    full = {n: [m for m in names if m.startswith(n + " ")] for n in names if " " not in n}
    for r in rows:
        n = at(r)
        r[to] = None if n == "(blank)" else full[n][0] if len(full.get(n, ())) == 1 else n


def _sd_status(r):
    due, paid = _num(r["TTL_SD_AS_PER_REVISE_MEASUREMENT_AREA"]), _num(r["TTL_SD_PAID"]) or 0
    if due is None:
        return "REVISED SD NOT WORKED OUT"
    return "FULLY PAID" if abs(paid - due) < 1 else "EXCESS PAID" if paid > due else "BALANCE TO PAY"


# (key, the "all" label, the plural in "2 RMs", site row -> value)
F_TYPE = ("type", "All store types", "store types", _one("STORE_TYPE"))
F_RM = ("rm", "All RMs", "RMs", _one("RM_FULL"))
F_STATE = ("state", "All states", "states", _one("STATE", STATES))
SD_FILTERS = [F_TYPE, F_RM, F_STATE, ("status", "All SD status", "SD status", _sd_status)]
AGES = [("0-30 days", 30), ("31-60 days", 60), ("61-90 days", 90), ("Over 90 days", None)]
LANDLORD = [("SITE CODE", "text"), ("SITE NAME", "text"), ("STORE TYPE", "text"), ("RM NAME", "text"), ("VENDOR CODE", "text"), ("LANDLORD NAME", "text"),
            ("LANDLORDS", "num"), ("SHARE", "text"), ("TTL SD PAID", "num"), ("TTL SD AS PER REVISE RENT", "num"), ("DIFF", "num")]
GAP_FILTERS = [F_TYPE, F_RM, F_STATE, ("gap", "All gap types", "gap types", _one("GAP_TYPE"))]

MOU, FINAL = "MOU AREA MISMATCH", "FINAL AREA MISMATCH"


def _of(rows, kind):
    return [r for r in rows if r["GAP_TYPE"] == kind]


def _sites_in(rows):
    return len({r["SITE_CODE"] for r in rows})


GAP_SUMS = [("SITES", _sites_in), ("MOU AREA MISMATCH SITES", lambda rs: _sites_in(_of(rs, MOU))),
            ("MOU AREA GAP (SQ FT)", lambda rs: _add(_of(rs, MOU), "GAP_SQFT")),
            ("FINAL AREA MISMATCH SITES", lambda rs: _sites_in(_of(rs, FINAL))),
            ("FINAL AREA GAP (SQ FT)", lambda rs: _add(_of(rs, FINAL), "GAP_SQFT")),
            ("MONTHLY RENT IMPACT", lambda rs: _add(rs, "MONTHLY_RENT_IMPACT"))]
GAP_STORE = [("STORE CODE", "SITE_CODE", "text", 0), ("STORE", "SITE_NAME", "text", 0), ("TYPE", "STORE_TYPE", "text", 0),
             ("RM NAME", "BD_MANAGER_NM", "text", 0), ("STATE", "STATE", "text", 0), ("GAP TYPE", "GAP_TYPE", "text", 0),
             ("SD MASTER AREA", "SD_MASTER_AREA", "num", 0), ("MEASUREMENT MASTER AREA", "MEASUREMENT_MASTER_AREA", "num", 0),
             ("AREA DIFF", "AREA_DIFF", "num", 0), ("GAP (SQ FT)", "GAP_SQFT", "num", 1), ("PSF RENT", "PSF_RENT", "num", 0),
             ("MONTHLY RENT IMPACT", "MONTHLY_RENT_IMPACT", "num", 1), ("MEASUREMENT SHEET", "MEASUREMENT_SHEET", "text", 0),
             ("MEASUREMENT STATUS", "MEASUREMENT_STATUS", "text", 0), ("SUPPLEMENTARY STATUS", "SUPPLEMENTARY_STATUS", "text", 0)]


def _col(n, name, fmt="text", add=False):
    return dict({"col": "C%03d" % (n + 1), "groups": [], "name": name, "fmt": fmt}, **({"sum": True, "dp": 0} if add else {}))   # whole rupees / sq ft


def _spec(title, sums, store, source, gap=False):
    keys, sheets = [p[0] for p in PLACE] + ["STORE"], []
    for n, k in enumerate(keys):
        cols = [(p[0], "text", 0) for p in PLACE[:n + 1]]
        cols += [(c[0], c[2], c[3]) for c in store] if k == "STORE" else [(c[0], "num", 1) for c in sums]
        s = {"key": k, "sheet": k + " WISE", "kind": "detail" if k == "STORE" else "one", "title": "%s - %s WISE" % (title, k), "table": "", "depth": 1,
             "store_col": None, "rows": 250, "group": "", "export": True, "sub": True, "columns": [_col(i, *c) for i, c in enumerate(cols)]}
        at = {c["name"]: c for c in reversed(s["columns"])}
        if "MOU RENT" in at:
            at["PSF RENT"].update(ratio=[at["MOU RENT"]["col"], at["MOU AREA"]["col"]], dp=2)
            at["PSF RENT"].pop("sum", None)
        if k != "STORE":   # a row opens the next level, filtered on it
            s["click"] = {"row": {"sheet": keys[n + 1], "map": {str(i): i for i in range(n + 1)}}}
        if k in ("ZONE", "REGION"):
            s["nolink"] = True   # tabs of the page, no library link of their own
        if gap:
            s["matrix"] = "gap"   # the Gap side of the folder's grid
        sheets.append(s)
    if not gap:   # a store row opens its landlords
        cols = [(p[0], "text", 0) for p in PLACE] + [(n, f, 0) for n, f in LANDLORD]
        sheets[-1]["click"] = {"row": {"sheet": "LANDLORD", "map": {str(len(PLACE)): len(PLACE) + [c[1] for c in store].index("SITE_CODE")}}}
        sheets.append({"key": "LANDLORD", "sheet": "LANDLORD WISE", "kind": "detail", "title": title + " - LANDLORD WISE", "table": "", "depth": 1, "store_col": None,
                       "rows": 400, "group": "", "export": True, "nolink": True, "nosub": True, "columns": [_col(i, *c) for i, c in enumerate(cols)]})
    return {"source": source + " · REGION = cluster head for now", "loaded_at": "", "sheets": sheets}


def _num(v):
    if v is None or v == "":
        return None
    v = float(v)
    return int(v) if v == int(v) else round(v, 2)


def _add(rows, col):
    xs = [_num(r[col]) for r in rows if r[col] not in (None, "")]
    return _num(sum(xs)) if xs else None


def pick(value):
    """The ?x= JSON -> {filter key: {values}}; anything that is not {key: [texts]} is refused."""
    if not value:
        return {}
    try:
        got = json.loads(value)
    except ValueError:
        got = None
    if not isinstance(got, dict) or len(value) > 8000 or not all(isinstance(v, list) and all(isinstance(t, str) for t in v) for v in got.values()):
        raise HTTPException(422, "Bad filter.")
    return {k: set(v) for k, v in got.items() if v}


async def _use_picks(x: str = ""):   # async: runs in the request's own context, which the sheet routes then read
    _picks.set(pick(x))


def place(r):
    ok = r["T_CD"] and r["Z_CD"]
    return [(r[p + "_CD"] or "", r[p + "_NM"] or r[p + "_CD"] or NOT_MAPPED) if ok else ("", NOT_MAPPED) for _, p in PLACE]


def summary(sites, today):
    """The cards and charts. Balance and excess only where the revised SD is worked out; cancelled sites' money to come back is apart."""
    due = [r for r in sites if r["TTL_SD_AS_PER_REVISE_MEASUREMENT_AREA"] is not None]
    bal = [(r, d) for r, d in ((r, float(r["TTL_SD_AS_PER_REVISE_MEASUREMENT_AREA"]) - float(r["TTL_SD_PAID"] or 0)) for r in due) if abs(d) >= 1]
    revised, back = _add(due, "TTL_SD_AS_PER_REVISE_MEASUREMENT_AREA") or 0, [r for r in sites if r["STORE_TYPE"] == "CANCELLED SITES" and (r["RECOVERY_SD_AMOUNT"] or 0) > 0]
    rm, status = {}, {}
    for r, d in bal:
        if d > 0:
            k = F_RM[3](r)
            rm[k] = rm.get(k, 0) + d
    for r in sites:
        status[_sd_status(r)] = status.get(_sd_status(r), 0) + 1
    owed, ages = [r for r, d in bal if d > 0], None
    if any(r.get("LAST_PAID") for r in sites):
        ages = [[n, 0] for n, _ in AGES] + [["No payment date", 0]]
        for r in owed:
            n = (today - datetime.date.fromisoformat(r["LAST_PAID"])).days if r["LAST_PAID"] else None
            ages[len(AGES) if n is None else next(i for i, (_, top) in enumerate(AGES) if top is None or n <= top)][1] += 1
    return {"sites": len(sites), "revised": [revised, len(due)], "paid": _add(sites, "TTL_SD_PAID") or 0,
            "pct": round(100 * (_add(due, "TTL_SD_PAID") or 0) / revised) if revised else None,
            "balance": [_num(sum(d for _, d in bal if d > 0)), len(owed)], "excess": [_num(-sum(d for _, d in bal if d < 0)), len(bal) - len(owed)],
            "refund": [_add(back, "RECOVERY_SD_AMOUNT") or 0, len(back)], "rm": sorted(([k, _num(v)] for k, v in rm.items()), key=lambda x: -x[1]),
            "status": [[k, status.get(k, 0)] for k in ("FULLY PAID", "BALANCE TO PAY", "EXCESS PAID", "REVISED SD NOT WORKED OUT")], "ageing": ages}


def landlords(sites, vendors, names):
    """LANDLORD WISE: a row per site and vendor code; the SD amounts only where the site has one landlord."""
    out = []
    for r in sites:
        vs = vendors.get(str(r["SITE_CODE"] or "").strip().upper()) or []
        sd = [_num(r["TTL_SD_PAID"]), _num(r["TTL_SD_AS_PER_REVISE_MEASUREMENT_AREA"]), _num(r["SD_DIFF"])]
        for v in vs or [None]:
            out.append([p[1] for p in place(r)] + [r["SITE_CODE"], r["SITE_NAME"], r["STORE_TYPE"], r["BD_MANAGER_NM"], v or "NOT IN BD VENDOR SHEETS", names.get(v),
                       len(vs) or None, "100%" if len(vs) == 1 else "NOT GIVEN BY BD"] + (sd if len(vs) == 1 else [None] * 3))
    return out


def build(key, sites, sums, store):
    """A sheet's rows, the TOTAL first, from the site rows."""

    if not sites:
        return []
    if key == "STORE":
        tot = ["TOTAL", None, None] + [_add(sites, c) if add else _psf(sites) if c == "PSF_RENT" and "MOU_RENT" in sites[0] else None for _, c, _, add in store]
        return [tot] + [[p[1] for p in place(r)] + [_num(r[c]) if f == "num" else r[c] for _, c, f, _ in store] for r in sites]
    n = [p[0] for p in PLACE].index(key) + 1
    groups = {}
    for r in sites:
        groups.setdefault(tuple(place(r)[:n]), []).append(r)
    body = [[p[1] for p in g] + [fn(rs) for _, fn in sums]
            for g, rs in sorted(groups.items(), key=lambda kv: [(p[1] == NOT_MAPPED, p[1], p[0]) for p in kv[0]])]
    return [["TOTAL"] + [None] * (n - 1) + [fn(sites) for _, fn in sums]] + body


class SdPack(sopchk.Pack):
    def __init__(self, code, api, page, tag, title, view, order, sums, store, filters, source, gap=False, folder="BD/MASTER"):
        self.filters = filters
        self.sql, self.sums, self.store = _SQL % (view, order), sums, store
        self._rows = {}   # 10-minute slot -> the site rows
        super().__init__(code, api, page, _spec(title, sums, store, source, gap), {"": folder}, [], tag, tree="custom:bd", owner="BD")

    def _sites(self, uid):
        slot = int(time.time() // sopchk.META_SECONDS)
        hit = self._rows.get(slot)
        if hit is None:
            names, raw = self._run("meta", self.sql, {}, ["sites", slot], 5000, uid)
            hit = [dict(zip(names, r)) for r in raw]
            for r in hit:
                if "AREA_DIFF" in r:
                    r["GAP_SQFT"] = abs(r["AREA_DIFF"] or 0)
            _full_names(hit)
            self._rows = {slot: hit}
        return hit

    def _meta(self, uid, d=None):
        rows = self._sites(uid)
        at = (rows[0]["LAST_REFRESHED"] if rows else "") or ""
        return {}, at   # shown as "loaded": when BD last saved SD MASTER.xlsx

    def _mine(self, ctx):
        """The site rows the login may see."""
        rows = self._sites(ctx.user_id)
        if not ctx.scope.all and ctx.store_count:
            mine = {str(x).strip().upper() for x in (ctx.scope.sites or [])}
            rows = [r for r in rows if str(r["SITE_CODE"] or "").strip().upper() in mine]
        return rows

    def _cut(self, rows, skip=None):
        """The rows under the dropdowns' picks (skip: but for that dropdown)."""
        got = _picks.get()
        if set(got) - {f[0] for f in self.filters}:
            raise HTTPException(422, "Bad filter.")
        on = [(f[3], got[f[0]]) for f in self.filters if f[0] in got and f[0] != skip]
        return [r for r in rows if all(fn(r) in vs for fn, vs in on)] if on else rows

    def _extra(self, ctx, d):
        rows, out = self._mine(ctx), []
        for k, every, many, fn in self.filters:
            n = {fn(r): 0 for r in rows}
            for r in self._cut(rows, k):
                n[fn(r)] += 1
            out.append({"key": k, "all": every, "many": many, "values": [[v, n[v]] for v in sorted(n)]})
        return {"filters": out}

    def _data(self, s, key, ctx, d=None):
        return build(key, self._cut(self._mine(ctx)), self.sums, self.store)


def _code(v):
    v = re.sub(r"\.0+$", "", str(v if v is not None else "").strip())
    return v if v.isdigit() else ""


class SdReport(SdPack):
    """The SD report: SdPack + the cards, LAST PAID and LANDLORD WISE."""
    def __init__(self, *a, **k):
        self._ll = (None, None)
        super().__init__(*a, **k)

    def _opt(self, name, sql, uid):
        """Rows of a side source; none when it cannot be read, so the report itself still opens."""
        try:
            names, raw = self._run("meta", sql, {}, [name, int(time.time() // sopchk.META_SECONDS)], 5000, uid)
            return [dict(zip(names, r)) for r in raw]
        except HTTPException:
            return []

    def _sites(self, uid):
        rows = super()._sites(uid)
        if rows and "LAST_PAID" not in rows[0]:
            paid = {r["SITE_CODE"]: str(r["LAST_PAID"])[:10] for r in self._opt("paid", "select * from V2RETAIL.PULSE.V_BD_SD_LAST_PAYMENT", uid) if r["LAST_PAID"]}
            for r in rows:
                r["LAST_PAID"] = paid.get(str(r["SITE_CODE"] or "").strip().upper()) if r["STORE_TYPE"] != "CANCELLED SITES" else None
        return rows

    def _landlords(self, uid):
        slot = int(time.time() // sopchk.META_SECONDS)
        if self._ll[0] != slot:
            by, names = {}, {}
            for r in self._opt("rent", "select ST_CD, VENDOR_CODE, LANDLORD_NAME from V2RETAIL.PULSE.V_BDM_PAN_INDIA_RENT_MASTER__RENT_MASTER", uid):
                v = _code(r["VENDOR_CODE"])
                if v:
                    by.setdefault(str(r["ST_CD"]).strip().upper(), set()).add(v)
                    names[v] = names.get(v) or r["LANDLORD_NAME"]
            for r in self._opt("vendor", "select * from V2RETAIL.PULSE.V_BDM_VENDOR_CODE_MASTER__VENDOR_CODE_MASTER", uid):
                vs = {_code(x) for c, x in r.items() if c == "VENDOR_CODE" or re.fullmatch(r"C_?\d+", c)} - {""}   # the unnamed columns: the site's further vendor codes
                if vs:
                    by.setdefault(str(r["SITE_CODE"]).strip().upper(), set()).update(vs)
            self._ll = (slot, ({k: sorted(v) for k, v in by.items()}, names))
        return self._ll[1]

    def _extra(self, ctx, d):
        return dict(super()._extra(ctx, d), summary=summary(self._cut(self._mine(ctx)), datetime.date.today()))

    def _data(self, s, key, ctx, d=None):
        if key == "LANDLORD":
            return landlords(self._cut(self._mine(ctx)), *self._landlords(ctx.user_id))
        return super()._data(s, key, ctx, d)


BDSD = SdReport("bdsd", "/api/v1/bd-sd-report", "/bd-sd-report", "SD Report", "SD REPORT", "V_BD_SD_REPORT_SITE", "r.SR_NO", SUMS, STORE, SD_FILTERS,
              "BD SD Master and Measurement Master, copied daily at 10 PM")
BDSG = SdPack("bdsg", "/api/v1/bd-sd-area-gap", "/bd-sd-area-gap", "SD Area Mismatch Gap", "SD AREA MISMATCH GAP", "V_BD_SD_AREA_GAP",
              "r.STORE_TYPE, r.SITE_NAME, r.GAP_TYPE", GAP_SUMS, GAP_STORE, GAP_FILTERS,
              "Sites where the BD SD Master area differs from the Measurement Master by 1 sq ft or more, copied daily at 10 PM", gap=True)
router = APIRouter(dependencies=[Depends(_use_picks)])
router.include_router(BDSD.router)
router.include_router(BDSG.router)


def seed(cur):
    BDSD.seed(cur)
    BDSG.seed(cur)
