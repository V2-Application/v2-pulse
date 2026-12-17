"""ZWM_PICKMRP (auto MRP store picklist) quantity engine - Python port, used by the V01 picklist (user 19-11-2026).

SAP chain: t-code ZWM_PICKMRP -> ZWM_PICK_STORE -> SUBMIT ZVAR_ART_RATIO_TEST1 (FORM GET_DATA + FORM PICK, include
ZVAR_ART_RATIO_TEST1_F01, PRD = DEV logic, read 19-11-2026) -> GT_UPLOAD8 -> ZSDC_STORE_PICKLIST1. This module ports
GET_DATA + PICK line by line: per store article it gives the pick qty to 0001 (display) the t-code would give.

Masters (live SAP, same tables the t-code joins):
  ZMC_MASTER (MATKL -> major category, ZPICK_STAT blank), ZWM_GEN_ACC_DEN (gen x colour density), ZWM_MAJ_ACC_DEN
  (major cat density + L / MIX %), ZWM_MAJ_SIZE_CON (size contribution), ZWM_MAJ_DISP (display qty x MBQ %),
  ZWM_LMASTER / ZWM_CMASTER (status L / C), ZWM_FOCUS (F / FO), ZWM_IROD (repeat-of-display 1-4),
  ZWM_IROD_MASTER, ZWM_STOCK (stat C), ZWM_DAYS (days cover, default 2), ZWM_ROL (re-order level %, default 80),
  ZPP_STPO_MAST (prepack BOM).
Stock / sales (live SAP): LQUA SDC store MSA type (= store[1:4]) + V01 in SLoc 0002, MARD 0001 (LABST <> 0),
  VBRP FP / ZFP billing of the last 7 days (yesterday = 1-day sale). Article master: Snowflake BRONZE.MARA
  (daily copy), articles missing there read live from MARA.

V01 adaptation (only difference to the t-code), compute(stock=...):
  "v01"     (default, user 19-11 "ONLY V01 STOCK COUNT"): VERME1 = V01 stock only, MSA stock ignored completely
            (also for the prepack header stock), VERME2 = 0.
  "msa_v01" VERME1 = MSA + V01, VERME2 = 0.
  "tcode"   exactly the t-code: VERME1 = MSA, VERME2 = V01 (counted, not pickable).
"""
from __future__ import annotations

import datetime as dt
import json
import threading
import time
from collections import Counter, OrderedDict, defaultdict
from decimal import Decimal, ROUND_HALF_UP, getcontext

import data
import live_stock

getcontext().prec = 40
Z = Decimal(0)
ONE = Decimal(1)
LGNUM = "SDC"
EXCL_MAJ = {"FA_CABLE_TRAY", "CO_PACKING TAPE", "CO_DC PACK ACC", "CO_CARRY_BAG-N_WVN", "CO_CARRY_BAG-PAPER",
            "CO_CASH ROLL", "NT-MIX", "MKT_GI_DUFFLE", "MKT_GI_BED SPREAD", "MKT_GI_MIXER_GN", "MKT_GI_CREAMS & LOTION"}
_CACHE: dict = {}
_CLOCK = threading.Lock()
TTL = 2 * 3600


# ---------------------------------------------------------------- ABAP arithmetic helpers
def D(v) -> Decimal:
    """CHAR / number -> number the way ABAP converts it (blank = 0, SAP trailing minus)."""
    if isinstance(v, Decimal):
        return v
    if v is None:
        return Z
    s = str(v).strip().replace(",", "")
    if not s:
        return Z
    if s.endswith("-"):
        s = "-" + s[:-1]
    try:
        return Decimal(s)
    except Exception:
        return Z


def q3(x) -> Decimal:              # assignment to QUAN 13,3 (FKIMG, LABST, VERME ...)
    return D(x).quantize(Decimal("0.001"), ROUND_HALF_UP)


def q0(x) -> Decimal:              # round( val = x dec = 0 ) / assignment to an integer field
    return D(x).quantize(ONE, ROUND_HALF_UP)


def blank(c) -> bool:              # CHAR field = ' '
    return str(c if c is not None else "").strip() == ""


class _Div:
    zero = 0

    def __call__(self, a, b):
        """ABAP: 0 / x = 0 (even x = 0); x / 0 would dump - counted and taken as 0."""
        a, b = D(a), D(b)
        if a == 0:
            return Z
        if b == 0:
            self.zero += 1
            return Z
        return a / b


def _a(m):
    return (m or "").strip().lstrip("0")


# ---------------------------------------------------------------- data loading
def _read(cfg, env, table, fields, lines):
    return live_stock._rfc_read(cfg, env, table, fields, lines)


def _in(cfg, env, table, fields, col, values, size=60, head=""):
    out, values = [], list(values)
    for i in range(0, len(values), size):
        part = values[i:i + size]
        lines = [f"{head} AND {col} IN (" if head else f"{col} IN ("]
        lines += [f"'{v}'" + ("," if k < len(part) - 1 else ")") for k, v in enumerate(part)]
        out += _read(cfg, env, table, fields, lines)
    return out


def _cached(key, fn):
    with _CLOCK:
        x = _CACHE.get(key)
        if x and time.time() - x[0] < TTL:
            return x[1]
    v = fn()
    with _CLOCK:
        _CACHE[key] = (time.time(), v)
    return v


def _mara(arts, cfg, env):
    """MATNR -> dict(mtart, matkl, pmata, color, size1, attyp). Snowflake BRONZE.MARA, missing ones live."""
    arts = sorted({a for a in arts if a})
    out = {}
    if arts:
        conn = data.connect()
        try:
            cur = conn.cursor()
            for i in range(0, len(arts), 15000):
                part = arts[i:i + 15000]
                cur.execute("SELECT MATNR, MTART, MATKL, PMATA, COLOR, SIZE1, ATTYP FROM V2RETAIL.BRONZE.MARA "
                            "WHERE MATNR IN (SELECT VALUE::STRING FROM TABLE(FLATTEN(INPUT => PARSE_JSON(%s))))",
                            (json.dumps(part),))
                for m, mt, mk, pm, co, sz, at in cur.fetchall():
                    out[_a(m)] = dict(mtart=(mt or "").strip(), matkl=(mk or "").strip(), pmata=_a(pm),
                                      color=(co or "").strip(), size1=(sz or "").strip(), attyp=(at or "").strip())
        finally:
            conn.close()
    miss = [a for a in arts if a not in out]
    if miss:
        for m, mt, mk, pm, co, sz, at in _in(cfg, env, "MARA", ["MATNR", "MTART", "MATKL", "PMATA", "COLOR", "SIZE1", "ATTYP"],
                                             "MATNR", [a.zfill(18) if a.isdigit() else a for a in miss], 80):
            out[_a(m)] = dict(mtart=mt, matkl=mk, pmata=_a(pm), color=co, size1=sz, attyp=at)
    return out


