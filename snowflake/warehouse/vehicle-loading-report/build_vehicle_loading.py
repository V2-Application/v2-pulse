"""Vehicle loading report from SAP PROD ZWM_HU_PGI (HU loading scans), live from SAP.

Date-wise, vehicle(trip)-wise: source (delivery shipping point LIKP.VSTEL), loading start/end date-time,
loaded hours, HUs, deliveries, invoices, hubs, stores, PGI status + PGI date-time.
Usage: python build_vehicle_loading.py [FROM_YYYYMMDD [TO_YYYYMMDD]]   (default: last 7 days incl. today)
"""
import collections
import datetime as dt
import os
import re
import sys
import time

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bulk_bin_report import sap_call  # noqa: E402  (live SAP via v2-universal-mcp HTTP)
import xlsxwriter  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TRIP_GAP_H = 6          # same vehicle + source, scans more than 6 h apart = new trip
DCS = {"DH24", "DW01", "DK04"}
PAGE = 50000

today = dt.date.today()
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
SF = "--sf" in sys.argv          # also load GOLD.VEHICLE_LOADING_* (V2Pulse source) for the window
NO_XLSX = "--no-xlsx" in sys.argv
DAYS = int(next((a.split("=")[1] for a in sys.argv if a.startswith("--days=")), 7))   # default window: last N days
D_FROM = dt.datetime.strptime(ARGS[0], "%Y%m%d").date() if ARGS else today - dt.timedelta(days=DAYS - 1)
D_TO = dt.datetime.strptime(ARGS[1], "%Y%m%d").date() if len(ARGS) > 1 else today


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(os.path.join(HERE, "run_log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def pull(table, fields, where):
    rows, off = [], 0
    while True:
        r = sap_call("sap_read_table", {"table": table, "env": "prod", "fields": fields, "where": where,
                                        "limit": PAGE, "offset": off})["rows"]
        rows += [{k: v.strip() for k, v in x.items()} for x in r]
        if len(r) < PAGE:
            return rows
        off += PAGE


def pull_blocks(table, fields, keyf, keys, extra="", block=10000):
    """Pull by key ranges of `block` numbers, only blocks that hold a needed key (fast, index on key)."""
    blocks = sorted({int(k) // block for k in keys if k.isdigit()})
    out = []
    for b in blocks:
        lo, hi = f"{b * block:010d}", f"{b * block + block - 1:010d}"
        out += pull(table, fields, f"{keyf} >= '{lo}' AND {keyf} <= '{hi}'{extra}")
    need = set(keys)
    return [r for r in out if r[keyf] in need]


def ts(d, t):
    return dt.datetime.strptime(d + t, "%Y%m%d%H%M%S") if d and d != "00000000" else None


def main():
    t0 = time.time()
    # 1. loading scans (one day earlier so trips that start before FROM are seen whole)
    F = ["WERKS", "ZLRNO", "EXIDV", "ZEXIDV", "VBELN", "RFMNG", "ERDAT", "ERZET", "PGI", "INV", "VBELN_VF",
         "SNO", "TNAME", "DRNAM", "DRIVER_NAME", "ZMOB"]
    p_from = D_FROM - dt.timedelta(days=1)
    scans = []
    d = p_from
    while d <= D_TO:
        scans += pull("ZWM_HU_PGI", F, f"ERDAT = '{d:%Y%m%d}'")
        d += dt.timedelta(days=1)
    log(f"ZWM_HU_PGI {p_from}..{D_TO}: {len(scans)} rows")

    dlv = sorted({r["VBELN"] for r in scans})
    likp = {r["VBELN"]: r for r in pull_blocks("LIKP", ["VBELN", "LFART", "VSTEL", "KUNNR", "WBSTK", "WADAT_IST",
                                                         "ERDAT", "ERZET"], "VBELN", dlv)}
    log(f"LIKP {len(likp)}/{len(dlv)}")
    vbfa = pull_blocks("VBFA", ["VBELV", "VBELN", "VBTYP_N", "ERDAT", "ERZET"], "VBELV", dlv,
                       " AND POSNV IN ('000010','900001') AND VBTYP_N IN ('R','M')")
    pgi_ts, inv_of = {}, collections.defaultdict(set)
    for r in vbfa:
        if r["VBTYP_N"] == "R":
            t = ts(r["ERDAT"], r["ERZET"])
            if r["VBELV"] not in pgi_ts or t < pgi_ts[r["VBELV"]]:
                pgi_ts[r["VBELV"]] = t
        else:
            inv_of[r["VBELV"]].add(r["VBELN"])
    log(f"VBFA {len(vbfa)} rows, PGI docs {len(pgi_ts)}, invoiced dlv {len(inv_of)}")
    lips = {}
    for r in sorted(pull_blocks("LIPS", ["VBELN", "POSNR", "VGBEL"], "VBELN", dlv,
                                " AND POSNR IN ('000010','000020','000030','000040','000050')"),
                    key=lambda r: r["POSNR"], reverse=True):
        if r["VGBEL"]:
            lips[r["VBELN"]] = r["VGBEL"]
    stos = sorted({v for v in lips.values() if v})
    ekko = {r["EBELN"]: r["SUBMI"] for r in pull_blocks("EKKO", ["EBELN", "SUBMI"], "EBELN", stos)}
    t001w = {r["WERKS"]: r["NAME1"] for r in pull("T001W", ["WERKS", "NAME1"], "WERKS <> ''")}
    hubs = {r["WERKS"] for r in pull("ZMM_HUB", ["WERKS"], "WERKS <> ''")}
    hubs |= {r["HUB"] for r in pull("ZWMHUB01", ["PLANT", "HUB"], "HUB <> ''") if r["HUB"] != r["PLANT"]}
    hubs -= DCS
    log(f"LIPS {len(lips)}, EKKO {len(ekko)}, plants {len(t001w)}, hubs {len(hubs)}")

    # 2. hub->store re-pointed copies: same HU + vehicle on 2+ deliveries -> keep the delivery created first,
    #    the later one (hub->store delivery) only tells the HU's final store
    def dcreated(v):
        lk = likp.get(v)
        return ts(lk["ERDAT"], lk["ERZET"]) if lk else dt.datetime.max
    by_hu = collections.defaultdict(list)
    for r in scans:
        by_hu[(r["EXIDV"], r["ZLRNO"])].append(r)
    rows, hu_final = [], {}
    for k, lst in by_hu.items():
        lst.sort(key=lambda r: dcreated(r["VBELN"]))
        rows.append(lst[0])
        for later in lst[1:]:
            if later["WERKS"] not in hubs and later["WERKS"] not in DCS:
                hu_final[k] = later["WERKS"]
    log(f"dedup: {len(scans)} -> {len(rows)} HU rows ({len(hu_final)} HUs with hub->store copy)")

    for r in rows:
        lk = likp.get(r["VBELN"], {})
        r["SOURCE"] = lk.get("VSTEL", "") or "?"
        r["DEST"] = lk.get("KUNNR", "") or r["WERKS"]
        r["DEST_TYPE"] = "HUB" if r["DEST"] in hubs else ("DC" if r["DEST"] in DCS else "STORE")
        sub = ekko.get(lips.get(r["VBELN"], ""), "")
        fin = hu_final.get((r["EXIDV"], r["ZLRNO"])) or (sub if sub in t001w and sub not in hubs else "")
        r["FINAL_STORE"] = r["DEST"] if r["DEST_TYPE"] == "STORE" else fin
        r["TS"] = ts(r["ERDAT"], r["ERZET"]) if r["ERZET"] not in ("", "000000") else None
        r["PGI_DONE"] = lk.get("WBSTK") == "C"
        r["PGI_TS"] = pgi_ts.get(r["VBELN"]) or (ts(lk["WADAT_IST"], "000000") if r["PGI_DONE"] else None)
        r["INVS"] = inv_of.get(r["VBELN"], set())

    # 3. trips: vehicle + source, split on > TRIP_GAP_H gap; untimed scans join the trip of that vehicle/day
    grp = collections.defaultdict(list)
    for r in rows:
        grp[(r["ZLRNO"].upper().replace(" ", ""), r["SOURCE"])].append(r)
    trips = []
    for (veh, src), lst in grp.items():
        timed = sorted((r for r in lst if r["TS"]), key=lambda r: r["TS"])
        cur = []
        for r in timed:
            if cur and (r["TS"] - cur[-1]["TS"]).total_seconds() > TRIP_GAP_H * 3600:
                trips.append(cur); cur = []
            cur.append(r)
        if cur:
            trips.append(cur)
        mine = [(t[0]["TS"].strftime("%Y%m%d"), t[-1]["TS"].strftime("%Y%m%d"), t) for t in trips
                if t[0]["TS"] and t[0]["ZLRNO"].upper().replace(" ", "") == veh and t[0]["SOURCE"] == src]
        orphan = collections.defaultdict(list)
        for r in lst:
            if r["TS"]:
                continue
            day = r["ERDAT"]
            hit = next((t for a, b, t in mine if a <= day <= b), None)
            (hit.append(r) if hit else orphan[day].append(r))
        trips += list(orphan.values())

    out, seq = [], collections.Counter()
    for t in trips:
        tt = [r["TS"] for r in t if r["TS"]]
        start = min(tt) if tt else ts(min(r["ERDAT"] for r in t), "000000")
        if not (D_FROM <= start.date() <= D_TO):
            continue
        end = max(tt) if tt else None
        dls = {r["VBELN"] for r in t}
        pgi_d = {r["VBELN"] for r in t if r["PGI_DONE"]}
        pgis = [r["PGI_TS"] for r in t if r["PGI_TS"]]
        invs = set().union(*(r["INVS"] for r in t))
        inv_dl = {r["VBELN"] for r in t if r["INVS"]}
        hub_l = sorted({r["DEST"] for r in t if r["DEST_TYPE"] == "HUB"})
        dst_l = sorted({r["DEST"] for r in t if r["DEST_TYPE"] == "STORE"})
        fin_l = sorted({r["FINAL_STORE"] for r in t if r["FINAL_STORE"]})
        f = t[0]
        veh = f["ZLRNO"].upper().replace(" ", "")
        out.append({
            "LOAD DATE": start.date(), "SOURCE": f["SOURCE"], "SOURCE NAME": t001w.get(f["SOURCE"], ""),
            "VEHICLE NO": veh, "TRIP NO (DAY)": 0,
            "DRIVER": collections.Counter(r["DRIVER_NAME"] for r in t).most_common(1)[0][0],
            "MOBILE": collections.Counter(r["ZMOB"] for r in t).most_common(1)[0][0].lstrip("0"),
            "LOADING START": start if tt else None, "LOADING END": end,
            "LOADED HOURS": round((end - start).total_seconds() / 3600, 2) if tt else None,
            "LOADED HH:MM": (f"{int((end - start).total_seconds() // 3600)}:{int((end - start).total_seconds() % 3600 // 60):02d}"
                             if tt else "TIME NOT CAPTURED"),
            "HU COUNT": len({r["EXIDV"] for r in t}),
            "QTY": sum(float(r["RFMNG"] or 0) for r in t),
            "DELIVERY COUNT": len(dls),
            "INVOICE COUNT": len(invs), "DLV INVOICED": len(inv_dl), "DLV INVOICE PENDING": len(dls - inv_dl),
            "HUB COUNT": len(hub_l), "HUBS": ", ".join(hub_l),
            "DIRECT STORE COUNT": len(dst_l), "DIRECT STORES": ", ".join(dst_l),
            "TOTAL STORE COUNT (INCL VIA HUB)": len(fin_l), "ALL STORES": ", ".join(fin_l),
            "PGI STATUS": "PGI DONE" if pgi_d == dls else ("PGI PENDING" if not pgi_d else "PGI PARTIAL"),
            "DLV PGI DONE": len(pgi_d), "DLV PGI PENDING": len(dls - pgi_d),
            "FIRST PGI DATE-TIME": min(pgis) if pgis else None, "LAST PGI DATE-TIME": max(pgis) if pgis else None,
            "LOAD END -> LAST PGI (HRS)": round((max(pgis) - end).total_seconds() / 3600, 2) if pgis and end else None,
            "_rows": t,
        })
    out.sort(key=lambda o: (o["LOAD DATE"], o["SOURCE"], o["LOADING START"] or dt.datetime.min, o["VEHICLE NO"]))
    for o in sorted(out, key=lambda o: o["LOADING START"] or dt.datetime.combine(o["LOAD DATE"], dt.time())):
        seq[(o["LOAD DATE"], o["VEHICLE NO"])] += 1
        o["TRIP NO (DAY)"] = seq[(o["LOAD DATE"], o["VEHICLE NO"])]
        o["TRIP ID"] = f"{o['LOAD DATE']:%Y%m%d}-{o['SOURCE']}-{o['VEHICLE NO']}-{o['TRIP NO (DAY)']}"
    log(f"{len(out)} vehicle trips in {D_FROM}..{D_TO}")
    write(out, t001w)
    log(f"done in {time.time() - t0:.0f}s")


def write(out, t001w):
    fn = os.path.join(HERE, f"VEHICLE-LOADING-REPORT-{D_FROM:%Y-%m-%d}-TO-{D_TO:%Y-%m-%d}.xlsx")
    wb = xlsxwriter.Workbook(fn, {"remove_timezone": True})
    hd = wb.add_format({"bold": True, "bg_color": "#1F4E78", "font_color": "white", "text_wrap": True,
                        "valign": "vcenter", "border": 1})
    fdt = wb.add_format({"num_format": "dd-mm-yyyy hh:mm"})
    fd = wb.add_format({"num_format": "dd-mm-yyyy"})
    red = wb.add_format({"bg_color": "#F8CBAD"})
    amb = wb.add_format({"bg_color": "#FFE699"})

    def sheet(name, cols, data, widths=None):
        ws = wb.add_worksheet(name)
        ws.write_row(0, 0, cols, hd)
        ws.set_row(0, 32)
        for i, rec in enumerate(data, 1):
            for j, c in enumerate(cols):
                v = rec.get(c)
                if isinstance(v, dt.datetime):
                    ws.write_datetime(i, j, v, fdt)
                elif isinstance(v, dt.date):
                    ws.write_datetime(i, j, dt.datetime.combine(v, dt.time()), fd)
                elif v is None:
                    ws.write_blank(i, j, None)
                else:
                    ws.write(i, j, v)
        for j, c in enumerate(cols):
            ws.set_column(j, j, (widths or {}).get(c, max(10, min(len(c) + 2, 18))))
        ws.freeze_panes(1, 0)
        ws.autofilter(0, 0, len(data), len(cols) - 1)
        return ws

    cols = [c for c in out[0] if c != "_rows"] if out else []
    ws = sheet("VEHICLE-WISE", cols, out, {"LOADING START": 17, "LOADING END": 17, "FIRST PGI DATE-TIME": 17,
                                           "LAST PGI DATE-TIME": 17, "HUBS": 30, "DIRECT STORES": 30, "ALL STORES": 40,
                                           "SOURCE NAME": 22, "DRIVER": 18, "VEHICLE NO": 14})
    pc = cols.index("PGI STATUS")
    ws.conditional_format(1, pc, len(out), pc, {"type": "cell", "criteria": "==", "value": '"PGI PENDING"', "format": red})
    ws.conditional_format(1, pc, len(out), pc, {"type": "cell", "criteria": "==", "value": '"PGI PARTIAL"', "format": amb})

    # date x source summary
    agg = collections.OrderedDict()
    for o in out:
        a = agg.setdefault((o["LOAD DATE"], o["SOURCE"]), {"LOAD DATE": o["LOAD DATE"], "SOURCE": o["SOURCE"],
                                                           "SOURCE NAME": o["SOURCE NAME"], "VEHICLE TRIPS": 0, "HU COUNT": 0,
                                                           "QTY": 0, "DELIVERY COUNT": 0, "INVOICE COUNT": 0,
                                                           "_hubs": set(), "_st": set(), "_h": [],
                                                           "TRIPS PGI DONE": 0, "TRIPS PGI PARTIAL": 0, "TRIPS PGI PENDING": 0})
        a["VEHICLE TRIPS"] += 1
        for k in ("HU COUNT", "QTY", "DELIVERY COUNT", "INVOICE COUNT"):
            a[k] += o[k]
        a["_hubs"] |= set(filter(None, o["HUBS"].split(", ")))
        a["_st"] |= set(filter(None, o["ALL STORES"].split(", ")))
        if o["LOADED HOURS"] is not None:
            a["_h"].append(o["LOADED HOURS"])
        a["TRIPS " + o["PGI STATUS"]] += 1
    summ = []
    for a in agg.values():
        a["HUB COUNT"], a["STORE COUNT"] = len(a["_hubs"]), len(a["_st"])
        a["AVG LOADED HOURS"] = round(sum(a["_h"]) / len(a["_h"]), 2) if a["_h"] else None
        a["MAX LOADED HOURS"] = max(a["_h"]) if a["_h"] else None
        summ.append(a)
    sheet("DATE-WISE SUMMARY", ["LOAD DATE", "SOURCE", "SOURCE NAME", "VEHICLE TRIPS", "HU COUNT", "QTY", "DELIVERY COUNT",
                                "INVOICE COUNT", "HUB COUNT", "STORE COUNT", "AVG LOADED HOURS", "MAX LOADED HOURS",
                                "TRIPS PGI DONE", "TRIPS PGI PARTIAL", "TRIPS PGI PENDING"], summ, {"SOURCE NAME": 22})

    # vehicle x destination
    vd = []
    for o in out:
        g = collections.defaultdict(list)
        for r in o["_rows"]:
            g[r["DEST"]].append(r)
        for dest, lst in sorted(g.items()):
            dls = {r["VBELN"] for r in lst}
            tt = [r["TS"] for r in lst if r["TS"]]
            pg = [r["PGI_TS"] for r in lst if r["PGI_TS"]]
            pd = {r["VBELN"] for r in lst if r["PGI_DONE"]}
            vd.append({"TRIP ID": o["TRIP ID"], "LOAD DATE": o["LOAD DATE"], "SOURCE": o["SOURCE"], "VEHICLE NO": o["VEHICLE NO"],
                       "TRIP NO (DAY)": o["TRIP NO (DAY)"], "DESTINATION": dest, "DEST NAME": t001w.get(dest, ""),
                       "DEST TYPE": lst[0]["DEST_TYPE"],
                       "FINAL STORES (VIA HUB)": ", ".join(sorted({r["FINAL_STORE"] for r in lst if r["FINAL_STORE"]}))
                       if lst[0]["DEST_TYPE"] == "HUB" else "",
                       "FIRST SCAN": min(tt) if tt else None, "LAST SCAN": max(tt) if tt else None,
                       "HU COUNT": len({r["EXIDV"] for r in lst}), "QTY": sum(float(r["RFMNG"] or 0) for r in lst),
                       "DELIVERY COUNT": len(dls), "INVOICE COUNT": len(set().union(*(r["INVS"] for r in lst))),
                       "INVOICE NOS": ", ".join(sorted(set().union(*(r["INVS"] for r in lst)))),
                       "PGI STATUS": "PGI DONE" if pd == dls else ("PGI PENDING" if not pd else "PGI PARTIAL"),
                       "LAST PGI DATE-TIME": max(pg) if pg else None})
    sheet("VEHICLE-DEST-WISE", list(vd[0]) if vd else [], vd,
          {"DEST NAME": 22, "FINAL STORES (VIA HUB)": 40, "INVOICE NOS": 30, "FIRST SCAN": 17, "LAST SCAN": 17,
           "LAST PGI DATE-TIME": 17})

    # HU detail
    hu = []
    for o in out:
        for r in sorted(o["_rows"], key=lambda r: (r["TS"] or dt.datetime.min)):
            hu.append({"TRIP ID": o["TRIP ID"], "LOAD DATE": o["LOAD DATE"], "SOURCE": o["SOURCE"], "VEHICLE NO": o["VEHICLE NO"],
                       "TRIP NO (DAY)": o["TRIP NO (DAY)"], "HU (EXIDV)": r["EXIDV"].lstrip("0"),
                       "SAP HU (ZEXIDV)": r["ZEXIDV"].lstrip("0"), "SCAN DATE-TIME": r["TS"] or ts(r["ERDAT"], "000000"),
                       "DELIVERY": r["VBELN"], "DESTINATION": r["DEST"], "DEST TYPE": r["DEST_TYPE"],
                       "FINAL STORE": r["FINAL_STORE"], "QTY": float(r["RFMNG"] or 0),
                       "INVOICE": ", ".join(sorted(r["INVS"])), "PGI DONE": "Y" if r["PGI_DONE"] else "N",
                       "PGI DATE-TIME": r["PGI_TS"], "ZWM PGI FLAG": r["PGI"], "ZWM INV FLAG": r["INV"],
                       "DRIVER": r["DRIVER_NAME"], "MOBILE": r["ZMOB"].lstrip("0")})
    sheet("HU-WISE DETAIL", list(hu[0]) if hu else [], hu, {"SCAN DATE-TIME": 17, "PGI DATE-TIME": 17})

    ns = wb.add_worksheet("NOTES")
    notes = [
        f"Run {dt.datetime.now():%d-%m-%Y %H:%M} - live from SAP PROD. Window: trips whose loading started {D_FROM:%d-%m-%Y} to {D_TO:%d-%m-%Y}.",
        "Base table ZWM_HU_PGI: one row per HU loaded on a vehicle. ZLRNO = vehicle no, ERDAT/ERZET = HU loading scan date-time, WERKS = delivery receiver.",
        "SOURCE = shipping point of the HU's delivery (LIKP.VSTEL) - ZWM_HU_PGI has no source column.",
        f"TRIP = same vehicle + same source; a gap of more than {TRIP_GAP_H} h between two HU scans starts a new trip. LOAD DATE = date of first scan.",
        "LOADING START / END = first / last HU scan of the trip; LOADED HOURS = END - START.",
        "Scans with time 00:00:00 (time not captured in SAP) are counted in the trip of that vehicle/day; a trip with only such scans shows TIME NOT CAPTURED.",
        "HU on two deliveries for the same vehicle (DC->hub delivery + later hub->store delivery copied into ZWM_HU_PGI): only the first delivery counts; the later one gives the HU's final store.",
        "HUB = receiver plant in ZMM_HUB / ZWMHUB01 (DH24, DW01, DK04 treated as DCs). DIRECT STORE = delivery straight to a store.",
        "TOTAL STORE COUNT = direct stores + final stores behind the hubs (hub->store delivery copy, else STO EKKO.SUBMI when it is a real non-hub plant).",
        "INVOICE = billing documents (VBFA type M) of the trip's deliveries. DLV INVOICE PENDING = deliveries with no billing doc yet.",
        "PGI STATUS from LIKP.WBSTK (C = PGI done) per delivery: PGI DONE = all deliveries, PARTIAL = some, PENDING = none. PGI DATE-TIME = goods-issue document (VBFA type R) creation time.",
    ]
    ns.set_column(0, 0, 150)
    for i, n in enumerate(notes):
        ns.write(i, 0, n)
    wb.close()
    if NO_XLSX:
        os.remove(fn)
    else:
        log(f"wrote {fn}")
    if SF:
        sf_load(out, vd, hu)



def colname(c):
    return re.sub(r"[^A-Z0-9]+", "_", c.upper().replace("->", " TO ")).strip("_")


def sf_load(out, vd, hu):
    """Replace the window's trips in GOLD.VEHICLE_LOADING_TRIP / _DEST / _HU (owner PROGRAMMER_DEV_ROLE)."""
    import csv
    sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
    from build_bin_art_report import connect
    conn = connect()
    cur = conn.cursor()
    cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    cur.execute("USE SCHEMA V2RETAIL.GOLD")
    now = dt.datetime.now().replace(microsecond=0)
    trips = [{k: v for k, v in o.items() if k != "_rows"} for o in out]

    def sftype(vals):
        v = next((x for x in vals if x is not None and x != ""), "")
        if isinstance(v, dt.datetime):
            return "TIMESTAMP_NTZ"
        if isinstance(v, dt.date):
            return "DATE"
        if isinstance(v, int) and all(isinstance(x, int) or x is None for x in vals):
            return "NUMBER(18,0)"
        if isinstance(v, (int, float)):
            return "FLOAT"
        return "VARCHAR"

    def val(v):
        if v is None:
            return ""
        if isinstance(v, dt.datetime):
            return v.isoformat(sep=" ")
        if isinstance(v, dt.date):
            return v.isoformat()
        return v

    for name, data in (("TRIP", trips), ("DEST", vd), ("HU", hu)):
        keys = list(data[0])
        cols = [colname(k) for k in keys] + ["REFRESHED_AT"]
        ddl = ", ".join(f"{c} {t}" for c, t in zip(cols, [sftype([d[k] for d in data]) for k in keys] + ["TIMESTAMP_NTZ"]))
        tgt, stg = f"VEHICLE_LOADING_{name}", f"VEHICLE_LOADING_{name}_STG"
        fn = os.path.join(HERE, f"_{stg}.csv")
        with open(fn, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            for d in data:
                w.writerow([val(d[k]) for k in keys] + [val(now)])
        cur.execute(f"CREATE OR REPLACE TABLE {stg} ({ddl})")
        cur.execute(f"CREATE TABLE IF NOT EXISTS {tgt} ({ddl})")
        cur.execute(f"PUT 'file://{fn.replace(os.sep, '/')}' @%{stg} OVERWRITE=TRUE")
        cur.execute(f"COPY INTO {stg} FROM @%{stg} FILE_FORMAT=(TYPE=CSV FIELD_OPTIONALLY_ENCLOSED_BY='\"' "
                    "EMPTY_FIELD_AS_NULL=TRUE) PURGE=TRUE")
        cl = ", ".join(cols)
        cur.execute("BEGIN")
        cur.execute(f"DELETE FROM {tgt} WHERE LOAD_DATE BETWEEN '{D_FROM}' AND '{D_TO}'")
        cur.execute(f"INSERT INTO {tgt} ({cl}) SELECT {cl} FROM {stg}")
        cur.execute("COMMIT")
        cur.execute(f"DROP TABLE {stg}")
        os.remove(fn)
        log(f"GOLD.{tgt}: {len(data)} rows for {D_FROM}..{D_TO}")
    conn.close()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        log("FAILED\n" + traceback.format_exc())
        sys.exit(1)
