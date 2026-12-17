"""Why was quantity not picked? - per run, from the run result + the closing stock it was built on.

Reasons come from the planner (r["short"]): no stock / stock cap / section under min qty.
For "no stock" and "stock cap" the closing stock (LQUA_SNAPSHOT, same date the run used) is checked per
DC x article to say WHERE the stock was:
  NO STOCK IN DC             no quant of the article in the DC at all
  ONLY IN NON-PICK BINS      stock only in bins whose LAGP type is not F1/blank (e.g. G1)
  ONLY IN BLOCKED BINS       stock only in bins blocked for removal (LAGP-SKZUA)
  ONLY IN OTHER STOR. TYPES  stock only outside E01/E02/E03 (bulk, GR area, interim ...)
  USED BY EARLIER LINES      pick stock existed but earlier lines of the file took it (file order)
Result: NOT_PICKED_<time>.xlsx in the run folder + JSON for the portal.
"""
from __future__ import annotations

import datetime as dt
import json
import os
from collections import Counter, OrderedDict, defaultdict

import xlsxwriter

import data
import live_stock

PICK_TYPES = ("E01", "E02", "E03")
SUB_TEXT = OrderedDict([
    ("NONE", "No stock of the article in the DC"),
    ("NONPICK", "Stock only in non-pick bins (LAGP type not F1 / blank)"),
    ("BLOCKED", "Stock only in bins blocked for removal (SKZUA)"),
    ("OTHERTYP", "Stock only in other storage types (not E01/E02/E03)"),
    ("USED", "Pick-bin stock too low - all of it went to earlier lines of the file"),
])


def _stock(r, keys):
    """(dc, article) -> {pick, nonpick, blocked, other} pieces on the run's closing-stock date."""
    dates = live_stock._asof_dates(r.get("asof", ""))
    out = defaultdict(lambda: dict(pick=0.0, nonpick=0.0, blocked=0.0, other=0.0, nonpick_bins=set()))
    by_dc = defaultdict(set)
    for dc, m in keys:
        by_dc[dc].add(m)
    conn = data.connect()
    try:
        cur = conn.cursor()
        for dc, arts in by_dc.items():
            if dc not in dates:
                continue
            cur.execute("""
                select ltrim(q.matnr,'0'), q.lgtyp, coalesce(l.lptyp,''), coalesce(l.skzua,''), q.lgpla, sum(q.verme::float)
                  from V2RETAIL.BRONZE.LQUA_SNAPSHOT q
                  left join V2RETAIL.BRONZE.LAGP l on l.lgnum = q.lgnum and l.lgtyp = q.lgtyp and l.lgpla = q.lgpla
                 where q.lgnum = 'V2R' and q.werks = %(w)s and q.snap_date = %(d)s and q.verme > 0
                   and ltrim(q.matnr,'0') in (select value::string from table(flatten(input => parse_json(%(a)s))))
                 group by 1, 2, 3, 4, 5""", {"w": dc, "d": dates[dc], "a": json.dumps(sorted(arts))})
            for m, typ, lptyp, skzua, bin_, v in cur.fetchall():
                x = out[(dc, m)]
                if typ not in PICK_TYPES:
                    x["other"] += v
                elif skzua:
                    x["blocked"] += v
                elif lptyp not in ("F1", ""):
                    x["nonpick"] += v
                    if len(x["nonpick_bins"]) < 5:
                        x["nonpick_bins"].add(f"{bin_} ({lptyp})")
                else:
                    x["pick"] += v
    finally:
        conn.close()
    return out


def _sub(st):
    if st is None or not any(st[k] for k in ("pick", "nonpick", "blocked", "other")):
        return "NONE"
    if st["pick"] > 0:
        return "USED"
    if st["nonpick"] > 0:
        return "NONPICK"
    if st["blocked"] > 0:
        return "BLOCKED"
    return "OTHERTYP"