def load(cfg, env, st, step=lambda s: None, stock="live") -> dict:
    """Everything GET_DATA selects for one store.
    stock="sf" (30-11-2026): LQUA / MARD / VBRP from Snowflake closing (sf_stock.py), masters stay live SAP."""
    lgty = st[1:4]
    t0 = time.time()
    d = dict(st=st, lgty=lgty, env=env, stock_src=stock)
    today = dt.date.today()
    d1, d2 = (today - dt.timedelta(7)).strftime("%Y%m%d"), (today - dt.timedelta(1)).strftime("%Y%m%d")
    sf = None
    if stock == "sf":
        import sf_stock
        step("PICKMRP: Snowflake closing stock (LQUA / MARD / VBRP)")
        sf = sf_stock.store(st, d1, d2)
        d["sf_quants"] = sf["quants"]
    step("PICKMRP: LQUA MSA + V01 (SLoc 0002)")
    lq = defaultdict(Decimal)                      # (matnr, lgtyp) -> verme
    rows = ([(m, t, v) for _, m, t, _, v, _, _ in sf["quants"] if t in (lgty, "V01")] if sf else
            _read(cfg, env, "LQUA", ["MATNR", "LGTYP", "VERME"],
                  [f"LGNUM = '{LGNUM}' AND WERKS = '{st}' AND LGORT = '0002'",
                   f"AND ( LGTYP = '{lgty}' OR LGTYP = 'V01' )"]))
    for m, t, v in rows:
        lq[(_a(m), t)] += D(v)
    d["lqua"] = lq
    step("PICKMRP: 0001 stock (MARD)")
    mard = defaultdict(Decimal)
    rows = sf["mard"] if sf else _read(cfg, env, "MARD", ["MATNR", "LABST"], [f"WERKS = '{st}' AND LGORT = '0001' AND LABST <> 0"])
    for m, l in rows:
        mard[_a(m)] += D(l)
    d["mard"] = mard
    step("PICKMRP: 7-day sales (VBRP FP / ZFP)")
    s1, s7 = defaultdict(Decimal), defaultdict(Decimal)
    rows = sf["sales"] if sf else _read(cfg, env, "VBRP", ["MATNR", "FKIMG", "FKDAT_ANA"],
                                        [f"WERKS = '{st}' AND FKDAT_ANA BETWEEN '{d1}' AND '{d2}'",
                                         "AND ( FKART_ANA = 'FP' OR FKART_ANA = 'ZFP' )"])
    for m, q, fd in rows:
        s7[_a(m)] += D(q)
        if fd == d2:
            s1[_a(m)] += D(q)
    d.update(sale1=s1, sale7=s7, sale_from=d1, sale_to=d2)
    step("PICKMRP: store masters")

    def store_tab(t, f):
        return _read(cfg, env, t, f, [f"ZST_CD = '{st}'"])
    d["gen_den"] = {(_a(g), c.strip()): x for g, c, x in store_tab("ZWM_GEN_ACC_DEN", ["ZGEN_ARTICLE", "ZCLR", "ZDENSITY"])[::-1]}
    d["size_con"] = {(mc, sz): x for mc, sz, x in store_tab("ZWM_MAJ_SIZE_CON", ["ZMAJ_CAT_NM", "ZSIZE", "ZSIZE_CONT"])[::-1]}
    d["lmaster"] = {(_a(g), c.strip()): x for g, c, x in store_tab("ZWM_LMASTER", ["ZGEN_ARTICLE", "ZCLR", "ZSTATUS"])[::-1]}
    d["disp"] = {mc: (q, p, f) for mc, q, p, f in store_tab("ZWM_MAJ_DISP", ["ZMAJ_CAT_NM", "ZDISP_QTY", "ZMBQ_PER", "ZFLOOR"])[::-1]}
    d["focus"] = {(_a(g), c.strip()): x for g, c, x in store_tab("ZWM_FOCUS", ["ZGEN_ARTICLE", "ZCLR", "ZFOCUS"])[::-1]}
    d["irod"] = {mc: x for mc, x in store_tab("ZWM_IROD", ["ZMAJ_CAT_NM", "ZROD"])[::-1]}
    d["irod_m"] = {(mc, _a(g), c.strip()): x for mc, g, c, x in
                   store_tab("ZWM_IROD_MASTER", ["ZMAJ_CAT_NM", "ZGEN_ARTICLE", "ZCLR", "ZIROD_NR"])[::-1]}
    d["maj_den"] = {mc: (x, lp, mx) for mc, x, lp, mx in
                    store_tab("ZWM_MAJ_ACC_DEN", ["ZMAJ_CAT_NM", "ZDENSITY", "ZLART_PER", "ZMIX_PER"])[::-1]}
    d["zstock"] = [(mc, _a(g), c.strip()) for mc, g, c in store_tab("ZWM_STOCK", ["ZMAJ_CAT_NM", "ZGEN_ARTICLE", "ZCLR"])]
    d["cart_st"] = {(mc, _a(g), c.strip()): x for mc, g, c, x in
                    store_tab("ZWM_CMASTER", ["ZMAJ_CAT_NM", "ZGEN_ARTICLE", "ZCLR", "ZSTATUS"])[::-1]}
    d["cart_all"] = _cached(("cart", env), lambda: {(mc, _a(g), c.strip()): x for mc, g, c, x in _read(
        cfg, env, "ZWM_CMASTER", ["ZMAJ_CAT_NM", "ZGEN_ARTICLE", "ZCLR", "ZSTATUS"], ["ZST_CD = ' '"])[::-1]})
    days = _read(cfg, env, "ZWM_DAYS", ["DAYS_D"], [f"STORES = '{st}'"])
    d["days"] = days[0][0] if days else ""
    rol = _read(cfg, env, "ZWM_ROL", ["ZROL"], [f"ZST_CD = '{st}'"])
    d["rol_raw"] = rol[0][0] if rol else ""
    d["zmc"] = _cached(("zmc", env), lambda: {mk: dict(maj_cat=mc, seg=sg, division=dv, sub_division=sd, season=ss, pick=ps)
                                              for mk, mc, sg, dv, sd, ss, ps in _read(
        cfg, env, "ZMC_MASTER", ["MATKL", "MAJ_CAT", "SEG", "DIVISION", "SUB_DIVISION", "SEASON", "ZPICK_STAT"], [""])[::-1]})

    def stpo():
        o = defaultdict(list)
        for h, c, q in _read(cfg, env, "ZPP_STPO_MAST", ["MATNR", "IDNRK", "MENGE"], [""]):
            o[_a(h)].append((_a(c), D(q)))
        return dict(o)
    d["stpo"] = _cached(("stpo", env), stpo)
    step("PICKMRP: article master")
    arts = {m for m, _ in lq} | set(mard)
    comps = {c for h in arts if h in d["stpo"] for c, _ in d["stpo"][h]}
    d["mara"] = _mara(arts | comps, cfg, env)
    d["load_secs"] = round(time.time() - t0, 1)
    return d


