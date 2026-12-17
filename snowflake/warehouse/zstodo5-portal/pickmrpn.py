"""ZWM_PICKMRPN ("PICK MRP MULTIPLE") - Python port of program ZVAR_ART_RATIO4 FORM GET_DATA (PRD, read 23-11-2026).

Used for the detailed ZWM_PICKMRPN report on the V01 and MSA picklist pages, so the numbers match the SAP t-code.
Source saved in sap\\ZVAR_ART_RATIO4\\. Data = pickmrp.load() (same live SAP reads / masters); only the logic differs.

Differences to ZVAR_ART_RATIO_TEST1 (pickmrp.compute), all taken from the PRD source:
  - ZMC_MASTER joined WITHOUT the ZPICK_STAT = ' ' filter.
  - no deletes of MTART 1510/1512, MATKL 520208001/520215001, the excluded major categories or MKT_*.
  - MAJCAT_0001-STK_QTY (GT_DIS) only MARD LABST > 0.
  - prepack header stock GT_PS = MSA + V01 (TEST1 drops V01); no ZWM_CMASTER status override, no ZWM_FOCUS
    fallback for blank generic, no "PRESTK1 = 0 -> MENGE / MATNR1 cleared", no LABST1 < 0 clamp.
  - VERME2 (0002-V01) += header V01 qty x ratio, VERME1 (0002-V02) += header MSA qty x ratio (via GT_FIN0 row).
  - rows with no MSA / V01 stock are NOT dropped.
  - MAX VAR ART MBQ floor 1 (TEST1: 2).
  - no GT_PAR3 (V01-only size) zeroing; pick 2i only if ZROD = 'Y' (ZWM_IROD is empty in PRD anyway).
  - FINAL PICKLIST = PICKLIST 1 + 2 + 3 (no 3i / 4i / last-piece sweep); MRAT for every row with a ratio.
  - PPC / RLQ / RPP / PPC2 / PPC3 / PLQ / PPF / SP exactly as the SQL CASEs (no zeroing of non-prepack rows).
ABAP quirks kept: GS_PS (prepack stock) is never cleared -> stale value carries to the next article; GS_LP stale;
INDEX is CHAR1 ('10' -> '1'); integer (sy-index) fields round half-up.
"""
from __future__ import annotations

from collections import Counter, OrderedDict, defaultdict
from decimal import Decimal, ROUND_HALF_UP

from pickmrp import D, Z, q0, q3, blank, _Div