def build(r, folder):
    sh = r.get("short") or []
    keys = {(x["lifnr"], str(x["matnr"]).lstrip("0")) for x in sh
            if "no stock" in x["reason"] or "stock cap" in x["reason"]}
    stock = _stock(r, keys) if keys else {}
    rows = []
    for x in sh:
        m = str(x["matnr"]).lstrip("0")
        st = stock.get((x["lifnr"], m))
        nostock = "no stock" in x["reason"]
        cap = "stock cap" in x["reason"]
        sub = _sub(st) if (nostock or cap) else ""
        if cap and sub == "USED":
            sub = "USED"                      # part of the requested qty only - rest taken by earlier lines
        main = ("No stock" if nostock else "Stock cap (partly available)" if cap and "min qty" not in x["reason"]
                else "Section under min qty" if not cap else "Stock cap + section under min qty")
        rows.append(dict(main=main, sub=SUB_TEXT.get(sub, "") if sub else "", sub_key=sub, store=x["store"],
                         plant=x.get("plant", ""), dc=x["lifnr"], matnr=m, req=float(x["req_qty"] or 0),
                         planned=float(x.get("planned") or 0), short=float(x["short_qty"] or 0),
                         alloc_n=x.get("alloc_n", ""),
                         pick=(st or {}).get("pick", 0.0), nonpick=(st or {}).get("nonpick", 0.0),
                         blocked=(st or {}).get("blocked", 0.0), other=(st or {}).get("other", 0.0),
                         nonpick_bins=", ".join(sorted((st or {}).get("nonpick_bins", set())))))
    # requested / picked per DC x article over the whole file
    req = defaultdict(lambda: [0.0, 0.0])
    for x in r.get("sto_lines") or []:
        k = (x["lifnr"], str(x["matnr"]).lstrip("0"))
        req[k][0] += float(x.get("req_qty") or 0)
        req[k][1] += float(x.get("planned") or 0)
    for x in sh:
        if "no stock" in x["reason"]:
            req[(x["lifnr"], str(x["matnr"]).lstrip("0"))][0] += float(x.get("req_qty") or 0)
    for x in rows:
        x["req_file"], x["picked_file"] = req[(x["dc"], x["matnr"])]
    stamp = dt.datetime.now()
    name = f"NOT_PICKED_{stamp:%Y%m%d_%H%M%S}.xlsx"
    summ = _write(os.path.join(folder, name), r, rows, stamp)
    res = dict(file=name, created=stamp.strftime("%d-%m-%Y %H:%M:%S"), asof=r.get("asof", ""), **summ)
    with open(os.path.join(folder, name.replace(".xlsx", ".json")), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
    return res


def _write(path, r, rows, stamp):
    total = sum(x["short"] for x in rows)
    by_main = OrderedDict()
    for x in sorted(rows, key=lambda x: -x["short"]):
        k = (x["main"], x["sub"])
        a = by_main.setdefault(k, dict(pcs=0.0, lines=0, stores=set(), arts=set()))
        a["pcs"] += x["short"]
        a["lines"] += 1
        a["stores"].add(x["store"])
        a["arts"].add(x["matnr"])
    reasons = sorted(([k[0], k[1], v["pcs"], v["lines"], len(v["arts"]), len(v["stores"])] for k, v in by_main.items()),
                     key=lambda z: -z[2])
    art = defaultdict(lambda: dict(pcs=0.0, lines=0, stores=set(), main=Counter(), sub="", pick=0, nonpick=0, blocked=0,
                                   other=0, bins="", req_file=0, picked_file=0))
    for x in rows:
        a = art[(x["dc"], x["matnr"])]
        a["pcs"] += x["short"]
        a["lines"] += 1
        a["stores"].add(x["store"])
        a["main"][x["main"]] += x["short"]
        a["sub"] = a["sub"] or x["sub"]
        for k in ("pick", "nonpick", "blocked", "other", "req_file", "picked_file"):
            a[k] = x[k]
        a["bins"] = a["bins"] or x["nonpick_bins"]
    store = defaultdict(lambda: dict(pcs=0.0, lines=0, req=0.0))
    for x in rows:
        s = store[x["store"]]
        s["pcs"] += x["short"]
        s["lines"] += 1

    wb = xlsxwriter.Workbook(path)
    h = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#1F3A5F", "text_wrap": True, "valign": "top"})
    t = wb.add_format({"num_format": "@"})
    num = wb.add_format({"num_format": "#,##0"})
    pct = wb.add_format({"num_format": "0.0%"})
    bold = wb.add_format({"bold": True, "font_size": 13})
    it = wb.add_format({"italic": True, "font_color": "#5A6676"})

    sm = wb.add_worksheet("SUMMARY")
    sm.write(0, 0, "Why quantity was not picked", bold)
    sm.write(1, 0, f"Run {r['run_id']} · {r.get('file', '')} · closing stock {r.get('asof', '')} · "
                   f"report {stamp:%d-%m-%Y %H:%M}", it)
    sm.write(2, 0, f"Not picked: {total:,.0f} pcs on {len(rows):,} lines · {len({x['matnr'] for x in rows}):,} articles · "
                   f"{len({x['store'] for x in rows}):,} stores", bold)
    sm.write_row(4, 0, ["Reason", "Detail (from the closing stock)", "Pieces", "Share", "Lines", "Articles", "Stores"], h)
    for i, z in enumerate(reasons, 5):
        sm.write_string(i, 0, z[0])
        sm.write_string(i, 1, z[1])
        sm.write_number(i, 2, z[2], num)
        sm.write_number(i, 3, z[2] / total if total else 0, pct)
        sm.write_number(i, 4, z[3], num)
        sm.write_number(i, 5, z[4], num)
        sm.write_number(i, 6, z[5], num)
    n = 6 + len(reasons)
    for j, line in enumerate([
            "No stock = the DC had no available stock in pick bins (E01/E02/E03, LAGP type F1/blank, not blocked) for the article.",
            "Stock cap = only part of the requested quantity was available; earlier lines of the file were served first.",
            "Section under min qty = the store's group in that section was below the minimum group quantity, so it was dropped.",
            "Detail is read from the same closing-stock snapshot the picklist used."], n):
        sm.write(j, 0, line, it)
    sm.set_column(0, 0, 34)
    sm.set_column(1, 1, 58)
    sm.set_column(2, 6, 11)

    aw = wb.add_worksheet("BY ARTICLE")
    aw.write_row(0, 0, ["DC", "Article", "Not picked pcs", "Lines", "Stores", "Main reason", "Detail",
                        "Pick-bin stock (F1/blank)", "Non-pick bin stock (G1...)", "Blocked bin stock", "Other stor. types (V04 = already picked to DOs, bulk, GR...)",
                        "Non-pick bins (sample)", "Requested in file (all stores)", "On picklist"], h)
    for i, ((dc, m), a) in enumerate(sorted(art.items(), key=lambda kv: -kv[1]["pcs"]), 1):
        aw.write_string(i, 0, dc, t)
        aw.write_string(i, 1, m, t)
        aw.write_number(i, 2, a["pcs"], num)
        aw.write_number(i, 3, a["lines"], num)
        aw.write_number(i, 4, len(a["stores"]), num)
        aw.write_string(i, 5, a["main"].most_common(1)[0][0])
        aw.write_string(i, 6, a["sub"])
        for j, k in enumerate(("pick", "nonpick", "blocked", "other"), 7):
            aw.write_number(i, j, a[k], num)
        aw.write_string(i, 11, a["bins"])
        aw.write_number(i, 12, a["req_file"], num)
        aw.write_number(i, 13, a["picked_file"], num)
    aw.set_column(0, 1, 15)
    aw.set_column(2, 4, 11)
    aw.set_column(5, 6, 34)
    aw.set_column(7, 10, 13)
    aw.set_column(11, 11, 40)
    aw.set_column(12, 13, 14)
    aw.freeze_panes(1, 2)
    aw.autofilter(0, 0, max(len(art), 1), 13)

    sw = wb.add_worksheet("BY STORE")
    sw.write_row(0, 0, ["Store", "Not picked pcs", "Lines"], h)
    for i, (s_, a) in enumerate(sorted(store.items(), key=lambda kv: -kv[1]["pcs"]), 1):
        sw.write_string(i, 0, s_, t)
        sw.write_number(i, 1, a["pcs"], num)
        sw.write_number(i, 2, a["lines"], num)
    sw.set_column(0, 2, 15)
    sw.freeze_panes(1, 0)

    lw = wb.add_worksheet("ALL LINES")
    cols = ["Store", "STO plant", "DC", "Article", "Allocation no", "Requested", "On picklist", "Not picked",
            "Reason", "Detail"]
    lw.write_row(0, 0, cols, h)
    for i, x in enumerate(sorted(rows, key=lambda x: (x["main"], x["store"], x["matnr"])), 1):
        for j, v in enumerate([x["store"], x["plant"], x["dc"], x["matnr"], x["alloc_n"]]):
            lw.write_string(i, j, str(v), t)
        lw.write_number(i, 5, x["req"], num)
        lw.write_number(i, 6, x["planned"], num)
        lw.write_number(i, 7, x["short"], num)
        lw.write_string(i, 8, x["main"])
        lw.write_string(i, 9, x["sub"])
    lw.set_column(0, 4, 13)
    lw.set_column(5, 7, 11)
    lw.set_column(8, 9, 40)
    lw.freeze_panes(1, 0)
    lw.autofilter(0, 0, max(len(rows), 1), len(cols) - 1)
    sm.activate()
    wb.close()
    top = sorted(((dc, m, a["pcs"], len(a["stores"]), a["main"].most_common(1)[0][0], a["sub"], a["req_file"],
                   a["picked_file"], a["pick"] + a["nonpick"] + a["blocked"] + a["other"]) for (dc, m), a in art.items()),
                 key=lambda z: -z[2])[:200]
    return dict(total=total, lines=len(rows), articles=len(art), stores=len(store),
                reasons=[dict(main=z[0], sub=z[1], pcs=z[2], lines=z[3], articles=z[4], stores=z[5]) for z in reasons],
                top_articles=[dict(dc=z[0], matnr=z[1], pcs=z[2], stores=z[3], main=z[4], sub=z[5], req=z[6],
                                   picked=z[7], dc_stock=z[8]) for z in top])


def last(folder):
    if not folder or not os.path.isdir(folder):
        return None
    files = sorted(f for f in os.listdir(folder) if f.startswith("NOT_PICKED_") and f.endswith(".json"))
    return json.load(open(os.path.join(folder, files[-1]), encoding="utf-8")) if files else None