# ---------------------------------------------------------------- the engine (FORM GET_DATA + FORM PICK)
def compute(d, stock="v01") -> dict:
    if stock is True or stock is False:            # old signature compute(d, v01_pickable)
        stock = "msa_v01" if stock else "tcode"
    st, lgty = d["st"], d["lgty"]
    div = _Div()
    mara, zmc = d["mara"], d["zmc"]

    def attrs(m, pick_stat=True):
        a = mara.get(m)
        if not a:
            return None
        z = zmc.get(a["matkl"])
        if z and pick_stat and not blank(z["pick"]):
            z = None                                   # left join zmc_master ... and ZPICK_STAT = ' '
        mc = z["maj_cat"] if z else ""
        pm, co = a["pmata"], a["color"]
        disp = d["disp"].get(mc, ("", "", ""))
        return dict(werks=st, matnr=m, mtart=a["mtart"], matkl=a["matkl"], pmata=pm, color=co, size1=a["size1"],
                    attyp=a["attyp"], maj_cat=mc, seg=z["seg"] if z else "", division=z["division"] if z else "",
                    season=z["season"] if z else "", zdensity=d["gen_den"].get((pm, co), ""),
                    zsize_cont=d["size_con"].get((mc, a["size1"]), ""), zstatus=d["lmaster"].get((pm, co), ""),
                    zdisp_qty=disp[0], zmbq_per=disp[1], zfloor=disp[2], zfocus=d["focus"].get((pm, co), ""),
                    zrod=d["irod"].get(mc, ""), zirod_nr=d["irod_m"].get((mc, pm, co), ""), matnr1="", menge=Z,
                    labst=Z, lgtyp="")

    # gt_final -> collect -> gt_final1: LQUA quants of MSA type + V01 (SLoc 0002), one row per article x storage type
    f1 = []
    for (m, t), v in sorted(d["lqua"].items(), key=lambda x: (x[0][1], x[0][0])):
        r = attrs(m)
        if r:
            r.update(lgtyp=t, verme=v)
            f1.append(r)
    keys0 = {(r["pmata"], r["color"]) for r in f1}
    in_f1 = {r["matnr"] for r in f1}
    for m, l in d["mard"].items():                 # 0001 stock (LABST > 0) of the same generic article x colour
        a = mara.get(m)
        if l > 0 and a and (a["pmata"], a["color"]) in keys0 and (a["pmata"] or m in in_f1):
            r = attrs(m)
            r.update(labst=l)
            f1.append(r)
    f1 = [r for r in f1 if r["mtart"] not in ("1510", "1512") and r["matkl"] != "520208001"
          and r["maj_cat"] not in EXCL_MAJ and not r["maj_cat"].startswith("MKT_")]
    # prepacks (ZPP_STPO_MAST): components of a prepack in stock get MATNR1 = prepack, MENGE = qty per pack
    stpo = d["stpo"]
    cd = [(h, c, q) for h in OrderedDict.fromkeys(r["matnr"] for r in f1) if h in stpo for c, q in stpo[h]]
    by_comp = defaultdict(list)
    for h, c, q in cd:
        by_comp[c].append((h, q))
    for r in f1:
        if r["matnr"] in by_comp:
            r["matnr1"], r["menge"] = by_comp[r["matnr"]][-1]
    have = {r["matnr"] for r in f1}
    for h, c, q in cd:
        if c not in have:
            r = attrs(c, pick_stat=False)
            if r:
                r.update(matnr1=h, menge=q)
                f1.append(r)
                have.add(c)
    first = OrderedDict()
    for r in sorted(f1, key=lambda r: r["matnr"]):
        first.setdefault(r["matnr"], r)
    fin0 = {m: r for m, r in first.items()}
    rows = [dict(r) for r in first.values() if r["attyp"] != "11"]
    mard_f1 = {r["matnr"]: r["labst"] for r in f1 if r["lgtyp"] == ""}     # rows of gt_final1 with lgtyp ' '
    msa_stk = defaultdict(Decimal)
    v01_stk = defaultdict(Decimal)
    for (m, t), v in d["lqua"].items():
        (v01_stk if t == "V01" else msa_stk)[m] += v
    # totstk: 0001 stock of the whole major category (articles 00 / 02)
    majs = {r["maj_cat"] for r in rows}
    totstk = defaultdict(Decimal)
    for m, l in d["mard"].items():
        a = mara.get(m)
        if a and a["attyp"] in ("00", "02"):
            z = zmc.get(a["matkl"])
            if z and z["maj_cat"] in majs:
                totstk[z["maj_cat"]] += l
    # ZWM_STOCK: lb1 (0001 stock of listed gen x colour, per major cat) and stat 'C'
    zs_cnt = Counter((g, c) for _, g, c in d["zstock"])
    pms = {r["pmata"] for r in rows}
    lb = defaultdict(Decimal)
    for m, l in d["mard"].items():
        a = mara.get(m)
        if a and (a["pmata"], a["color"]) in zs_cnt and a["pmata"] in pms:
            z = zmc.get(a["matkl"])
            if z:
                lb[z["maj_cat"]] += l * zs_cnt[(a["pmata"], a["color"])]
    zs_set = set(d["zstock"])
    hdr_stk = defaultdict(Decimal)                 # gt_ps1: MSA stock of the prepack
    for (m, t), v in d["lqua"].items():
        if (t == "V01") if stock == "v01" else (t != "V01"):
            hdr_stk[m] += v
    rol = D(d["rol_raw"]) / 100 if not blank(d["rol_raw"]) else Decimal("0.8")
    if len(str(rol.normalize())) > 3:              # ROL is CHAR3 in the program
        rol = rol.quantize(Decimal("0.1"), ROUND_HALF_UP)
    sa = D(d["days"]) if not blank(d["days"]) else Decimal(2)
    s1, s7 = d["sale1"], d["sale7"]

    # ---- loop 1 (per article)
    rows.sort(key=lambda r: (r["werks"], r["pmata"], r["color"], r["maj_cat"]), reverse=True)
    coll, typ = defaultdict(Decimal), defaultdict(lambda: [Z, Z])
    foc_last = None
    for r in rows:
        r["prestk"] = r["prestk1"] = Z
        if blank(r["pmata"]):
            f = d["focus"].get((r["matnr"], r["color"]))
            if f is not None:
                foc_last = f
            if foc_last is not None:               # field symbol stays assigned (as in the program)
                r["zfocus"] = foc_last
            r.update(pmata=r["matnr"], size1="A", color="NA")
        if r["matnr1"] and r["matnr1"] in hdr_stk:
            r["prestk"] = q3(hdr_stk[r["matnr1"]] * r["menge"])
            r["prestk1"] = q3(hdr_stk[r["matnr1"]])
        r["labst1"] = Z
        if r["matnr"] in mard_f1:
            r["labst1"] = max(q3(mard_f1[r["matnr"]]), Z)
            h = r["matnr1"]
            if h and h in fin0 and fin0[h]["attyp"] == "11":
                r["labst1"] = q3(r["labst1"] + mard_f1.get(h, Z) * r["menge"])
        r["verme2"] = q3(v01_stk.get(r["matnr"], Z))
        r["verme1"] = q3(msa_stk.get(r["matnr"], Z) + r["prestk"])
        if blank(r["zsize_cont"]):
            r["zsize_cont"] = "5"
        r["zdensity1"] = ""
        if blank(r["zdensity"]):
            r["zdensity1"] = d["maj_den"].get(r["maj_cat"], ("", "", ""))[0]
            r["zacc_den"] = q3(D(r["zdensity1"]) * D(r["zsize_cont"]) / 100)
        else:
            r["zacc_den"] = q3(D(r["zdensity"]) * D(r["zsize_cont"]) / 100)
        r["fkimg"] = q3(s1.get(r["matnr"], Z))
        r["fkimg1"] = q3(s7.get(r["matnr"], Z))
        r["mqty"] = q0(D(r["zdisp_qty"]) * D(r["zmbq_per"]) / 100)
        r["totstk"] = q3(totstk.get(r["maj_cat"], Z))
        r["lb1"] = q3(lb.get(r["maj_cat"], Z))
        r["stat"] = "C" if (r["maj_cat"], r["pmata"], r["color"]) in zs_set else ""
        r["mreq"] = q3(r["mqty"] - r["totstk"] + r["lb1"])
        if r["prestk1"] == 0:
            r["menge"], r["matnr1"] = Z, ""
        k3 = (r["maj_cat"], r["pmata"], r["color"])
        if k3 in d["cart_all"]:
            r["zstatus"] = d["cart_all"][k3]
        elif k3 in d["cart_st"]:
            r["zstatus"] = d["cart_st"][k3]
        if stock == "v01":                         # V01 adaptation: only V01 stock counts, MSA ignored
            r["verme1"], r["verme2"] = q3(r["verme2"] + r["prestk"]), Z
        elif stock == "msa_v01":                   # MSA + V01 both pickable
            r["verme1"], r["verme2"] = q3(r["verme1"] + r["verme2"]), Z
        k = (r["werks"], r["maj_cat"], r["pmata"], r["color"])
        coll[k] += r["zacc_den"]
        typ[k][0] += r["labst1"]
        typ[k][1] += r["fkimg1"]
    vd = defaultdict(Decimal)
    for r in rows:
        vd[(r["pmata"], r["color"])] += r["verme1"] + r["verme2"]
    rows = [r for r in rows if vd[(r["pmata"], r["color"])] != 0]

    # ---- loop 2: projected variant qty, MBQ, initial pick
    var = Counter((r["werks"], r["maj_cat"], r["pmata"], r["color"]) for r in rows)
    pick = defaultdict(Decimal)
    lp = mix = ""
    for r in rows:
        k = (r["werks"], r["maj_cat"], r["pmata"], r["color"])
        r["var"] = var[k]
        r["zacc"] = q3(coll[k])
        r["fin_van"] = Z
        den, den1 = r["zdensity"], r["zdensity1"]
        if r["size1"] == "A":
            r["fin_van"] = q3(D(den) if not blank(den) else D(den1))
        elif r["var"] <= 2:
            for dd in (den, den1):
                if not blank(dd):
                    x = div(r["zacc"], D(dd)) * 100
                    r["fin_van"] = q3(div(50 * D(dd) * r["zacc_den"], 100 * r["zacc"])) if x < 50 else r["zacc_den"]
                    break
        else:
            for dd in (den, den1):
                if not blank(dd):
                    r["fin_van"] = q3(div(D(dd) * r["zacc_den"], r["zacc"]))
                    break
        g = d["maj_den"].get(r["maj_cat"])
        if g is not None:                          # not found: last value stays (as in the program)
            lp, mix = g[1], g[2]
        if r["zstatus"] == "L":
            if blank(lp):
                lp = "100"
            r["lart"] = q3(D(lp) * r["fin_van"] / 100)
        else:
            if blank(mix):
                mix = "100"
            r["lart"] = q3(D(mix) * r["fin_van"] / 100)
        r["lp"], r["mix"] = lp, mix
        fk, fk1 = q3(r["fkimg"] * 2), q3(r["fkimg1"] * 2 / 7)
        if fk > r["lart"]:
            r["fkimg2"] = fk if fk > fk1 else fk1
        elif fk1 > r["lart"]:
            r["fkimg2"] = fk1
        else:
            r["fkimg2"] = r["lart"]
        if r["fkimg2"] < 2:
            r["fkimg2"] = Decimal(2)
        r["fill"] = q3(div(r["labst1"], r["fkimg2"]))
        r["req"] = q3(r["fkimg2"] - r["labst1"])
        r1 = q3(q0(r["req"]))
        r["ini"] = r1 if r1 < r["verme1"] else r["verme1"]
        r["cpick"] = Z
        if r["stat"] == "C":
            r["cpick"] = max(r["ini"], Z)
            r["ini"] = Z
        if r["ini"] < 0:
            r["ini"] = Z
        if not (r["fill"] < rol or r["fkimg2"] < Decimal("2.5")):
            r["ini"] = Z
        t = typ[k]
        r["type"] = "OLD" if (t[0] > 0 or t[1] > 0) else "NEW"
        r["gc7"] = q3(t[1])
        pick[k] += r["ini"]
    for r in rows:
        fo, L, old = r["zfocus"], r["zstatus"] == "L", r["type"] == "OLD"
        if fo == "FO":
            ix = ("10" if old else "9") if L else "8"
        elif fo == "F":
            ix = ("7" if old else "6") if L else "5"
        elif L:
            ix = "4" if old else "3"
        else:
            ix = "2" if old else "1"
        r["index_full"] = ix
        r["index"] = ix[:1]                        # INDEX is CHAR1 in the program: '10' -> '1'
        r["pick1"] = q3(pick[(r["werks"], r["maj_cat"], r["pmata"], r["color"])])
        for f in ("flist", "flist1", "flist11", "flist2", "flist22", "flist3", "flistx", "reqn", "f3", "flist3i",
                  "reqn3i", "flist33i", "fl3i", "f3i", "flist4i", "reqn4i", "flist44i", "fl4i", "f4i"):
            r[f] = Z

    # gt_par3: gen x colour without 0001 stock (L or NEW) where some size sits only in V01 -> no pick
    par = [r for r in rows if r["zstatus"] == "L" or r["type"] == "NEW"]
    g_l = defaultdict(Decimal)
    for r in par:
        g_l[(r["werks"], r["pmata"], r["color"])] += r["labst1"]
    par = [r for r in par if g_l[(r["werks"], r["pmata"], r["color"])] == 0]
    g_v = defaultdict(Decimal)
    for r in par:
        g_v[(r["werks"], r["pmata"], r["color"])] += r["verme1"]
    par3 = {(r["werks"], r["pmata"], r["color"]) for r in par
            if g_v[(r["werks"], r["pmata"], r["color"])] > 0 and r["verme1"] == 0 and r["verme2"] > 0}

    def by_maj(order_key):
        rows.sort(key=order_key, reverse=True)
        grp = OrderedDict()
        for r in rows:
            grp.setdefault((r["werks"], r["maj_cat"]), []).append(r)
        return grp

    def gk(r):
        return (r["werks"], r["maj_cat"], r["pmata"], r["color"])

    def pk(r):
        return (r["werks"], r["pmata"], r["color"])

    # ---- pick 1 (ROL) + pick 2 (days cover) + pick 2i (IROD > 1)
    grp = by_maj(lambda r: (r["werks"], r["maj_cat"], r["index"], r["pmata"], r["color"], r["ini"]))
    pos_gc = defaultdict(bool)                     # gen x colour already picked in this phase
    par_seen = False                               # <fs_par> stays assigned after the first hit (as in the program)
    sf, sc = defaultdict(lambda: [Z, Z]), defaultdict(Decimal)
    for (w, mc), rs in grp.items():
        m = rs[0]["mreq"]
        for r in rs:
            if m >= r["pick1"] or m >= r["pick1"] * 25 / 100:
                r["flist"] = r["ini"]
            else:
                r["flist"] = Z
            if pos_gc[gk(r)]:
                r["flist"] = r["ini"]
            hit = pk(r) in par3
            if hit:
                par_seen = True
                r["flist"] = Z
            m = q3(m - r["flist"])
            if r["zfocus"] == "FO":
                r["flist"] = r["verme1"]
            elif r["zfocus"] == "F":
                r["flist"] = r["ini"]
            r["flist"] = q3(q0(r["flist"]))
            if blank(r["zdensity1"]):
                r["zdensity1"] = d["maj_den"].get(r["maj_cat"], ("", "", ""))[0]
            if r["fkimg"] > div(r["fkimg1"], 7):
                r["flist1"] = q3(r["fkimg"] * sa - r["labst1"] - r["flist"])
            else:
                r["flist1"] = q3(div(r["fkimg1"], 7) * sa - r["labst1"] - r["flist"])
            r2 = q0(r["flist1"])
            room = r["verme1"] - r["flist"]
            r["flist11"] = q3(r2 if r2 < room else room)
            if r["flist11"] < 0:
                r["flist11"] = Z
            if par_seen:
                r["flist11"] = Z
            r["flistx"] = q3(div(r["fin_van"], D(r["zdensity"]))) if not blank(r["zdensity"]) \
                else q3(div(r["fin_van"], D(r["zdensity1"])))
            if D(r["zrod"]) > 1:
                r["flist2"] = q3(2 * D(r["zdensity1"]) * r["flistx"])
                base = r["fkimg2"] if r["fkimg2"] > r["flist2"] else r["flist2"]
                r["reqn"] = q3(base - r["labst1"] - r["flist"] - r["flist11"])
                r["flist22"] = q3(r["verme1"] - r["flist"] - r["flist11"])
                r3 = q0(r["reqn"])
                r["flist3"] = q3(r["flist22"] if r["flist22"] < r3 else r3)
                if r["stat"] == "C" or r["flist3"] < 0:
                    r["flist3"] = Z
            if r["flist"] > 0:
                pos_gc[gk(r)] = True
            sf[(w, mc)][0] += r["flist"]
            sf[(w, mc)][1] += r["flist11"]
            sc[gk(r)] += r["flist3"]
    for r in rows:
        f = sf[(r["werks"], r["maj_cat"])]
        r["rn"] = q3(r["mreq"] - (f[0] - f[1]))
        r["ip3"] = q3(sc[gk(r)])
        r["b1"], r["b2"] = f[0], f[1]

    # ---- pick 3 (f3, bottom-up within the major category) + pick 3i (IROD > 2)
    grp = by_maj(lambda r: (r["werks"], r["maj_cat"], r["index"], r["pmata"], r["color"], r["flist3"]))
    pos_gc = defaultdict(bool)
    for (w, mc), rs in grp.items():
        m, n = rs[0]["rn"], Z
        for r in rs:
            m = q3(m - n)
            r["m"] = m
            r["f3"] = r["flist3"] if (m >= r["ip3"] or m >= r["ip3"] * 25 / 100) else Z
            if pos_gc[gk(r)]:
                r["f3"] = r["flist3"]
            if pk(r) in par3:
                r["f3"] = Z
            n = r["f3"]
            if r["stat"] == "C":
                r["flist11"] = Z
            if D(r["zrod"]) > 2:
                r["flist3i"] = q3(3 * D(r["zdensity1"]) * r["flistx"])
                used = r["flist"] + r["flist11"] + r["f3"]
                base = r["fkimg2"] if r["fkimg2"] > r["flist3i"] else r["flist3i"]
                r["reqn3i"] = q3(base - r["labst1"] - used)
                r["flist33i"] = q3(r["verme1"] - used)
                r4 = q0(r["reqn3i"])
                r["fl3i"] = q3(r["flist33i"] if r["flist33i"] < r4 else r4)
                if r["stat"] == "C" or r["fl3i"] < 0:
                    r["fl3i"] = Z
            if r["f3"] > 0:
                pos_gc[gk(r)] = True
    s = defaultdict(lambda: [Z, Z, Z, Z])
    s3i = defaultdict(Decimal)
    for r in rows:
        x = s[(r["werks"], r["maj_cat"])]
        x[0] += r["flist"]
        x[1] += r["flist11"]
        x[2] += r["f3"]
        s3i[gk(r)] += r["fl3i"]
    for r in rows:
        x = s[(r["werks"], r["maj_cat"])]
        r["rn3i"] = q3(r["mreq"] - (x[0] - x[1]) - x[2])
        r["ip3i"] = q3(s3i[gk(r)])
    grp = by_maj(lambda r: (r["werks"], r["maj_cat"], r["index"], r["pmata"], r["color"], r["fl3i"]))
    for (w, mc), rs in grp.items():
        m, n = rs[0]["rn3i"], Z
        for r in rs:
            m = q3(m - n)
            r["f3i"] = r["fl3i"] if (m >= r["ip3i"] or m >= r["ip3i"] * 25 / 100) else Z
            if pk(r) in par3:
                r["f3i"] = Z
            n = r["f3i"]
            if D(r["zrod"]) > 3:
                r["flist4i"] = q3(4 * D(r["zdensity1"]) * r["flistx"])
                used = r["flist"] + r["flist11"] + r["f3"] + r["f3i"]
                base = r["fkimg2"] if r["fkimg2"] > r["flist4i"] else r["flist4i"]
                r["reqn4i"] = q3(base - r["labst1"] - used)
                r["flist44i"] = q3(r["verme1"] - used)
                r5 = q0(r["reqn4i"])
                r["fl4i"] = q3(r["flist44i"] if r["flist44i"] < r5 else r5)
                if r["stat"] == "C" or r["fl4i"] < 0:
                    r["fl4i"] = Z
    # ---- pick 4i (IROD > 3)
    s = defaultdict(lambda: [Z, Z, Z, Z])
    s4i = defaultdict(Decimal)
    for r in rows:
        x = s[(r["werks"], r["maj_cat"])]
        x[0] += r["flist"]
        x[1] += r["flist11"]
        x[2] += r["f3"]
        x[3] += r["f3i"]
        s4i[gk(r)] += r["fl4i"]
    for r in rows:
        x = s[(r["werks"], r["maj_cat"])]
        r["rn4i"] = q3(r["mreq"] - (x[0] - x[1]) - x[2] - x[3])
        r["ip4i"] = q3(s4i[gk(r)])
    grp = by_maj(lambda r: (r["werks"], r["maj_cat"], r["index"], r["pmata"], r["color"], r["fl4i"]))
    fn = []
    for (w, mc), rs in grp.items():
        m, n = rs[0]["rn4i"], Z
        for r in rs:
            m = q3(m - n)
            r["f4i"] = r["fl4i"] if (m >= r["ip4i"] or m >= r["ip4i"] * 25 / 100) else Z
            if pk(r) in par3:
                r["f4i"] = Z
            n = r["f4i"]
            fn.append(r)

    # ---- total pick, last-piece sweep (f42), prepack ratio (PPC3) and loose qty (PLQ1)
    for r in fn:
        r["flist4"] = q3(r["flist"] + r["flist11"] + r["f3"] + r["f3i"] + r["f4i"])
        r["f41"] = q3(r["verme1"] + r["verme2"] - r["flist4"])
        r["status"] = ""
        if r["flist4"] > 0:
            r["status"] = {"4": "R-L", "7": "R-L", "3": "N-L", "9": "N-L", "6": "N-L"}.get(r["index"], "MIX")
    f4 = defaultdict(Decimal)
    for r in fn:
        f4[(r["pmata"], r["color"])] += r["f41"]
    for r in fn:
        r["f4"] = f4[(r["pmata"], r["color"])]
        r["f42"] = q3(r["f41"] - r["verme2"]) if (r["f4"] == 1 and blank(r["matnr1"]) and r["verme1"] > 0) else Z
        r["flist4"] = q3(r["flist4"] + r["f42"])
        r["mrat"] = q0(div(r["flist4"], r["menge"]).quantize(Decimal("0.001"), ROUND_HALF_UP)) if not blank(r["matnr1"]) else Z
    gc = defaultdict(list)
    for r in fn:
        gc[(r["pmata"], r["color"])].append(r)
    for rs in gc.values():
        nz = [r["mrat"] for r in rs if r["mrat"] != 0]
        ratio_id = sum(1 for r in rs if r["menge"] != 0)
        for r in rs:
            r["row_id"] = sum(1 for x in rs if x["flist4"] != 0)
            r["min_id"], r["min_val"], r["ratio_id"] = (min(nz) if nz else Z), len(nz), ratio_id
            r["ppc"] = q0(r["min_id"]) if r["min_val"] >= ratio_id - 1 else Z
            r["rlq"] = q0(max(r["flist4"] - r["ppc"] * r["menge"], Z))
            r["rpp"] = q0(div(r["rlq"], r["menge"])) if r["menge"] > 0 else Z
        nz2 = [r["rpp"] for r in rs if r["rpp"] != 0]
        for r in rs:
            r["min_id2"], r["min_val2"] = (min(nz2) if nz2 else Z), len(nz2)
            r["ppc2"] = q0(r["min_id2"]) if r["min_val2"] >= r["ratio_id"] - 1 else Z
            sp = r["ppc"] + r["ppc2"]
            if not blank(r["matnr1"]) and sp > r["prestk1"]:
                sp = r["prestk1"]
            r["ppc3"] = q0(sp)
            loose = r["flist4"] - r["ppc3"] * r["menge"]
            r["plq"] = q0(loose if loose < r["verme1"] - r["prestk"] else r["verme1"] - r["prestk"])
            r["plq1"] = max(r["plq"], Z)
            r["ppf"] = q0(r["ppc3"] * r["menge"] + r["plq1"])
            if r["menge"] == 0:
                for f in ("mrat", "row_id", "min_id", "min_val", "ratio_id", "ppc", "rlq", "rpp", "min_id2", "min_val2",
                          "ppc2", "ppc3"):
                    r[f] = Z if isinstance(r[f], Decimal) else 0
    for r in fn:                                   # ZWM_PICKMRPN report col SHORT PICKLIST (23-11-2026)
        r["sp"] = max(r.get("flist4", Z) - r.get("ppf", Z), Z)
    # FORM PICK (all three boxes ticked): prepack -> MATNR1 x PPC3 packs, else article x PLQ1
    pick_out = OrderedDict()
    for r in sorted(fn, key=lambda r: (r["matnr1"] or r["matnr"]), reverse=True):
        a = r["matnr1"] or r["matnr"]
        q = r["ppc3"] if r["matnr1"] else r["plq1"]
        if q != 0 and a not in pick_out:
            pick_out[a] = dict(matnr=a, qty=q, prepack=bool(r["matnr1"]), zstatus=r["zstatus"], status=r["status"],
                               irod=r["zirod_nr"])
    need = {a: float(x["qty"]) for a, x in pick_out.items() if not x["prepack"]}
    return dict(rows=fn, pick=pick_out, need=need, zero_div=div.zero, rol=str(rol), days=str(sa),
                sale_from=d["sale_from"], sale_to=d["sale_to"], stock=stock)


