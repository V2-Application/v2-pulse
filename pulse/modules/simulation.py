"""Simulation (/simulation): what-if tools under Libraries. Each simulator is an entry in SIMULATORS; the page lists
them and runs the live ones. Figures are computed in Snowflake through the data gateway (cache, rate limit, query
log), limited to the caller's store scope exactly like BI queries.

Store Revival: what happens to sales if the fill rate of a store's major categories is raised or lowered.
Source is the curated view PULSE.V_SIM_STORE_REVIVAL (latest SILVER.STORE_FILL_RATE snapshot + PEER_RATE, the
30-day sell-through of well-stocked store-categories in the same major category, capped at 1). Per store x
major category:
  units  = target fill rate x MBQ - stock. Mode 'raise' (default) only tops up categories below the target;
           'set' also takes stock out of categories above it. Raising is capped by RDC stock, shared pro-rata
           between the stores in the run that the RDC serves ('cap').
  extra  = units x sell-through x ASP. Raising uses PEER_RATE ('peer', conservative) or the store's own
           30-day sell-through capped at 1 ('own'); lowering always uses the store's own rate.
Rows without a peer rate (fewer than 10 well-stocked stores in the category) or without an ASP are skipped and
counted, never guessed.

Stock rebalancing: move stock from over-filled stores to short ones in the SAME major category. Source is the
curated view PULSE.V_SIM_REBALANCING (latest snapshot + store coordinates). Candidate store-categories are pulled
for the caller's scope and the chosen division/category, then matched one-to-one in Python:
  excess (donor)   = stock - keep-level, where keep-level = max(keep% x MBQ, horizon sales) so a donor keeps
                     enough for plan and its own expected sales over the horizon.
  need (receiver)  = min(MBQ, horizon sales) - stock, so a short store is filled only up to what it will sell.
  horizon          = none (MBQ only, no sales cap), 15 or 30 days (SALE_Q_L30D, halved for 15).
Pairs within a category are ordered nearest-first (or same-cluster-first, or biggest sales-gain-first), each unit
is assigned once, transfers below the minimum quantity are dropped, and stores with no coordinates are left out of
distance matching when 'skip_bad' is on."""
import io
import math
import zipfile

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ..data import gateway
from ..iam.context import Ctx
from ..web import require

router = APIRouter(prefix="/api/v1/simulation")
VIEW = require("simulation.view")
SRC = "V2RETAIL.PULSE.V_SIM_STORE_REVIVAL"
SRC_REB = "V2RETAIL.PULSE.V_SIM_REBALANCING"
SRC_STYLE = "V2RETAIL.PULSE.V_SIM_REBAL_STYLE"   # store x gen-art style: stock + 30/7-day sales (daily refresh)
SRC_IST = "V2RETAIL.PULSE.V_CO_IST_TRANSFER"     # official Inter Store Transfer plan (ist_nearest_first.py) - exact match
CACHE_SECONDS = 900
RATE_PER_HOUR = 900
MAX_ROWS = 500
REB_MAX_PULL = 40000     # candidate store-categories pulled per rebalancing run
REB_MAX_ROWS = 1000      # transfers returned to the page (totals cover all)
REB_STYLE_PULL = 120000  # style rows pulled for a variant drill-down
REB_STYLE_ROWS = 4000    # style-level transfer lines returned to the page

SIMULATORS = [
    {"key": "store-revival", "name": "Store Revival", "status": "live",
     "description": "Raise or lower the fill rate of a store's categories and see the effect on sales."},
    {"key": "rebalancing", "name": "Stock rebalancing", "status": "live",
     "description": "Move stock from over-filled stores to short ones in the same category, capped by expected sales."},
    {"key": "mbq-cover", "name": "MBQ / cover days", "status": "planned",
     "description": "Change the days of cover behind a category's MBQ."},
    {"key": "display-space", "name": "Display space", "status": "planned",
     "description": "Shift fixture space between categories."},
    {"key": "markdown", "name": "Markdown", "status": "planned",
     "description": "Price cuts on ageing stock: sell-through and margin."},
]


def _run(code: str, sql: str, binds: dict, key: list, ctx: Ctx, max_rows: int) -> list[dict]:
    try:
        res = gateway.run_sql("sim:" + code, sql, binds, key, ctx.user_id, cache_seconds=CACHE_SECONDS,
                              max_rows=max_rows, bucket="bi", limit=RATE_PER_HOUR)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e))
    names = [c.lower() for c in res["columns"]]
    return [dict(zip(names, r)) for r in res["rows"]]


def _scope(ctx: Ctx, binds: dict) -> tuple[str, list]:
    """SQL condition limiting rows to the caller's stores, and the cache-key part for it."""
    if ctx.scope.all:
        return "1=1", ["ALL"]
    sites = sorted(ctx.scope.sites or [])
    if not sites:
        return "1=0", ["NONE"]
    names = []
    for i, s in enumerate(sites):
        binds["site%d" % i] = s
        names.append("%%(site%d)s" % i)
    return "st_cd in (%s)" % ", ".join(names), sites


def _num(v):
    return float(v) if v is not None else None


@router.get("/catalog")
def catalog(ctx: Ctx = Depends(VIEW)):
    return {"data": SIMULATORS, "user": {"name": ctx.display_name, "scope": ctx.scope_label}}


