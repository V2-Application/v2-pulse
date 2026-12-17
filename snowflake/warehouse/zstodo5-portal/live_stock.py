"""Live bin x article stock for a picklist run - VIEW ONLY (nothing is blocked or changed).

Closing stock = LQUA_SNAPSHOT (Snowflake) of the date the run was built on (r["asof"]).
Live stock    = SAP LQUA read through the V2 RFC proxy (RFC_READ_TABLE), system from the SAP connection
                setting "live_env" (default prod), sum of VERME per bin x article.
Result: LIVE_BIN_STOCK_<time>.xlsx in the run folder + a JSON summary for the portal.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import threading
import time
import traceback
from collections import OrderedDict, defaultdict

import requests
import xlsxwriter

import data
import sap_push

JOBS: dict[str, dict] = {}
_LOCK = threading.Lock()
CHUNK = 80                      # bins per RFC_READ_TABLE call


def _asof_dates(asof: str) -> dict:
    """'DH24 06-10-2026, DW01 08-10-2026' -> {'DW01': date(2026, 10, 8), ...}"""
    out = {}
    for w, d in re.findall(r"([A-Z0-9]{4}) (\d{2}-\d{2}-\d{4})", asof or ""):
        out[w] = dt.datetime.strptime(d, "%d-%m-%Y").date()
    return out


def _closing(keys, asof):
    """Closing stock per (dc, lgtyp, lgpla, matnr) from the snapshot the run used."""
    dates = _asof_dates(asof)
    bins = sorted({(w, t, b) for w, t, b, _ in keys})
    out = defaultdict(float)
    if not bins:
        return out
    conn = data.connect()
    try:
        cur = conn.cursor()
        for w in sorted({k[0] for k in bins}):
            if w not in dates:
                continue
            wb = json.dumps([b for ww, _, b in bins if ww == w])
            cur.execute("""select q.lgtyp, q.lgpla, ltrim(q.matnr,'0'), sum(q.verme::float)
                             from V2RETAIL.BRONZE.LQUA_SNAPSHOT q
                            where q.lgnum = 'V2R' and q.werks = %(w)s and q.snap_date = %(d)s
                              and q.lgpla in (select value::string from table(flatten(input => parse_json(%(b)s))))
                            group by 1, 2, 3""", {"w": w, "d": dates[w], "b": wb})
            for t, b, m, v in cur.fetchall():
                out[(w, t, b, m)] += v
    finally:
        conn.close()
    return out


READ_RETRY_WAIT = (3, 10, 20, 40)    # seconds before retry 1..4 on a network drop / proxy 5xx (read-only, safe to repeat)


def _rfc_read(cfg, env, table, fields, where_lines):
    body = {"bapiname": "RFC_READ_TABLE", "QUERY_TABLE": table, "DELIMITER": "|",
            "OPTIONS": [{"TEXT": t} for t in where_lines],
            "FIELDS": [{"FIELDNAME": f} for f in fields]}
    for attempt in range(len(READ_RETRY_WAIT) + 1):
        try:
            r = requests.post(cfg["url"], params={"env": env}, timeout=300,
                              headers={"X-RFC-Key": cfg.get("api_key", ""), "Content-Type": "application/json"},
                              json=body)
            if r.status_code >= 500 and attempt < len(READ_RETRY_WAIT):
                raise requests.exceptions.ConnectionError(f"proxy HTTP {r.status_code}")
            break
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
            if attempt >= len(READ_RETRY_WAIT):
                raise
            print(f"SAP read {table} network failure ({type(e).__name__}) - retry {attempt + 1} "
                  f"in {READ_RETRY_WAIT[attempt]} s", flush=True)
            time.sleep(READ_RETRY_WAIT[attempt])
    r.raise_for_status()
    j = r.json()
    if "DATA" not in j:
        raise RuntimeError((j.get("EX_RETURN") or {}).get("MESSAGE") or str(j)[:300])
    return [[c.strip() for c in d["WA"].split("|")] for d in j["DATA"]]


def _live(cfg, env, keys, job):
    """Live VERME per (dc, lgtyp, lgpla, matnr) - one call per storage type x 80 bins."""
    by_typ = defaultdict(set)
    for w, t, b, _ in keys:
        by_typ[t].add(b)
    calls = [(t, sorted(bs)[i:i + CHUNK]) for t, bs in sorted(by_typ.items()) for i in range(0, len(bs), CHUNK)]
    job["total"] = len(calls)
    out = defaultdict(float)
    for t, part in calls:
        lines = [f"LGNUM = 'V2R' AND LGTYP = '{t}' AND LGPLA IN ("]
        lines += [f"'{b}'" + ("," if i < len(part) - 1 else ")") for i, b in enumerate(part)]
        for w, b, m, v in _rfc_read(cfg, env, "LQUA", ["WERKS", "LGPLA", "MATNR", "VERME"], lines):
            out[(w, t, b, m.lstrip("0"))] += float(v or 0)
        job["done"] += 1
    return out


def _rows(r, picklist_rows):
    """One row per DC x bin x article on the picklist, with picklist qty and the portal DOs using it."""
    agg = OrderedDict()
    for p in picklist_rows(r):
        k = (p["lifnr"], p["lgtyp"], p["lgpla"], p["matnr"])
        a = agg.setdefault(k, dict(seq=p.get("bin_seq", ""), qty=0.0, dos=set(), stores=set()))
        a["qty"] += float(p["qty"])
        a["dos"].add(p["do_ref"])
        a["stores"].add(p["store"])
    return agg


def start(r, picklist_rows, folder_of) -> dict:
    run_id = r["run_id"]
    with _LOCK:
        j = JOBS.get(run_id)
        if j and j["state"] == "running":
            return dict(ok=False, message="Live stock check already running for this run", job=j)
        cfg = sap_push.load_config(with_secrets=True)
        env = cfg.get("live_env") or "prod"
        j = dict(run_id=run_id, state="running", env=env, started=dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S"),
                 finished="", done=0, total=0, file="", summary={}, error="")
        JOBS[run_id] = j
    threading.Thread(target=_run, args=(j, r, cfg, env, picklist_rows, folder_of), daemon=True).start()
    return dict(ok=True, job=j)


def _run(j, r, cfg, env, picklist_rows, folder_of):
    t0 = time.time()
    try:
        agg = _rows(r, picklist_rows)
        if r.get("build_stock"):                       # run built on LIVE stock: compare with that read
            closing = defaultdict(float)
            for w, t, b, m, v in r["build_stock"]:
                closing[(w, t, b, m)] += v
        else:
            closing = _closing(list(agg), r.get("asof", ""))
        live = _live(cfg, env, list(agg), j)
        stamp = dt.datetime.now()
        folder = folder_of(r["run_id"])
        name = f"LIVE_BIN_STOCK_{stamp:%Y%m%d_%H%M%S}.xlsx"
        path = os.path.join(folder, name)
        s = _write(path, r, agg, closing, live, env, stamp)
        s["seconds"] = round(time.time() - t0, 1)
        j.update(summary=s, file=name)
        with open(os.path.join(folder, name.replace(".xlsx", ".json")), "w", encoding="utf-8") as fh:
            json.dump(dict(j, state="done"), fh, indent=1)
    except Exception as e:
        traceback.print_exc()
        j["error"] = f"{type(e).__name__}: {e}"[:300]
    j["state"] = "done"
    j["finished"] = dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S")


def _write(path, r, agg, closing, live, env, stamp):
    wb = xlsxwriter.Workbook(path)
    h = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#1F3A5F", "text_wrap": True,
                       "valign": "top", "border": 1})
    txt = wb.add_format({"num_format": "@"})
    num = wb.add_format({"num_format": "#,##0;-#,##0;0"})
    neg = wb.add_format({"num_format": "#,##0;-#,##0;0", "font_color": "#B42318"})
    pos = wb.add_format({"num_format": "#,##0;-#,##0;0", "font_color": "#0F7B6C"})
    bold = wb.add_format({"bold": True, "font_size": 13})
    it = wb.add_format({"italic": True, "font_color": "#5A6676"})

    ws = wb.add_worksheet("BIN ARTICLE STOCK")
    cols = ["DC", "STORAGE TYPE", "STORAGE BIN", "BIN SEQUENCE", "ARTICLE", "PICKLIST QTY",
            f"CLOSING STOCK ({r.get('asof', '')})", f"LIVE STOCK (SAP {env.upper()} {stamp:%d-%m-%Y %H:%M})",
            "DIFFERENCE (LIVE - CLOSING)", "PORTAL DOs", "STORES"]
    ws.write_row(0, 0, cols, h)
    tot = dict(lines=0, same=0, lower=0, higher=0, cl=0.0, lv=0.0, pq=0.0, live_zero=0)
    for i, (k, a) in enumerate(agg.items(), 1):
        w, t, b, m = k
        c, l = closing.get(k, 0.0), live.get(k, 0.0)
        d = l - c
        tot["lines"] += 1
        tot["cl"] += c
        tot["lv"] += l
        tot["pq"] += a["qty"]
        tot["same" if d == 0 else "lower" if d < 0 else "higher"] += 1
        tot["live_zero"] += l == 0
        for jx, v in enumerate([w, t, b, a["seq"] or "", m]):
            ws.write_string(i, jx, str(v), txt)
        ws.write_number(i, 5, a["qty"], num)
        ws.write_number(i, 6, c, num)
        ws.write_number(i, 7, l, num)
        ws.write_number(i, 8, d, neg if d < 0 else pos if d > 0 else num)
        ws.write_string(i, 9, ", ".join(sorted(a["dos"])))
        ws.write_string(i, 10, ", ".join(sorted(a["stores"])))
    ws.set_column(0, 1, 9)
    ws.set_column(2, 4, 15)
    ws.set_column(5, 8, 16)
    ws.set_column(9, 10, 30)
    ws.set_row(0, 45)
    ws.freeze_panes(1, 0)
    ws.autofilter(0, 0, max(tot["lines"], 1), len(cols) - 1)

    sm = wb.add_worksheet("SUMMARY")
    lines = [
        ("Live bin x article stock vs closing stock - view only", bold),
        (f"Run {r['run_id']} · {r.get('file', '')} · closing stock {r.get('asof', '')} · "
         f"live SAP {env.upper()} read {stamp:%d-%m-%Y %H:%M}", it),
        ("", None),
        (f"Bin x article lines on the picklist: {tot['lines']:,}", None),
        (f"Same as closing: {tot['same']:,}   |   live lower: {tot['lower']:,}   |   live higher: {tot['higher']:,}"
         f"   |   live zero: {tot['live_zero']:,}", None),
        (f"Picklist qty {tot['pq']:,.0f}   |   closing stock {tot['cl']:,.0f}   |   live stock {tot['lv']:,.0f}   |   "
         f"difference {tot['lv'] - tot['cl']:,.0f}", None),
        ("", None),
        ("Closing stock = LQUA snapshot the picklist was built from (all quants of that bin x article).", it),
        ("Live stock = SAP LQUA available stock (VERME) at the time of this check, same bins x articles.", it),
        ("Nothing is blocked or changed - this file is for checking only.", it),
    ]
    for i, (t_, f) in enumerate(lines):
        sm.write(i, 0, t_, f) if f else sm.write(i, 0, t_)
    sm.set_column(0, 0, 130)
    sm.activate()
    wb.close()
    return dict(lines=tot["lines"], same=tot["same"], lower=tot["lower"], higher=tot["higher"],
                live_zero=tot["live_zero"], picklist_qty=round(tot["pq"]), closing=round(tot["cl"]),
                live=round(tot["lv"]), diff=round(tot["lv"] - tot["cl"]))


def last(run_id, folder_of):
    j = JOBS.get(run_id)
    if j:
        return j
    folder = folder_of(run_id)
    if not folder or not os.path.isdir(folder):
        return None
    files = sorted(f for f in os.listdir(folder) if f.startswith("LIVE_BIN_STOCK_") and f.endswith(".json"))
    return json.load(open(os.path.join(folder, files[-1]), encoding="utf-8")) if files else None


# ---------------------------------------------------------------- live quants for planning (Build picklist on LIVE stock)
ART_CHUNK = 500                 # articles per LQUA call (~0.7 s each)
BIN_CHUNK = 200                 # bins per LAGP call


def live_quants(dcs, arts, cur):
    """Bin stock for the planner straight from SAP LQUA (system = SAP connection env), same rules as the
    closing-stock query: storage types E01/E02/E03, VERME > 0, bin LAGP not removal-blocked and type F1/blank.
    Quants with a removal block, a stock category (BESTQ) or special stock (SOBKZ) are left out, as SAP
    would not pick them for a normal DO. Bin walk order still comes from ZWM_BIN_SORTING (Snowflake).
    Returns (quants, asof_text, info)."""
    from engine import Quant, norm_wdatu
    cfg = sap_push.load_config(with_secrets=True)
    env = cfg.get("env") or "prod"
    t0 = time.time()
    stamp = dt.datetime.now()
    raw, skipped = [], defaultdict(float)
    for w in dcs:
        for i in range(0, len(arts), ART_CHUNK):
            part = arts[i:i + ART_CHUNK]
            lines = [f"LGNUM = 'V2R' AND WERKS = '{w}' AND VERME > 0",
                     "AND LGTYP IN ('E01','E02','E03') AND MATNR IN ("]
            lines += [f"'{m.zfill(18)}'" + ("," if k < len(part) - 1 else ")") for k, m in enumerate(part)]
            for ww, m, t, b, v, skzua, bestq, sobkz, wd in _rfc_read(
                    cfg, env, "LQUA", ["WERKS", "MATNR", "LGTYP", "LGPLA", "VERME", "SKZUA", "BESTQ", "SOBKZ", "WDATU"], lines):
                v = float(v or 0)
                if skzua or bestq or sobkz:
                    skipped["quant blocked / stock category / special stock"] += v
                    continue
                raw.append((ww, m.lstrip("0"), t, b, v, norm_wdatu(wd)))
    # live bin master for the bins that hold stock
    bins = defaultdict(set)
    for w, m, t, b, v, _wd in raw:
        bins[t].add(b)
    lagp = {}
    for t, bs in sorted(bins.items()):
        bs = sorted(bs)
        for i in range(0, len(bs), BIN_CHUNK):
            part = bs[i:i + BIN_CHUNK]
            lines = [f"LGNUM = 'V2R' AND LGTYP = '{t}' AND LGPLA IN ("]
            lines += [f"'{b}'" + ("," if k < len(part) - 1 else ")") for k, b in enumerate(part)]
            for lt, lp, lgber, skzua, lptyp in _rfc_read(cfg, env, "LAGP", ["LGTYP", "LGPLA", "LGBER", "SKZUA", "LPTYP"], lines):
                lagp[(lt, lp)] = (lgber, skzua, lptyp)
    # bin walk order (master data, Snowflake)
    cur.execute("""select lgtyp, lgpla, min(sort) from V2RETAIL.BRONZE.ZWM_BIN_SORTING
                    where lgnum = 'V2R' and lgtyp in ('E01','E02','E03') group by 1, 2""")
    seq = {(t, b): s or "" for t, b, s in cur.fetchall()}
    quants = []
    for w, m, t, b, v, wd in sorted(raw, key=lambda x: (x[0], x[3], x[1])):
        g = lagp.get((t, b))
        if g is None:
            skipped["bin not in LAGP"] += v
            continue
        if g[1] or g[2] not in ("F1", ""):
            skipped["bin removal-blocked / not F1"] += v
            continue
        quants.append(Quant(w, m, t, b, g[0], v, seq.get((t, b), ""), wd))
    asof = ", ".join(f"{w} LIVE SAP {env.upper()} {stamp:%d-%m-%Y %H:%M}" for w in dcs)
    info = dict(env=env, read_at=stamp.strftime("%d-%m-%Y %H:%M:%S"), quants=len(quants),
                qty=round(sum(q.verme for q in quants)), seconds=round(time.time() - t0, 1),
                skipped={k: round(v) for k, v in skipped.items()})
    return quants, asof, info