def run(cfg, env, st, step=lambda s: None, stock="v01") -> dict:
    d = load(cfg, env, st, step)
    step("PICKMRP: ratio engine")
    t0 = time.time()
    res = compute(d, stock)
    res["secs"] = round(time.time() - t0, 1)
    res["load_secs"] = d["load_secs"]
    res["data"] = d                                # loaded SAP data, reused by pickmrpn (ZWM_PICKMRPN report)
    return res


DETAIL_COLS = [("matnr", "Article"), ("maj_cat", "Major category"), ("pmata", "Generic"), ("color", "Colour"),
               ("size1", "Size"), ("zstatus", "Status L/C"), ("zfocus", "Focus"), ("index_full", "Priority index"),
               ("type", "OLD/NEW"), ("labst1", "0001 stock"), ("verme1", "Pickable stock (V01)"),
               ("fkimg", "Sale yesterday"), ("fkimg1", "Sale 7 days"), ("zdensity", "Gen density"),
               ("zdensity1", "Maj density"), ("zsize_cont", "Size cont %"), ("zacc_den", "Acc density"),
               ("fin_van", "Var article display"), ("lart", "L/MIX display"), ("fkimg2", "Max var art MBQ"),
               ("fill", "Fill (0001/MBQ)"), ("ini", "Initial pick"), ("mqty", "Maj cat display qty x MBQ%"),
               ("totstk", "Maj cat 0001 stock"), ("mreq", "Maj cat requirement"), ("flist", "Pick 1 (ROL)"),
               ("flist11", "Pick 2 (days cover)"), ("f3", "Pick 2i"), ("f3i", "Pick 3i"), ("f4i", "Pick 4i"),
               ("f42", "Last piece sweep"), ("flist4", "Total pick"), ("matnr1", "Prepack"), ("ppc3", "Prepack packs"),
               ("plq1", "Loose pick (to 0001)"), ("status", "Pick status"), ("zrod", "IROD")]