@router.get("/store-revival/options")
def options(ctx: Ctx = Depends(VIEW)):
    """Pickers: stores (with zone) and division x major category, within the caller's scope."""
    binds: dict = {}
    cond, skey = _scope(ctx, binds)
    stores = _run("store-revival-stores",
                  "select st_cd, max(st_nm) st_nm, max(zone_code) zone_code, max(rdc_cd) rdc_cd, sum(sale_v_l30d) sale_v,"
                  " max(as_of_dt) as_of from %s where %s group by st_cd order by st_cd" % (SRC, cond),
                  binds, ["stores", skey], ctx, 2000)
    cats = _run("store-revival-cats",
                "select div, maj_cat, count(*) n from %s where %s group by div, maj_cat order by div, maj_cat" % (SRC, cond),
                binds, ["cats", skey], ctx, 5000)
    as_of = max((str(s["as_of"]) for s in stores if s.get("as_of")), default=None)
    return {"data": {
        "as_of": as_of,
        "stores": [{"code": s["st_cd"], "name": s["st_nm"], "zone": s["zone_code"], "rdc": s["rdc_cd"],
                    "sale_v_l30d": _num(s["sale_v"])} for s in stores],
        "zones": sorted({s["zone_code"] for s in stores if s["zone_code"]}),
        "categories": [{"div": c["div"], "maj_cat": c["maj_cat"]} for c in cats if c["maj_cat"]],
    }}


class RunIn(BaseModel):
    scope: str = Field("store", pattern="^(store|zone|all)$")
    code: str | None = Field(None, max_length=60)
    div: str | None = Field(None, max_length=60)
    maj_cat: str | None = Field(None, max_length=80)
    target: float = Field(0.85, ge=0.1, le=1.5)
    mode: str = Field("raise", pattern="^(raise|set)$")   # raise: only categories below target; set: raise and lower
    basis: str = Field("peer", pattern="^(peer|own)$")
    cap: bool = True


@router.post("/store-revival/run")
def run(body: RunIn, ctx: Ctx = Depends(VIEW)):
    if body.scope != "all" and not body.code:
        raise HTTPException(422, "Pick a store or a zone.")
    binds: dict = {"target": round(body.target, 4), "basis": body.basis, "cap": 1 if body.cap else 0,
                   "mode": body.mode}
    cond, skey = _scope(ctx, binds)
    where = [cond]
    if body.scope == "store":
        where.append("st_cd = %(code)s")
        binds["code"] = body.code
    elif body.scope == "zone":
        where.append("zone_code = %(code)s")
        binds["code"] = body.code
    if body.div:
        where.append("div = %(div)s")
        binds["div"] = body.div
    if body.maj_cat:
        where.append("maj_cat = %(maj_cat)s")
        binds["maj_cat"] = body.maj_cat

    base = (
        "with b as (select * from %s where %s),"
        " s as (select * from b where peer_rate is not null and asp is not null and mbq > 0),"
        " r as (select s.*, least(iff(stock_q > 0, sale_q_l30d / stock_q, peer_rate), 1) own_rate,"
        "       iff(%%(mode)s = 'raise', greatest(%%(target)s * mbq - stock_q, 0), %%(target)s * mbq - stock_q) delta"
        "       from s),"
        " need as (select rdc_cd, maj_cat, max(coalesce(rdc_stk_q, 0)) rdc_q, sum(greatest(delta, 0)) need_tot"
        "          from r group by rdc_cd, maj_cat),"
        " a as (select r.*, case when r.delta >= 0 then iff(%%(cap)s = 1,"
        "         r.delta * least(1, coalesce(n.rdc_q / nullif(n.need_tot, 0), 1)), r.delta) else r.delta end u"
        "       from r join need n on equal_null(n.rdc_cd, r.rdc_cd) and n.maj_cat = r.maj_cat),"
        " x as (select a.*, iff(u >= 0, iff(%%(basis)s = 'own', own_rate, peer_rate), own_rate) rate_used,"
        "       u * iff(u >= 0, iff(%%(basis)s = 'own', own_rate, peer_rate), own_rate) * asp extra from a) "
    ) % (SRC, " and ".join(where))
    key = [body.model_dump(), skey]

    tot = _run("store-revival-totals", base +
               "select (select sum(sale_v_l30d) from b) sale_base,"
               " (select count_if(peer_rate is null or asp is null) from b) skipped,"
               " (select max(as_of_dt) from b) as_of, (select count(distinct st_cd) from b) stores,"
               " coalesce(sum(extra), 0) extra, coalesce(sum(u), 0) units, coalesce(sum(abs(u) * asp), 0) stock_value,"
               " coalesce(sum(mbq), 0) mbq, coalesce(sum(least(stock_q, mbq)), 0) fill_before,"
               " coalesce(sum(least(greatest(stock_q + u, 0), mbq)), 0) fill_after,"
               " count_if(abs(u) >= 1) changed, count(*) rows_used from x",
               binds, key + ["totals"], ctx, 1)
    by_div = _run("store-revival-div", base +
                  "select div, sum(extra) extra, sum(u) units from x group by div order by 2 desc",
                  binds, key + ["div"], ctx, 100)
    rows = _run("store-revival-rows", base +
                "select st_cd, st_nm, zone_code, div, maj_cat, mbq, stock_q, u, rate_used, extra,"
                " stock_q / mbq fr_before, greatest(stock_q + u, 0) / mbq fr_after"
                " from x where abs(u) >= 1 order by abs(extra) desc limit %d" % MAX_ROWS,
                binds, key + ["rows"], ctx, MAX_ROWS)
    t = tot[0] if tot else {}
    mbq = _num(t.get("mbq")) or 0
    return {"data": {
        "inputs": body.model_dump(),
        "as_of": str(t["as_of"]) if t.get("as_of") else None,
        "totals": {"extra_sales": _num(t.get("extra")) or 0, "units": _num(t.get("units")) or 0,
                   "stock_value": _num(t.get("stock_value")) or 0, "sales_base": _num(t.get("sale_base")) or 0,
                   "fill_before": (_num(t.get("fill_before")) or 0) / mbq if mbq else None,
                   "fill_after": (_num(t.get("fill_after")) or 0) / mbq if mbq else None,
                   "changed": int(t.get("changed") or 0), "rows_used": int(t.get("rows_used") or 0),
                   "skipped": int(t.get("skipped") or 0), "stores": int(t.get("stores") or 0)},
        "by_div": [{"div": d["div"], "extra_sales": _num(d["extra"]) or 0, "units": _num(d["units"]) or 0} for d in by_div],
        "rows": [{"store": r["st_cd"], "store_name": r["st_nm"], "zone": r["zone_code"], "div": r["div"],
                  "maj_cat": r["maj_cat"], "mbq": _num(r["mbq"]), "stock": _num(r["stock_q"]), "units": _num(r["u"]),
                  "rate": _num(r["rate_used"]), "extra_sales": _num(r["extra"]),
                  "fr_before": _num(r["fr_before"]), "fr_after": _num(r["fr_after"])} for r in rows],
        "truncated": len(rows) >= MAX_ROWS,
    }}


