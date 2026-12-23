"""Territory / Zone / Cluster / Store filter shared by the Retail Ops Dashboard and every Retail Operations report (17-Dec-2026).

The page side is /theme/hier-filter.js (one component, the same lists, cascade and auto-fill everywhere); this module gives it
the stores and lets a report's server cut its rows to the pick.

Stores: the active stores (V_HR_RETAIL_ONE_LINER status ACTIVE) of V_BI_MRST_ONE_LINER at its latest AS_OF, with their zone,
cluster and state - the Retail Ops Dashboard's own store master (rodash bundle, rebuilt every few minutes in memory) - limited to the
caller's stores. Zone / cluster head names from OPSD_STORE (bundle "names").

A pick ("scope") is one string, the deepest level picked: "" (all), "T:T1", "Z:T1-Z1", "C:T1-Z1-C01" or "P:<store code>".
"""
import re

from fastapi import APIRouter, Depends, HTTPException

from ..iam.context import Ctx
from ..web import require

router = APIRouter(prefix="/api/v1/hier-filter")
VIEW = require("reports.view")

KINDS = {"T": "TERRITORY", "Z": "ZONE", "C": "CLUSTER", "P": "STORE"}
_OK = re.compile(r"^[TZCP]:[A-Za-z0-9 _./-]{1,40}$")


def _n(v):
    return " ".join(str(v or "").split()).upper()


def terr(zone):
    """T1-Z3 -> T1 (the territory is the zone code's prefix, as on the dashboard)."""
    z = _n(zone)
    return z.split("-")[0] if re.match(r"^T\d+-", z) else ""


def _all_stores():
    """{store code: {code, name, state, zone, cluster, territory}} of the active stores (every store, not yet the caller's)."""
    from . import rodash
    data = rodash._bundle_all() or {}
    act = rodash._active_set(data)
    out = {}
    for r in ((data.get("mrst") or {}).get("stores") or []):
        code, zone = _n(r.get("ST_CD")), _n(r.get("ZONE_CODE"))
        if not code or not zone or (act is not None and code not in act):
            continue
        out[code] = {"code": code, "name": _n(r.get("ST_NM")), "state": _n(r.get("STATE")), "zone": zone,
                     "cluster": _n(r.get("CLUSTER_CODE")), "territory": terr(zone)}
    return out, data


def stores(ctx: Ctx):
    """The caller's active stores (head office: all)."""
    allst, _ = _all_stores()
    if ctx.scope.all:
        return allst
    sites = {_n(s) for s in (ctx.scope.sites or [])}
    return {k: v for k, v in allst.items() if k in sites}


def parse(h):
    """A pick from a query string -> (kind letter, value) or None for all stores; 422 on anything else."""
    h = (h or "").strip()
    if not h:
        return None
    if not _OK.match(h):
        raise HTTPException(422, "Bad Territory / Zone / Cluster / Store filter.")
    return h[0], _n(h[2:])


def picked_stores(pick, st=None):
    """Store codes of a pick (None = no pick, every store)."""
    if not pick:
        return None
    if st is None:
        st, _ = _all_stores()
    k, v = pick
    f = {"T": "territory", "Z": "zone", "C": "cluster", "P": "code"}[k]
    return {c for c, a in st.items() if a[f] == v}


_RT, _RZ, _RC = re.compile(r"^T\d+$"), re.compile(r"^T\d+-Z\d+$"), re.compile(r"^T\d+-Z\d+-C\d+$")


def clean(territory="", zone="", cluster="", store=""):
    """Place values as the store master writes them; a value named another way (ZONE-1, a zonal head's name) counts as blank."""
    t, z, c = _n(territory), _n(zone), _n(cluster)
    return (t if _RT.match(t) else "", z if _RZ.match(z) else "", c if _RC.match(c) else "", _n(store))


def foreign(rows_vals):
    """Some row carries a place value that is not in the store master's form (the report names zones / clusters its own way)."""
    return any(any(_n(x) for x in vals) and not any(clean(*vals)[:3]) and not vals[3] for vals in rows_vals)


def row_in(pick, territory="", zone="", cluster="", store="", st=None):
    """Does a row with these place values belong to the pick? A row is placed by its finest value; a store code also by the store
    master (a store sheet without zone / cluster columns). None = the row cannot be placed at the pick's level."""
    if not pick:
        return True
    k, v = pick
    territory, zone, cluster, store = clean(territory, zone, cluster, store)
    if store:
        a = (st or {}).get(store)
        if k == "P":
            return store == v
        if a:
            return a[{"T": "territory", "Z": "zone", "C": "cluster"}[k]] == v
    if k == "P":
        return None
    if cluster:
        if k == "C":
            return cluster == v
        return cluster.startswith(v + "-") or (zone == v if k == "Z" and zone else False) or (territory == v if k == "T" and territory else False)
    if k == "C":
        return None
    if zone:
        return zone == v if k == "Z" else (zone.startswith(v + "-") or territory == v)
    if k == "Z":
        return None
    if territory:
        return territory == v
    return None