# ---------------------------------------------------------------- ZWM_PICKMRPN detailed report (23-11-2026)
# Same columns / order / headers as the ALV of t-code ZWM_PICKMRPN (program ZVAR_ART_RATIO4, FORM FCAT, PRD).
# Values come from this engine (ZVAR_ART_RATIO_TEST1 logic), not from a run of ZVAR_ART_RATIO4.
SAP_REPORT_COLS = [
    ("werks", "ST CD"), ("maj_cat", "MAJ CAT NM"), ("pmata", "GEN ARTICLE"), ("color", "CLR"), ("size1", "SIZE"),
    ("matnr", "VARIANT"), ("var", "VAR COUNT"), ("attyp", "Pre stat"), ("matnr1", "PRE-PACK"), ("menge", "Pre RATIO"),
    ("prestk1", "Pre Qty"), ("prestk", "Loose Qty"), ("zstatus", "L-ART STATUS"), ("lp", "L-ART%"), ("mix", "MIX%"),
    ("zfocus", "FOCUS"), ("type", "TYPE"), ("zrod", "DOUBLE IROD STATUS"), ("lb1", "Select Art@majcat"),
    ("stat", "Status Art@majcat"), ("labst1", "0001-STK-VAR"), ("verme1", "0002-V02-STK-VAR"),
    ("verme2", "0002-V01-STK-VAR"), ("fkimg", "TD SALES"), ("fkimg1", "7 DAYS SALES"), ("gc7", "BOTTOM UP 7-DAY SALES"),
    ("zdensity1", "MAJCAT ACC DENSITY"), ("zdensity", "MANUAL MBQ"), ("zsize_cont", "BGT RATIO"),
    ("zacc_den", "BGT-VAR-DISP-Q(INI)"), ("zacc", "BGT-GENCLR-DIS-Q(INI)"), ("fin_van", "BGT-VAR-DISP-Q"),
    ("flistx", "PROJ SZ RATIO"), ("lart", "BGT-VAR-DISP-Q(L-ART)"), ("fill", "Fill Rate"), ("fkimg2", "MAX VAR ART MBQ"),
    ("req", "VAR ART REQ"), ("ini", "INITIAL PICKLIST-Q"), ("index", "INDEX"), ("zdisp_qty", "ST_MAJ_CAT_DISP-QTY"),
    ("zmbq_per", "ST_MAJ_CAT_DISP-MBQ%"), ("mqty", "ST_MAJ_CAT_MBQ"), ("totstk", "MAJCAT_0001-STK_QTY"),
    ("mreq", "ST_MAJ_CAT_REQ"), ("flist", "PICKLIST 1"), ("flist11", "PICKLIST 2"), ("f3", "PICKLIST 3"),
    ("flist4", "FINAL PICKLIST"), ("umrez", "PACK SIZE"), ("status", "PICK ART STATUS"), ("zirod_nr", "Irod Number"),
    ("cpick", "C-ART PICKLIST"), ("ratio_id", "RATIO VAR CNT"), ("row_id", "VAR-PICK CNT > 0"), ("mrat", "PACK PICK"),
    ("min_id", "MIN-1"), ("min_val", "MIN-1 CNT"), ("ppc", "PICKLIST PREPACK-1"), ("rlq", "RMN LOOSE QTY"),
    ("rpp", "RMN PACK PICK"), ("min_id2", "MIN-2"), ("min_val2", "MIN-CNT-2"), ("ppc2", "PICKLIST PREPACK-2"),
    ("ppc3", "PICKLIST PREPACK FINAL"), ("plq1", "PICKLIST LOOSE QTY"), ("ppf", "FINAL PICK"), ("sp", "SHORT PICKLIST")]