# ----------------------------------------------------------------- Stock rebalancing

def _haversine(lat1, lon1, lat2, lon2):
    r1, r2 = math.radians(lat1), math.radians(lat2)
    dla, dlo = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    h = math.sin(dla / 2) ** 2 + math.cos(r1) * math.cos(r2) * math.sin(dlo / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


@router.get("/rebalancing/options")
def reb_options(ctx: Ctx = Depends(VIEW)):
    """Pickers for rebalancing: division x major category, zones and clusters in the caller's scope."""
    binds: dict = {}
    cond, skey = _scope(ctx, binds)
    cats = _run("reb-cats",
                "select div, maj_cat, count(*) n from %s where %s and maj_cat is not null"
                " group by div, maj_cat order by div, maj_cat" % (SRC_REB, cond),
                binds, ["cats", skey], ctx, 5000)
    geo = _run("reb-geo",
               "select distinct zone_code, cluster_code from %s where %s" % (SRC_REB, cond),
               binds, ["geo", skey], ctx, 5000)
    sts = _run("reb-stores",
               "select distinct st_cd, st_nm from %s where %s and st_cd is not null order by st_nm" % (SRC_REB, cond),
               binds, ["stores", skey], ctx, 5000)
    as_of = _run("reb-asof", "select max(as_of_dt) as_of from %s" % SRC_REB, binds, ["asof"], ctx, 1)
    return {"data": {
        "as_of": str(as_of[0]["as_of"]) if as_of and as_of[0].get("as_of") else None,
        "categories": [{"div": c["div"], "maj_cat": c["maj_cat"], "n": int(c["n"])} for c in cats],
        "zones": sorted({g["zone_code"] for g in geo if g["zone_code"]}),
        "clusters": sorted({g["cluster_code"] for g in geo if g["cluster_code"]}),
        "stores": [{"st_cd": s["st_cd"], "st_nm": s["st_nm"]} for s in sts],
    }}


class RebIn(BaseModel):
    scope: str = Field("all", pattern="^(all|zone|cluster)$")
    code: str | None = Field(None, max_length=60)
    div: str | None = Field(None, max_length=60)
    maj_cat: str | None = Field(None, max_length=80)
    donor: str | None = Field(None, max_length=20)           # show only transfers FROM this donor store
    mode: str = Field("report", pattern="^(report|whatif)$") # report = official IST plan (V_CO_IST_TRANSFER); whatif = live recompute
    keep: float = Field(1.0, ge=1.0, le=1.5)                 # donor keeps keep% of MBQ (and its own horizon sales)
    horizon: str = Field("none", pattern="^(none|h15|h30)$") # none = pure MBQ fill (matches the IST report)
    max_km: float = Field(150, ge=0, le=5000)                # 0 = no distance cap; 150 matches the IST report
    prio: str = Field("near", pattern="^(near|cluster|gain)$")
    min_q: int = Field(10, ge=1, le=5000)                    # 10 matches the IST report
    skip_bad: bool = True                                    # leave stores with no coordinates out of matching


def _reb_plan(body: RebIn, ctx: Ctx) -> dict:
    """Compute the excess->short store-to-store transfer plan at major-category level.
    Returns inputs, as_of, totals, per-category rollup and the FULL transfer list."""
    if body.scope == "all" and not body.div and not body.maj_cat:
        raise HTTPException(422, "Pick a division or a category, or narrow the scope to a zone/cluster.")
    binds: dict = {}
    cond, skey = _scope(ctx, binds)
    where = [cond, "mbq is not null"]
    if body.scope == "zone" and body.code:
        where.append("zone_code = %(code)s"); binds["code"] = body.code
    elif body.scope == "cluster" and body.code:
        where.append("cluster_code = %(code)s"); binds["code"] = body.code
    if body.div:
        where.append("div = %(div)s"); binds["div"] = body.div
    if body.maj_cat:
        where.append("maj_cat = %(maj_cat)s"); binds["maj_cat"] = body.maj_cat

    rows = _run("reb-pull",
                "select st_cd, st_nm, zone_code, cluster_code, div, maj_cat, mbq, stock_q, sale_q_l30d, asp,"
                " lat, lon, has_loc, as_of_dt from %s where %s" % (SRC_REB, " and ".join(where)),
                binds, [body.model_dump(), skey, "pull"], ctx, REB_MAX_PULL)
    if len(rows) >= REB_MAX_PULL:
        raise HTTPException(413, "Too many store-categories for one run (%d+). Pick a category or a smaller scope." % REB_MAX_PULL)

    as_of = max((str(r["as_of_dt"]) for r in rows if r.get("as_of_dt")), default=None)

    # excess / need per store-category, grouped by category
    by_cat: dict = {}
    for r in rows:
        mbq = r["mbq"] or 0.0
        stock = r["stock_q"] or 0.0
        sale = r["sale_q_l30d"] or 0.0
        if body.horizon == "none":
            keep_lvl = body.keep * mbq
            excess = int(max(stock - keep_lvl, 0))
            need = int(max(mbq - stock, 0))
        else:
            sales_h = sale if body.horizon == "h30" else sale / 2.0
            keep_lvl = max(body.keep * mbq, sales_h)
            excess = int(max(stock - keep_lvl, 0))
            need = int(max(min(mbq, sales_h) - stock, 0))
        r["_ex"], r["_nd"] = excess, need
        by_cat.setdefault(r["maj_cat"], []).append(r)

    transfers: list[dict] = []
    cat_roll: dict = {}
    tot_ex = tot_nd = tot_mv = 0
    donor_set, recv_set = set(), set()

    for cat, lst in by_cat.items():
        ex_sum = sum(x["_ex"] for x in lst)
        nd_sum = sum(x["_nd"] for x in lst)
        tot_ex += ex_sum; tot_nd += nd_sum
        cat_roll[cat] = {"ex": ex_sum, "nd": nd_sum, "mv": 0, "tr": 0}
        bad = (lambda x: body.skip_bad and not x["has_loc"])
        donors = [x for x in lst if x["_ex"] >= 1 and not bad(x)]
        recvs = [x for x in lst if x["_nd"] >= 1 and not bad(x)]
        if not donors or not recvs:
            continue
        pairs = []
        for dn in donors:
            for rc in recvs:
                if dn["st_cd"] == rc["st_cd"]:
                    continue
                same = dn["cluster_code"] == rc["cluster_code"]
                km = None
                if dn["lat"] is not None and dn["lon"] is not None and rc["lat"] is not None and rc["lon"] is not None:
                    km = _haversine(dn["lat"], dn["lon"], rc["lat"], rc["lon"])
                if body.max_km and km is not None and km > body.max_km and not (body.prio == "cluster" and same):
                    continue
                pairs.append((dn, rc, km, same))

        def sort_key(p):
            dn, rc, km, same = p
            kmv = km if km is not None else 1e9
            if body.prio == "cluster":
                return (0 if same else 1, kmv)
            if body.prio == "gain":
                return (-((rc["sale_q_l30d"] or 0) * (rc["asp"] or 0)), kmv)
            return (kmv, 0)
        pairs.sort(key=sort_key)

        left = {x["st_cd"]: x["_ex"] for x in donors}
        need = {x["st_cd"]: x["_nd"] for x in recvs}
        for dn, rc, km, same in pairs:
            q = min(left[dn["st_cd"]], need[rc["st_cd"]])
            if q < body.min_q or q < 1:
                continue
            left[dn["st_cd"]] -= q
            need[rc["st_cd"]] -= q
            tot_mv += q
            cat_roll[cat]["mv"] += q
            cat_roll[cat]["tr"] += 1
            donor_set.add(dn["st_cd"] + "|" + cat)
            recv_set.add(rc["st_cd"] + "|" + cat)
            transfers.append({"from": dn["st_cd"], "from_name": dn["st_nm"], "to": rc["st_cd"], "to_name": rc["st_nm"],
                              "maj_cat": cat, "div": dn["div"], "units": int(q),
                              "from_excess": int(dn["_ex"]), "to_need": int(rc["_nd"]),
                              "km": round(km, 1) if km is not None else None, "same_cluster": bool(same)})

    transfers.sort(key=lambda t: t["units"], reverse=True)
    by_cat_out = sorted(
        ({"maj_cat": c, "excess": v["ex"], "need": v["nd"], "moved": v["mv"], "transfers": v["tr"]}
         for c, v in cat_roll.items()),
        key=lambda c: c["moved"], reverse=True)
    return {
        "inputs": body.model_dump(),
        "as_of": as_of,
        "totals": {
            "excess": int(tot_ex), "need": int(tot_nd), "moved": int(tot_mv),
            "transfers": len(transfers),
            "covered": (tot_mv / tot_nd) if tot_nd else None,
            "donors": len(donor_set), "receivers": len(recv_set),
            "store_cats": len(rows), "categories": len(by_cat),
        },
        "by_cat": by_cat_out,
        "transfers": transfers,
    }


def _scope_pair(ctx: Ctx, binds: dict) -> tuple[str, list]:
    """Scope predicate for the pair-level IST view: keep transfers where EITHER store is in the caller's scope."""
    if ctx.scope.all:
        return "1=1", ["ALL"]
    sites = sorted(ctx.scope.sites or [])
    if not sites:
        return "1=0", ["NONE"]
    names = []
    for i, s in enumerate(sites):
        binds["ps%d" % i] = s
        names.append("%%(ps%d)s" % i)
    inlist = ", ".join(names)
    return "(from_st_cd in (%s) or to_st_cd in (%s))" % (inlist, inlist), sites


def _reb_report(body: RebIn, ctx: Ctx) -> dict:
    """Read the OFFICIAL Inter Store Transfer plan (V_CO_IST_TRANSFER) so the sim matches it row-for-row.
    Scope/div/category/distance/min filters narrow the official rows; no live re-matching."""
    binds: dict = {}
    cond, skey = _scope_pair(ctx, binds)
    where = [cond]
    if body.scope == "zone" and body.code:
        where.append("from_zone = %(code)s"); binds["code"] = body.code
    elif body.scope == "cluster" and body.code:
        where.append("from_cluster = %(code)s"); binds["code"] = body.code
    if body.div:
        where.append("div = %(div)s"); binds["div"] = body.div
    if body.maj_cat:
        where.append("maj_cat = %(maj_cat)s"); binds["maj_cat"] = body.maj_cat
    if body.max_km:
        where.append("km <= %(mk)s"); binds["mk"] = body.max_km
    if body.min_q and body.min_q > 1:
        where.append("qty >= %(mq)s"); binds["mq"] = body.min_q
    rows = _run("reb-ist",
                "select as_of_dt, from_st_cd, from_st_nm, to_st_cd, to_st_nm, div, maj_cat, qty,"
                " from_excess, to_short, km, cluster_match from %s where %s"
                % (SRC_IST, " and ".join(where)),
                binds, [body.model_dump(), skey, "ist"], ctx, REB_MAX_PULL)
    as_of = max((str(r["as_of_dt"]) for r in rows if r.get("as_of_dt")), default=None)
    transfers, cat_roll = [], {}
    tot_mv = 0
    don_ex, rec_nd = {}, {}      # dedup donor excess / receiver short per (store, cat)
    donor_set, recv_set = set(), set()
    for r in rows:
        q = int(r["qty"] or 0)
        cat = r["maj_cat"]
        tot_mv += q
        c = cat_roll.setdefault(cat, {"mv": 0, "tr": 0})
        c["mv"] += q; c["tr"] += 1
        don_ex[(r["from_st_cd"], cat)] = int(r["from_excess"] or 0)
        rec_nd[(r["to_st_cd"], cat)] = int(r["to_short"] or 0)
        donor_set.add(r["from_st_cd"]); recv_set.add(r["to_st_cd"])
        transfers.append({"from": r["from_st_cd"], "from_name": r["from_st_nm"], "to": r["to_st_cd"],
                          "to_name": r["to_st_nm"], "maj_cat": cat, "div": r["div"], "units": q,
                          "from_excess": int(r["from_excess"] or 0), "to_need": int(r["to_short"] or 0),
                          "km": round(r["km"], 1) if r["km"] is not None else None,
                          "same_cluster": (r["cluster_match"] == "SAME CLUSTER")})
    ex_by_cat, nd_by_cat = {}, {}
    for (st, cat), v in don_ex.items():
        ex_by_cat[cat] = ex_by_cat.get(cat, 0) + v
    for (st, cat), v in rec_nd.items():
        nd_by_cat[cat] = nd_by_cat.get(cat, 0) + v
    by_cat_out = sorted(
        ({"maj_cat": cat, "excess": ex_by_cat.get(cat, 0), "need": nd_by_cat.get(cat, 0),
          "moved": v["mv"], "transfers": v["tr"]} for cat, v in cat_roll.items()),
        key=lambda c: c["moved"], reverse=True)
    tot_ex = sum(ex_by_cat.values()); tot_nd = sum(nd_by_cat.values())
    transfers.sort(key=lambda t: t["units"], reverse=True)
    return {
        "inputs": body.model_dump(), "as_of": as_of,
        "totals": {"excess": tot_ex, "need": tot_nd, "moved": int(tot_mv), "transfers": len(transfers),
                   "covered": (tot_mv / tot_nd) if tot_nd else None, "donors": len(donor_set),
                   "receivers": len(recv_set), "store_cats": len(don_ex) + len(rec_nd), "categories": len(cat_roll)},
        "by_cat": by_cat_out, "transfers": transfers,
    }


def _reb_transfers(body: RebIn, ctx: Ctx) -> dict:
    """Official report plan by default; live recompute in what-if mode."""
    return _reb_plan(body, ctx) if body.mode == "whatif" else _reb_report(body, ctx)


@router.post("/rebalancing/run")
def reb_run(body: RebIn, ctx: Ctx = Depends(VIEW)):
    plan = _reb_transfers(body, ctx)
    tr = plan["transfers"]
    if body.donor:
        tr = [t for t in tr if t["from"] == body.donor]
    return {"data": {
        "inputs": plan["inputs"], "as_of": plan["as_of"], "totals": plan["totals"],
        "by_cat": plan["by_cat"], "rows": tr[:REB_MAX_ROWS], "truncated": len(tr) > REB_MAX_ROWS,
    }}


def _style_scale(horizon: str) -> float:
    """Fraction of 30-day sales used as the horizon demand signal at style level (no MBQ exists per style)."""
    return 0.5 if horizon == "h15" else 1.0


def _style_rows(stores: set, cats: set, ctx: Ctx) -> dict:
    """Pull store x gen-art-style stock + 30-day sales for the given stores/categories, caller-scoped.
    Returns {(st_cd, maj_cat): {gen_art: {"desc":.., "stock":.., "sale":..}}}."""
    if not stores or not cats:
        return {}
    binds: dict = {}
    cond, skey = _scope(ctx, binds)
    stn = []
    for i, s in enumerate(sorted(stores)):
        binds["stk%d" % i] = s
        stn.append("%%(stk%d)s" % i)
    ctn = []
    for i, c in enumerate(sorted(cats)):
        binds["ctk%d" % i] = c
        ctn.append("%%(ctk%d)s" % i)
    sql = ("select st_cd, maj_cat, gen_art_number, gen_art_desc, stock_q, sale_q_l30d"
           " from %s where %s and st_cd in (%s) and maj_cat in (%s)"
           % (SRC_STYLE, cond, ", ".join(stn), ", ".join(ctn)))
    rows = _run("reb-style", sql, binds, [skey, sorted(stores), sorted(cats), "style"], ctx, REB_STYLE_PULL)
    out: dict = {}
    for r in rows:
        key = (r["st_cd"], r["maj_cat"])
        d = out.setdefault(key, {})
        ga = r["gen_art_number"]
        stock = float(r["stock_q"] or 0.0)
        sale = float(r["sale_q_l30d"] or 0.0)
        cur = d.get(ga)
        if cur:
            cur["stock"] += stock
            cur["sale"] += sale
        else:
            d[ga] = {"desc": r["gen_art_desc"], "stock": stock, "sale": sale}
    return out


def _reb_style_split(transfers: list, horizon: str, ctx: Ctx) -> dict:
    """Split each category transfer into gen-art styles the donor can spare and the receiver needs."""
    stores, cats = set(), set()
    for t in transfers:
        stores.add(t["from"]); stores.add(t["to"]); cats.add(t["maj_cat"])
    style = _style_rows(stores, cats, ctx)
    scale = _style_scale(horizon)
    out_rows: list = []
    by_style: dict = {}
    moved = unalloc = 0
    for t in transfers:
        donor = style.get((t["from"], t["maj_cat"]), {})
        recv = style.get((t["to"], t["maj_cat"]), {})
        cand = []
        for ga, dd in donor.items():
            spare = dd["stock"] - scale * dd["sale"]      # donor keeps enough for its own horizon sales
            rr = recv.get(ga)
            if spare < 1 or not rr:
                continue
            demand = scale * rr["sale"] - rr["stock"]     # receiver sells it but is short
            cap = int(min(spare, demand))
            if cap >= 1:
                cand.append((ga, cap, dd["desc"] or rr["desc"], int(spare), int(max(demand, 0))))
        cand.sort(key=lambda c: c[1], reverse=True)
        rem = int(t["units"]); alloc = 0
        for ga, cap, desc, spare_i, demand_i in cand:
            if rem < 1:
                break
            q = min(cap, rem)
            if q < 1:
                continue
            rem -= q; alloc += q; moved += q
            out_rows.append({"from": t["from"], "from_name": t["from_name"], "to": t["to"], "to_name": t["to_name"],
                             "maj_cat": t["maj_cat"], "div": t["div"], "gen_art": ga, "gen_art_desc": desc,
                             "units": int(q), "from_excess": spare_i, "to_need": demand_i,
                             "km": t.get("km"), "same_cluster": t.get("same_cluster")})
            b = by_style.setdefault(ga, {"gen_art": ga, "desc": desc, "units": 0, "lines": 0})
            b["units"] += q; b["lines"] += 1
        unalloc += int(t["units"]) - alloc
    out_rows.sort(key=lambda r: r["units"], reverse=True)
    by_style_out = sorted(by_style.values(), key=lambda s: s["units"], reverse=True)
    return {"rows": out_rows, "by_style": by_style_out, "moved": int(moved), "unalloc": int(unalloc)}


@router.post("/rebalancing/variants")
def reb_variants(body: RebIn, ctx: Ctx = Depends(VIEW)):
    """Drill the category plan down to gen-art STYLE level: split each store-to-store transfer into the
    styles the donor overstocks (stock above its own horizon sales) and the receiver sells but is short of."""
    plan = _reb_transfers(body, ctx)
    transfers = [t for t in plan["transfers"] if t["from"] == body.donor] if body.donor else plan["transfers"]
    sp = _reb_style_split(transfers, body.horizon, ctx)
    return {"data": {
        "inputs": plan["inputs"], "as_of": plan["as_of"],
        "cat_totals": plan["totals"], "by_cat": plan["by_cat"],
        "totals": {
            "cat_moved": plan["totals"]["moved"], "style_moved": sp["moved"],
            "unallocated": sp["unalloc"], "style_lines": len(sp["rows"]), "styles": len(sp["by_style"]),
        },
        "by_style": sp["by_style"][:500],
        "rows": sp["rows"][:REB_STYLE_ROWS],
        "truncated": len(sp["rows"]) > REB_STYLE_ROWS,
    }}


# ----------------------------------------------------------------- Rebalancing: full Excel export

_XLSX_MEDIA = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_CT = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
       '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
       '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
       '<Default Extension="xml" ContentType="application/xml"/>'
       '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
       '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
       '</Types>')
_RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
         '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
         '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
         '</Relationships>')
_WB = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
       '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
       ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
       '<sheets><sheet name="Transfers" sheetId="1" r:id="rId1"/></sheets></workbook>')
_WBR = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '</Relationships>')


def _col(n: int) -> str:
    s = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _xlsx_bytes(headers: list, rows: list) -> bytes:
    def esc(v):
        return str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def is_num(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    parts = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>']
    hc = "".join('<c r="%s1" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>' % (_col(j + 1), esc(h))
                 for j, h in enumerate(headers))
    parts.append('<row r="1">%s</row>' % hc)
    for i, row in enumerate(rows, start=2):
        cells = []
        for j, v in enumerate(row):
            if v is None or v == "":
                continue
            ref = "%s%d" % (_col(j + 1), i)
            if is_num(v):
                cells.append('<c r="%s"><v>%s</v></c>' % (ref, v))
            else:
                cells.append('<c r="%s" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>' % (ref, esc(v)))
        parts.append('<row r="%d">%s</row>' % (i, "".join(cells)))
    parts.append('</sheetData></worksheet>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _CT)
        z.writestr("_rels/.rels", _RELS)
        z.writestr("xl/workbook.xml", _WB)
        z.writestr("xl/_rels/workbook.xml.rels", _WBR)
        z.writestr("xl/worksheets/sheet1.xml", "".join(parts))
    return buf.getvalue()


@router.get("/rebalancing/export")
def reb_export(ctx: Ctx = Depends(VIEW),
               scope: str = Query("all"), code: str | None = Query(None, max_length=60),
               keep: float = Query(1.0, ge=1.0, le=1.5),
               horizon: str = Query("none"),
               max_km: float = Query(150.0, ge=0, le=5000),
               prio: str = Query("near"),
               min_q: int = Query(10, ge=1, le=5000),
               skip_bad: bool = Query(True),
               level: str = Query("cat"),
               donor: str | None = Query(None, max_length=20),
               mode: str = Query("report")):
    """Full excess->short transfer plan for EVERY category in the caller's scope, as an .xlsx download.
    level 'cat' = store-to-store category transfers; 'style' = the same split to gen-art styles.
    mode 'report' = official Inter Store Transfer plan (exact); 'whatif' = live recompute."""
    if scope not in ("all", "zone", "cluster"):
        raise HTTPException(422, "Bad scope.")
    if level not in ("cat", "style"):
        raise HTTPException(422, "Bad level.")
    if mode not in ("report", "whatif"):
        raise HTTPException(422, "Bad mode.")

    if mode == "report":
        rb = RebIn(scope=scope, code=code, div=None, maj_cat=None, donor=donor, mode="report",
                   keep=keep, horizon=horizon, max_km=max_km, prio=prio, min_q=min_q, skip_bad=skip_bad)
        plan = _reb_report(rb, ctx)
        tr = [t for t in plan["transfers"] if t["from"] == donor] if donor else plan["transfers"]
        as_of = plan["as_of"] or "latest"
        if level == "style":
            sp = _reb_style_split(tr, horizon, ctx)
            srows = [[r["from"], r["from_name"], r["to"], r["to_name"], r["div"], r["maj_cat"], r["gen_art"],
                      r["gen_art_desc"], r["to_need"], r["units"], r["km"] if r["km"] is not None else "",
                      "Yes" if r["same_cluster"] else ""] for r in sp["rows"]]
            headers = ["From code", "From name", "To code", "To name", "Division", "Category",
                       "Style (gen art)", "Style desc", "Short", "Units", "Km", "Same cluster"]
            data = _xlsx_bytes(headers, srows)
            fn = "ist_styles_%s.xlsx" % as_of
        else:
            crows = [[t["from"], t["from_name"], t["to"], t["to_name"], t["div"], t["maj_cat"], t["from_excess"],
                      t["to_need"], t["units"], t["km"] if t["km"] is not None else "", "Yes" if t["same_cluster"] else ""]
                     for t in tr]
            headers = ["From code", "From name", "To code", "To name", "Division", "Category",
                       "From excess", "To short", "Units", "Km", "Same cluster"]
            data = _xlsx_bytes(headers, crows)
            fn = "ist_transfers_%s.xlsx" % as_of
        return Response(content=data, media_type=_XLSX_MEDIA,
                        headers={"Content-Disposition": 'attachment; filename="%s"' % fn})
    if horizon not in ("none", "h15", "h30"):
        raise HTTPException(422, "Bad horizon.")
    if prio not in ("near", "cluster", "gain"):
        raise HTTPException(422, "Bad priority.")
    binds: dict = {"keep": round(keep, 4), "hor": horizon}
    cond, skey = _scope(ctx, binds)
    where = [cond, "mbq is not null"]
    if scope == "zone" and code:
        where.append("zone_code = %(code)s"); binds["code"] = code
    elif scope == "cluster" and code:
        where.append("cluster_code = %(code)s"); binds["code"] = code

    sql = (
        "with base as (select st_cd, st_nm, cluster_code, div, maj_cat, mbq, stock_q, sale_q_l30d, asp, lat, lon, has_loc, as_of_dt"
        "   from %s where %s),"
        " calc as (select st_cd, st_nm, cluster_code, div, maj_cat, lat, lon, has_loc, as_of_dt,"
        "   case when %%(hor)s = 'none' then greatest(stock_q - %%(keep)s * mbq, 0)"
        "        else greatest(stock_q - greatest(%%(keep)s * mbq, iff(%%(hor)s = 'h30', coalesce(sale_q_l30d, 0), coalesce(sale_q_l30d, 0) / 2)), 0) end excess,"
        "   case when %%(hor)s = 'none' then greatest(mbq - stock_q, 0)"
        "        else greatest(least(mbq, iff(%%(hor)s = 'h30', coalesce(sale_q_l30d, 0), coalesce(sale_q_l30d, 0) / 2)) - stock_q, 0) end need"
        "   from base)"
        " select st_cd, st_nm, cluster_code, div, maj_cat, floor(excess) excess, floor(need) need, lat, lon, has_loc, as_of_dt"
        " from calc where excess >= 1 or need >= 1"
    ) % (SRC_REB, " and ".join(where))

    try:
        res = gateway.run_sql("sim:reb-export", sql, binds, [skey, scope, code, round(keep, 4), horizon, "export"],
                              ctx.user_id, cache_seconds=0, max_rows=400000, bucket="bi", limit=RATE_PER_HOUR)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e))
    names = [c.lower() for c in res["columns"]]
    rows = [dict(zip(names, r)) for r in res["rows"]]
    as_of = max((str(r["as_of_dt"]) for r in rows if r.get("as_of_dt")), default="latest")

    by_cat: dict = {}
    for r in rows:
        r["_ex"], r["_nd"] = int(r["excess"] or 0), int(r["need"] or 0)
        by_cat.setdefault(r["maj_cat"], []).append(r)

    out: list = []
    tr_dicts: list = []
    for cat, lst in by_cat.items():
        bad = (lambda x: skip_bad and not x["has_loc"])
        donors = [x for x in lst if x["_ex"] >= 1 and not bad(x)]
        recvs = [x for x in lst if x["_nd"] >= 1 and not bad(x)]
        if not donors or not recvs:
            continue
        pairs = []
        for dn in donors:
            for rc in recvs:
                if dn["st_cd"] == rc["st_cd"]:
                    continue
                same = dn["cluster_code"] == rc["cluster_code"]
                km = None
                if dn["lat"] is not None and dn["lon"] is not None and rc["lat"] is not None and rc["lon"] is not None:
                    km = _haversine(dn["lat"], dn["lon"], rc["lat"], rc["lon"])
                if max_km and km is not None and km > max_km and not (prio == "cluster" and same):
                    continue
                pairs.append((dn, rc, km, same))

        def sort_key(p):
            dn, rc, km, same = p
            kmv = km if km is not None else 1e9
            if prio == "cluster":
                return (0 if same else 1, kmv)
            if prio == "gain":
                return (-((rc["sale_q_l30d"] if "sale_q_l30d" in rc else 0) or 0), kmv)
            return (kmv, 0)
        pairs.sort(key=sort_key)

        left = {x["st_cd"]: x["_ex"] for x in donors}
        need = {x["st_cd"]: x["_nd"] for x in recvs}
        for dn, rc, km, same in pairs:
            q = min(left[dn["st_cd"]], need[rc["st_cd"]])
            if q < min_q or q < 1:
                continue
            left[dn["st_cd"]] -= q
            need[rc["st_cd"]] -= q
            out.append([dn["st_cd"], dn["st_nm"], rc["st_cd"], rc["st_nm"], dn["div"], cat, int(q),
                        round(km, 1) if km is not None else "", "Yes" if same else ""])
            if level == "style":
                tr_dicts.append({"from": dn["st_cd"], "from_name": dn["st_nm"], "to": rc["st_cd"],
                                 "to_name": rc["st_nm"], "div": dn["div"], "maj_cat": cat, "units": int(q),
                                 "km": round(km, 1) if km is not None else None, "same_cluster": bool(same)})

    if donor:
        out = [r for r in out if r[0] == donor]
        tr_dicts = [t for t in tr_dicts if t["from"] == donor]

    if level == "style":
        sp = _reb_style_split(tr_dicts, horizon, ctx)
        srows = [[r["from"], r["from_name"], r["to"], r["to_name"], r["div"], r["maj_cat"],
                  r["gen_art"], r["gen_art_desc"], r["units"],
                  r["km"] if r["km"] is not None else "", "Yes" if r["same_cluster"] else ""]
                 for r in sp["rows"]]
        headers = ["From code", "From name", "To code", "To name", "Division", "Category",
                   "Style (gen art)", "Style desc", "Units", "Km", "Same cluster"]
        data = _xlsx_bytes(headers, srows)
        fn = "rebalancing_styles_%s_%s.xlsx" % (horizon, as_of)
        return Response(content=data, media_type=_XLSX_MEDIA,
                        headers={"Content-Disposition": 'attachment; filename="%s"' % fn})

    out.sort(key=lambda row: row[6], reverse=True)
    headers = ["From code", "From name", "To code", "To name", "Division", "Category", "Units", "Km", "Same cluster"]
    data = _xlsx_bytes(headers, out)
    fn = "rebalancing_all_%s_%s.xlsx" % (horizon, as_of)
    return Response(content=data, media_type=_XLSX_MEDIA,
                    headers={"Content-Disposition": 'attachment; filename="%s"' % fn})