@router.get("")
def hier(ctx: Ctx = Depends(VIEW)):
    """The filter's lists: the caller's active stores and the zone / cluster heads."""
    st = stores(ctx)
    _, data = _all_stores()
    zn, cn = {}, {}
    for r in ((data.get("names") or {}).get("stores") or []):
        if r.get("Z") and r.get("ZN"):
            zn[_n(r["Z"])] = _n(r["ZN"])
        if r.get("C") and r.get("CN"):
            cn[_n(r["C"])] = _n(r["CN"])
    zones = {a["zone"] for a in st.values()}
    clusters = {a["cluster"] for a in st.values()}
    return {"stores": sorted(st.values(), key=lambda a: a["code"]),
            "zone_heads": {k: v for k, v in zn.items() if k in zones},
            "cluster_heads": {k: v for k, v in cn.items() if k in clusters},
            "built_at": data.get("built_at")}


# ---- library reports (React viewer): table reports (/api/v1/reports/<code>/data) and dynamic dashboards (/api/v1/bi/query)
_COLS = {"STORE": ("ST CD", "ST_CD", "ST-CD", "STCD", "STORE", "STORE CODE", "STORE_CODE", "STORE CD", "STORE_CD", "PLANT", "SITE"),
         "CLUSTER": ("CLUSTER", "CLUSTER CODE", "CLUSTER_CODE", "CL"), "ZONE": ("ZONE", "ZONE CODE", "ZONE_CODE", "ZONE_LABEL"),
         "TERRITORY": ("TERRITORY", "TERRITORY_CODE", "TERR")}


def _role(name):
    n = _n(name)
    for role, names in _COLS.items():
        if n in names:
            return role
    return None


def cut_table(cols, rows, h):
    """(rows of the pick, note) for a table of named columns: note as the sheet reports ("none" / "noplace" / "")."""
    pick = parse(h)
    if not pick:
        return rows, ""
    idx = {}
    for i, c in enumerate(cols):
        r = _role(c)
        if r and r not in idx:
            idx[r] = i
    if not idx:
        return rows, "noplace"
    st, _ = _all_stores()
    out, placed = [], False
    g = lambda r, k: r[idx[k]] if k in idx else ""   # noqa: E731
    for r in rows:
        ok = row_in(pick, g(r, "TERRITORY"), g(r, "ZONE"), g(r, "CLUSTER"), g(r, "STORE"), st)
        if ok is None:
            continue
        placed = True
        if ok:
            out.append(r)
    if not placed and rows:
        vals = [(g(r, "TERRITORY"), g(r, "ZONE"), g(r, "CLUSTER"), "") for r in rows]
        if foreign(vals) and not any(any(clean(*v)[:3]) for v in vals):   # every row names its place another way
            return rows, "nomatch"
        return [], "none"
    return out, ""


def bi_filters(d, h):
    """([Filter dicts] for a BI dataset, note): the pick on the dataset's finest place field that can hold it."""
    pick = parse(h)
    if not pick:
        return [], ""
    k, v = pick
    by = {}
    for x in d.get("dimensions") or []:
        r = _role(x.get("key", "")) or _role(x.get("label", ""))
        if r and r not in by:
            by[r] = x["key"]
    if not by:
        return [], "noplace"
    st, _ = _all_stores()
    codes = sorted(picked_stores(pick, st) or [])
    if "STORE" in by and len(codes) <= 500:   # store codes are the same everywhere; zone / cluster names differ between datasets
        return [{"dim": by["STORE"], "op": "in", "values": codes or [v if k == "P" else "-"]}], ""
    if k == "P":
        return [], "none"
    want = {"T": "TERRITORY", "Z": "ZONE", "C": "CLUSTER"}[k]
    if want in by:
        return [{"dim": by[want], "op": "in", "values": [v]}], ""
    if k == "T" and "ZONE" in by:
        return [{"dim": by["ZONE"], "op": "in", "values": sorted({a["zone"] for a in st.values() if a["territory"] == v})}], ""
    if k in ("T", "Z") and "CLUSTER" in by:
        return [{"dim": by["CLUSTER"], "op": "in", "values": sorted({st[c]["cluster"] for c in codes})}], ""
    if "STORE" in by and len(codes) <= 500:
        return [{"dim": by["STORE"], "op": "in", "values": codes}], ""
    return [], "none"