SAP_REPORT_WIDTHS = [7, 20, 12, 10, 6, 14] + [10] * (len(SAP_REPORT_COLS) - 6)
# 30-11-2026 (user): portal picklist columns after the 67 SAP columns, so the report ties to the MSA picklist / STORE SUMMARY
# "Pick pcs". Filled by msapick.add_extra_cols (MSA runs only; V01 rows keep 67 columns).
EXTRA_COLS = ["LAST PIECE SWEEP", "PORTAL TOTAL PICK", "PICKLIST QTY (MSA BINS)", "NOT IN MSA"]


def report_header(rows):
    """67 SAP headers + the portal extra headers when the rows carry them."""
    n = max((len(r) for r in rows), default=0) - len(SAP_REPORT_COLS)
    return [hh for _, hh in SAP_REPORT_COLS] + EXTRA_COLS[:max(n, 0)]


def _jv(v):
    if isinstance(v, Decimal):
        f = float(v)
        return int(f) if f == int(f) else f
    return "" if v is None else v


def pack_size(cfg, env, rows):
    """ZWM_PICKMRPN col PACK SIZE: MARM MEINH 'PAK' UMREZ, set to 1 by the program when not blank. Report rows only."""
    arts = sorted({r["matnr"] for r in rows if r.get("matnr")})
    try:
        pak = {_a(m) for m, u in _in(cfg, env, "MARM", ["MATNR", "UMREZ"], "MATNR",
                                     [a.zfill(18) if a.isdigit() else a for a in arts], 80, head="MEINH = 'PAK'")
               if D(u) != 0}
    except Exception:
        pak = None
    for r in rows:
        r["umrez"] = "" if pak is None else (1 if r["matnr"] in pak else 0)


