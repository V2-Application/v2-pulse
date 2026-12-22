"""BD > MASTER: SD REPORT (/bd-sd-report) and SD AREA MISMATCH GAP (/bd-sd-area-gap), TERRITORY / ZONE / REGION / STORE wise, 22-Dec-2026.

User (BD manager's ask): the SD report territory > zone > region > store wise, people's names instead of T1-Z1 codes, a filter on each
column, and a UPC / OPENED / CANCELLED filter over the whole page.

  Data     PULSE.V_BD_SD_REPORT_SITE (one row per site, the source of the SD REPORT dashboards) + PULSE.V_ORG_STORE_HIERARCHY (heads).
           Read once; the wise sheets are added up here, so every tab has the same total. No new Snowflake object.
  Gap      PULSE.V_BD_SD_AREA_GAP, one row per mismatch (MOU AREA / FINAL AREA): sites are counted once, and the sq ft are added up
           without their sign (as V_BD_SD_AREA_GAP_SUMMARY), so a plus and a minus do not cancel out.
  REGION   the store master has no region yet (blank for every store): the cluster and its head are shown under REGION.
  Mapping  a site that is not in the store master (upcoming / cancelled) is "Not mapped", never dropped.
  Type     ?type=UPC,OPENED,CANCELLED on every read and export (buttons: bdsd/type.js); none = all.
  Scope    head office: all sites; a store-scoped login: its own stores, on every sheet, totals included."""
import contextvars
import time

from fastapi import APIRouter, Depends, HTTPException

from . import sopchk

TYPES = {"UPC": "UPC", "OPENED": "OPENED", "CANCELLED": "CANCELLED SITES"}
NOT_MAPPED = "Not mapped"
_types = contextvars.ContextVar("bdsd_types", default=())

_SQL = """select r.*, h.TERRITORY_CODE T_CD, h.TERRITORY_EMP_NAME T_NM, h.ZONE_CODE Z_CD, h.ZONE_EMP_NAME Z_NM,
       h.CLUSTER_CODE C_CD, h.CLUSTER_EMP_NAME C_NM
from V2RETAIL.PULSE.%s r
left join V2RETAIL.PULSE.V_ORG_STORE_HIERARCHY h on h.STORE_CODE = r.SITE_CODE
order by %s"""

PLACE = [("TERRITORY", "T"), ("ZONE", "Z"), ("REGION", "C")]
# the measures of the wise sheets: (heading, site rows -> value)
SUMS = [("SITES", len)] + [(n, lambda rs, c=c: _add(rs, c)) for n, c in (("MOU AREA", "MOU_AREA"), ("AFTER MEASUREMENT AREA", "AFTER_MEASUREMENT_AREA"), ("SD PAID", "TTL_SD_PAID"),
        ("SD AS PER REVISE RENT", "TTL_SD_AS_PER_REVISE_MEASUREMENT_AREA"), ("RECOVERY SD", "RECOVERY_SD_AMOUNT"))]
# STORE WISE: (heading, view column, format, added up in the totals)
STORE = [("STORE CODE", "SITE_CODE", "text", 0), ("STORE", "SITE_NAME", "text", 0), ("TYPE", "STORE_TYPE", "text", 0), ("RM NAME", "BD_MANAGER_NM", "text", 0),
         ("STATE", "STATE", "text", 0), ("PSF RENT", "PSF_RENT", "num", 0), ("MOU AREA", "MOU_AREA", "num", 1),
         ("AFTER MEASUREMENT AREA", "AFTER_MEASUREMENT_AREA", "num", 1), ("AREA DIFF", "AREA_DIFF", "num", 1), ("MOU RENT", "MOU_RENT", "num", 1),
         ("REVISE RENT", "REVISE_RENT", "num", 1), ("RENT DIFF", "RENT_DIFF", "num", 1), ("SD COUNT", "SD_COUNT", "num", 1),
         ("SD PAID", "TTL_SD_PAID", "num", 1), ("SD AS PER REVISE RENT", "TTL_SD_AS_PER_REVISE_MEASUREMENT_AREA", "num", 1),
         ("SD DIFF", "SD_DIFF", "num", 1), ("RECOVERY SD", "RECOVERY_SD_AMOUNT", "num", 1), ("MEASUREMENT STATUS", "MEASUREMENT_STATUS", "text", 0),
         ("SUPPLEMENTARY STATUS", "SUPPLEMENTARY_STATUS", "text", 0), ("MGMT SIGN", "MGMT_SIGN", "text", 0), ("DATA NOTE", "DATA_NOTE", "text", 0)]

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
        if k != "STORE":   # a row opens the next level, filtered on it
            s["click"] = {"row": {"sheet": keys[n + 1], "map": {str(i): i for i in range(n + 1)}}}
        if k in ("ZONE", "REGION"):
            s["nolink"] = True   # tabs of the page, no library link of their own
        if gap:
            s["matrix"] = "gap"   # the Gap side of the folder's grid
        sheets.append(s)
    return {"source": source + " · REGION = cluster head for now", "loaded_at": "", "sheets": sheets}