def compute(d, pak=None) -> dict:
    st, lgty = d["st"], d["lgty"]
    div = _Div()
    mara, zmc = d["mara"], d["zmc"]
    pak = pak or set()

    def attrs(m):
        a = mara.get(m)
        if not a:
            return None
        z = zmc.get(a["matkl"])                        # LEFT OUTER JOIN ZMC_MASTER ON MATKL (no ZPICK_STAT filter)
        mc = z["maj_cat"] if z else ""
        pm, co = a["pmata"], a["color"]
        disp = d["disp"].get(mc, ("", "", ""))
        return dict(werks=st, matnr=m, mtart=a["mtart"], matkl=a["matkl"], pmata=pm, color=co, size1=a["size1"],
                    attyp=a["attyp"], maj_cat=mc, zdensity=d["gen_den"].get((pm, co), ""),
                    zsize_cont=d["size_con"].get((mc, a["size1"]), ""), zstatus=d["lmaster"].get((pm, co), ""),
                    zdisp_qty=disp[0], zmbq_per=disp[1], zfocus=d["focus"].get((pm, co), ""),
                    zrod=d["irod"].get(mc, ""), zirod_nr=d["irod_m"].get((mc, pm, co), ""), matnr1="", menge=Z,
                    labst=Z, verme=Z, lgtyp="")

    # GT_FINAL (LQUA MSA + V01, SLoc 0002) collected per article x storage type, sorted WERKS LGTYP MATNR
    f1 = []
    for (m, t), v in sorted(d["lqua"].items(), key=lambda x: (x[0][1], x[0][0])):
        r = attrs(m)
        if r:
            r.update(lgtyp=t, verme=v)
            f1.append(r)
    keys0 = {(r["pmata"], r["color"]) for r in f1}
    in_f1 = {r["matnr"] for r in f1}
    for m, l in d["mard"].items():                 # NSDM_E_MARD 0001 LABST > 0 of the same generic x colour
        a = mara.get(m)
        if l > 0 and a and (a["pmata"], a["color"]) in keys0 and (a["pmata"] or m in in_f1):
            r = attrs(m)
            r.update(labst=l)
            f1.append(r)
    # prepacks: GT_CD = ZPP_STPO_MAST of articles in GT_FINAL1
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
            r = attrs(c)
            if r:
                r.update(matnr1=h, menge=q)
                f1.append(r)
                have.add(c)
    first = OrderedDict()                          # GT_FINAL = GT_FINAL1 sorted by MATNR, one row per article
    for r in sorted(f1, key=lambda r: r["matnr"]):
        first.setdefault(r["matnr"], r)
    fin0 = dict(first)                             # GT_FIN0 (before ATTYP 11 delete)
    mard_row = {}
    for r in f1:                                   # READ GT_FINAL1 ... LGTYP = ' ' -> first such row
        if r["lgtyp"] == "":
            mard_row.setdefault(r["matnr"], r)
    msa_stk, v01_stk = defaultdict(Decimal), defaultdict(Decimal)
    for (m, t), v in d["lqua"].items():
        (v01_stk if t == "V01" else msa_stk)[m] += v
    # GT_DIS / GT_SUM: 0001 stock (LABST > 0) of the major category, articles 00 / 02
    majs = {r["maj_cat"] for r in first.values()}
    totstk = defaultdict(Decimal)
    for m, l in d["mard"].items():
        a = mara.get(m)
        if l > 0 and a and a["attyp"] in ("00", "02"):
            z = zmc.get(a["matkl"])
            if z and z["maj_cat"] in majs:
                totstk[z["maj_cat"]] += l
    rows = [dict(r) for r in first.values() if r["attyp"] != "11"]
    # GT_NW / GT_STK (ZWM_STOCK listed gen x colour 0001 stock per major cat) and GT_STK121 (stat 'C')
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
    hdr_stk = defaultdict(Decimal)                 # GT_PS1: MSA + V01 stock of the prepack header
    heads = {r["matnr1"] for r in fin0.values() if r["matnr1"]}
    for (m, t), v in d["lqua"].items():
        if m in heads:
            hdr_stk[m] += v
    rol = D(d["rol_raw"]) / 100 if not blank(d["rol_raw"]) else Decimal("0.8")
    if len(str(rol.normalize())) > 3:              # ROL is CHAR3
        rol = rol.quantize(Decimal("0.1"), ROUND_HALF_UP)
    sa = D(d["days"]) if not blank(d["days"]) else Decimal(2)
    s1, s7 = d["sale1"], d["sale7"]

    # ---- loop 1 (SORT GT_FINAL DESCENDING BY WERKS PMATA COLOR MAJ_CAT)
    rows.sort(key=lambda r: (r["werks"], r["pmata"], r["color"], r["maj_cat"]), reverse=True)
    coll, typ = defaultdict(Decimal), defaultdict(lambda: [Z, Z])
    gs_ps = Z                                      # GS_PS never cleared in the program
    for r in rows:
        if blank(r["pmata"]):
            r.update(pmata=r["matnr"], size1="A", color="NA")
        if r["matnr1"] and r["matnr1"] in hdr_stk:
            gs_ps = hdr_stk[r["matnr1"]]
        r["prestk"] = q3(gs_ps * r["menge"])
        r["prestk1"] = q3(gs_ps)
        r["labst1"] = Z
        wa1 = mard_row.get(r["matnr"])
        if wa1:
            r["labst1"] = q3(wa1["labst"])
            xy = fin0.get(wa1["matnr1"]) if wa1["matnr1"] else None
            if xy and xy["attyp"] == "11":
                r["labst1"] = q3(r["labst1"] + xy["labst"] * wa1["menge"])
        pre = fin0.get(r["matnr"]) or r            # READ GT_FINAL1 WITH KEY WERKS MATNR (first row)
        f0 = fin0.get(pre["matnr1"]) if pre["matnr1"] else None
        r["verme2"] = q3(v01_stk.get(r["matnr"], Z))
        if f0 and f0["lgtyp"] == "V01":
            r["verme2"] = q3(r["verme2"] + f0["verme"] * pre["menge"])
        r["verme1"] = q3(msa_stk.get(r["matnr"], Z))
        if f0 and f0["lgtyp"] == lgty:
            r["verme1"] = q3(r["verme1"] + f0["verme"] * pre["menge"])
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
        r["umrez"] = 1 if r["matnr"] in pak else 0
        k = (r["werks"], r["maj_cat"], r["pmata"], r["color"])
        coll[k] += r["zacc_den"]
        typ[k][0] += r["labst1"]
        typ[k][1] += r["fkimg1"]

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
        if g is not None:                          # GS_LP stale when not found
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
        if r["fkimg2"] < 1:
            r["fkimg2"] = Decimal(1)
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
        r["index"] = ix[:1]                        # CHAR1
        r["pick1"] = q3(pick[(r["werks"], r["maj_cat"], r["pmata"], r["color"])])
        for f in ("flist", "flist1", "flist11", "flist2", "flist22", "flist3", "flistx", "reqn", "f3"):
            r[f] = Z

    def by_maj(order_key):
        rows.sort(key=order_key, reverse=True)
        grp = OrderedDict()
        for r in rows:
            grp.setdefault((r["werks"], r["maj_cat"]), []).append(r)
        return grp

    def gk(r):
        return (r["werks"], r["maj_cat"], r["pmata"], r["color"])

    # ---- pick 1 (ROL) + pick 2 (days cover) + pick 2i (ZROD = 'Y')
    grp = by_maj(lambda r: (r["werks"], r["maj_cat"], r["index"], r["pmata"], r["color"], r["ini"]))
    pos_gc = defaultdict(bool)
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
            r["flistx"] = q3(div(r["fin_van"], D(r["zdensity"]))) if not blank(r["zdensity"]) \
                else q3(div(r["fin_van"], D(r["zdensity1"])))
            if r["zrod"] == "Y":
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

    # ---- pick 3 (bottom-up within the major category) -> FINAL PICKLIST, status, MRAT -> GT_FINALN
    grp = by_maj(lambda r: (r["werks"], r["maj_cat"], r["index"], r["pmata"], r["color"], r["flist3"]))
    pos_gc = defaultdict(bool)
    fn = []
    for (w, mc), rs in grp.items():
        m, n = rs[0]["rn"], Z
        for r in rs:
            m = q3(m - n)
            r["m"] = m
            r["f3"] = r["flist3"] if (m >= r["ip3"] or m >= r["ip3"] * 25 / 100) else Z
            if pos_gc[gk(r)]:
                r["f3"] = r["flist3"]
            n = r["f3"]
            if r["stat"] == "C":
                r["flist11"] = Z
            r["flist4"] = q3(r["flist"] + r["flist11"] + r["f3"])
            r["status"] = ""
            if r["flist4"] > 0:
                r["status"] = {"4": "R-L", "7": "R-L", "3": "N-L", "9": "N-L", "6": "N-L"}.get(r["index"], "MIX")
            r["mrat"] = Z
            if r["menge"] != 0:
                r["mrat"] = q3(div(r["flist4"], r["menge"]))
            r["mrat"] = q0(r["mrat"])
            if blank(r["matnr1"]):
                r["prestk1"] = Z
            if r["f3"] > 0:
                pos_gc[gk(r)] = True
            fn.append(r)

    # ---- window functions per generic x colour + prepack ratio (all SQL CASEs as in the program)
    gc = defaultdict(list)
    for r in fn:
        gc[(r["pmata"], r["color"])].append(r)
    for rs in gc.values():
        n4 = sum(1 for r in rs if r["flist4"] != 0)
        nz = [r["mrat"] for r in rs if r["mrat"] != 0]
        nm = sum(1 for r in rs if r["menge"] != 0)
        for r in rs:
            r["row_id"] = n4
            r["min_id"], r["min_val"] = (min(nz) if nz else Z), len(nz)
            r["ratio_id"] = nm
        for r in rs:
            r["ppc"] = q0(r["min_id"]) if r["min_val"] >= r["ratio_id"] - 1 else Z
            x = r["flist4"] - r["ppc"] * r["menge"]
            r["rlq"] = q0(x) if x > 0 else Z
            r["rpp"] = q0(q0(r["rlq"] / r["menge"])) if r["menge"] > 0 else Z
        nz2 = [r["rpp"] for r in rs if r["rpp"] != 0]
        for r in rs:
            r["min_id2"], r["min_val2"] = (min(nz2) if nz2 else Z), len(nz2)
            r["ppc2"] = q0(r["min_id2"]) if r["min_val2"] >= r["ratio_id"] - 1 else Z
            s = r["ppc"] + r["ppc2"]
            if s < r["prestk1"] and not blank(r["matnr1"]):
                r["ppc3"] = q0(s)
            elif s > r["prestk1"] and not blank(r["matnr1"]):
                r["ppc3"] = q0(r["prestk1"])
            else:
                r["ppc3"] = q0(s)
            loose, room = r["flist4"] - r["ppc3"] * r["menge"], r["verme1"] - r["prestk"]
            r["plq"] = q0(loose if loose < room else room)
            r["plq1"] = r["plq"] if r["plq"] > 0 else Z
            r["ppf"] = q0(r["ppc3"] * r["menge"] + r["plq1"])
            x = r["flist4"] - r["ppf"]
            r["sp"] = q0(x) if x > 0 else Z
    fn.sort(key=lambda r: (r["werks"], r["index"], r["gc7"]), reverse=True)   # SORT GT_FINALN DESCENDING BY WERKS INDEX GC7
    return dict(rows=fn, zero_div=div.zero, rol=str(rol), days=str(sa), sale_from=d["sale_from"], sale_to=d["sale_to"])