def sap_report_rows(rows) -> list:
    """pickmrpn rows (already in ALV order: WERKS INDEX GC7 descending) -> list of lists in ZWM_PICKMRPN column order."""
    return [[_jv(r.get(k, "")) for k, _ in SAP_REPORT_COLS] for r in rows]


def build_sap_report(cfg, env, d) -> list:
    """ZWM_PICKMRPN report rows = ZVAR_ART_RATIO4 logic (pickmrpn) on the loaded data + MARM PAK pack size."""
    import pickmrpn
    rows = pickmrpn.compute(d)["rows"]
    pack_size(cfg, env, rows)
    return sap_report_rows(rows)


def write_sap_report(path, rows, notes=()):
    """Stand-alone xlsx of the ZWM_PICKMRPN report (rows = sap_report_rows output)."""
    import xlsxwriter
    wb = xlsxwriter.Workbook(path, {"constant_memory": True})
    add_sap_report_sheet(wb, rows, notes)
    wb.close()


def add_sap_report_sheet(wb, rows, notes=(), name="ZWM_PICKMRPN REPORT"):
    h = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#1F3A5F", "text_wrap": True, "valign": "top"})
    t = wb.add_format({"num_format": "@"})
    num = wb.add_format({"num_format": "#,##0.###"})
    ws = wb.add_worksheet(name)
    hdr = report_header(rows)
    for k, w in enumerate(SAP_REPORT_WIDTHS + [12] * (len(hdr) - len(SAP_REPORT_COLS))):
        ws.set_column(k, k, w)
    ws.write_row(0, 0, hdr, h)
    for i, r in enumerate(rows, 1):
        for k, v in enumerate(r):
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                ws.write_number(i, k, v, num)
            else:
                ws.write_string(i, k, str(v), t)
    ws.freeze_panes(1, 6)
    ws.autofilter(0, 0, max(len(rows), 1), len(hdr) - 1)
    if notes:
        wn = wb.add_worksheet(name[:26] + " NOTE")
        wn.set_column(0, 0, 140)
        for i, n in enumerate(notes):
            wn.write(i, 0, n)