def _num(v):
    if v is None or v == "":
        return None
    v = float(v)
    return int(v) if v == int(v) else round(v, 2)


def _add(rows, col):
    xs = [_num(r[col]) for r in rows if r[col] not in (None, "")]
    return _num(sum(xs)) if xs else None


def pick_types(value):
    """"UPC,OPENED" -> the STORE_TYPE values; () = all; anything else is refused."""
    ks = [x.strip().upper() for x in (value or "").split(",") if x.strip()]
    if any(k not in TYPES for k in ks):
        raise HTTPException(422, "Bad store type filter.")
    return tuple(sorted({TYPES[k] for k in ks}))


async def _use_type(type: str = ""):   # async: runs in the request's own context, which the sheet routes then read
    _types.set(pick_types(type))


def build(key, sites, sums, store):
    """A sheet's rows, the TOTAL first, from the site rows."""
    def place(r):
        ok = r["T_CD"] and r["Z_CD"]
        return [(r[p + "_CD"] or "", r[p + "_NM"] or r[p + "_CD"] or NOT_MAPPED) if ok else ("", NOT_MAPPED) for _, p in PLACE]

    if not sites:
        return []
    if key == "STORE":
        tot = ["TOTAL", None, None] + [_add(sites, c) if add else None for _, c, _, add in store]
        return [tot] + [[p[1] for p in place(r)] + [_num(r[c]) if f == "num" else r[c] for _, c, f, _ in store] for r in sites]
    n = [p[0] for p in PLACE].index(key) + 1
    groups = {}
    for r in sites:
        groups.setdefault(tuple(place(r)[:n]), []).append(r)
    body = [[p[1] for p in g] + [fn(rs) for _, fn in sums]
            for g, rs in sorted(groups.items(), key=lambda kv: [(p[1] == NOT_MAPPED, p[1], p[0]) for p in kv[0]])]
    return [["TOTAL"] + [None] * (n - 1) + [fn(sites) for _, fn in sums]] + body


class SdPack(sopchk.Pack):
    def __init__(self, code, api, page, tag, title, view, order, sums, store, source, gap=False):
        self.sql, self.sums, self.store = _SQL % (view, order), sums, store
        self._rows = {}   # 10-minute slot -> the site rows
        super().__init__(code, api, page, _spec(title, sums, store, source, gap), {"": "BD/MASTER"}, [], tag, tree="custom:bd", owner="BD")

    def _sites(self, uid):
        slot = int(time.time() // sopchk.META_SECONDS)
        hit = self._rows.get(slot)
        if hit is None:
            names, raw = self._run("meta", self.sql, {}, ["sites", slot], 5000, uid)
            hit = [dict(zip(names, r)) for r in raw]
            for r in hit:
                if "AREA_DIFF" in r:
                    r["GAP_SQFT"] = abs(r["AREA_DIFF"] or 0)
            self._rows = {slot: hit}
        return hit

    def _meta(self, uid, d=None):
        rows = self._sites(uid)
        at = (rows[0]["LAST_REFRESHED"] if rows else "") or ""
        return {}, at   # shown as "loaded": when BD last saved SD MASTER.xlsx

    def _data(self, s, key, ctx, d=None):
        rows, ts = self._sites(ctx.user_id), _types.get()
        if not ctx.scope.all and ctx.store_count:
            mine = {str(x).strip().upper() for x in (ctx.scope.sites or [])}
            rows = [r for r in rows if str(r["SITE_CODE"] or "").strip().upper() in mine]
        return build(key, [r for r in rows if not ts or r["STORE_TYPE"] in ts], self.sums, self.store)


BDSD = SdPack("bdsd", "/api/v1/bd-sd-report", "/bd-sd-report", "SD Report", "SD REPORT", "V_BD_SD_REPORT_SITE", "r.SR_NO", SUMS, STORE,
              "BD SD Master and Measurement Master, copied daily at 10 PM")
BDSG = SdPack("bdsg", "/api/v1/bd-sd-area-gap", "/bd-sd-area-gap", "SD Area Mismatch Gap", "SD AREA MISMATCH GAP", "V_BD_SD_AREA_GAP",
              "r.STORE_TYPE, r.SITE_NAME, r.GAP_TYPE", GAP_SUMS, GAP_STORE,
              "Sites where the BD SD Master area differs from the Measurement Master by 1 sq ft or more, copied daily at 10 PM", gap=True)
router = APIRouter(dependencies=[Depends(_use_type)])
router.include_router(BDSD.router)
router.include_router(BDSG.router)


def seed(cur):
    BDSD.seed(cur)
    BDSG.seed(cur)