SRC_FRESH = "V2RETAIL.PULSE.V_SIM_REBAL_FRESHNESS"   # stock date + when PULSE.IST_BGT_INPUT was last rebuilt (IST)


@router.get("/rebalancing/freshness")
def reb_freshness(refresh: bool = Query(False), ctx: Ctx = Depends(VIEW)):
    """When the rebalancing data was last updated, for the page's Data line. Cached 60 s; refresh=1 reads it fresh."""
    import time
    key = ["fresh", time.time()] if refresh else ["fresh"]
    try:
        res = gateway.run_sql("sim:reb-fresh", f"select AS_OF_DT, UPDATED_IST from {SRC_FRESH}", {}, key, ctx.user_id,
                              cache_seconds=0 if refresh else 60, max_rows=1, bucket="bi", limit=RATE_PER_HOUR)
    except gateway.GatewayError as e:
        raise HTTPException(getattr(e, "status", 502), str(e)) from e
    cols = [str(c).upper() for c in res["columns"]]   # the gateway may return column names in lower case
    row = dict(zip(cols, res["rows"][0])) if res["rows"] else {}
    return {"data": {"as_of": row.get("AS_OF_DT"), "updated_ist": row.get("UPDATED_IST"), "checked_at": res.get("as_of")}}


REBUILD_PROC = "V2RETAIL.PULSE.SP_SIM_REBUILD_IST_INPUT"   # rebuilds PULSE.IST_BGT_INPUT now; refuses within 30 min of the last


@router.post("/rebalancing/rebuild")
def reb_rebuild(ctx: Ctx = Depends(VIEW)):
    """Refresh button: rebuild the rebalancing input table now instead of waiting for the 14:00 IST task.
    The procedure enforces the 30-minute cooldown, so repeated clicks cannot pile up rebuilds."""
    import time
    try:
        res = gateway.run_sql("sim:reb-rebuild", f"call {REBUILD_PROC}()", {}, ["rebuild", time.time()], ctx.user_id,
                              cache_seconds=0, max_rows=1, bucket="bi", limit=RATE_PER_HOUR)
    except gateway.GatewayError as e:
        raise HTTPException(getattr(e, "status", 502), str(e)) from e
    msg = str(res["rows"][0][0]) if res["rows"] else ""
    return {"data": {"rebuilt": msg.startswith("REBUILT"), "message": msg}}
