"""Store MSA picklist ("V02") - picklist MSA bin -> 0001 display with the ZWM_PICKMRP logic (user 20-11-2026).

Store MSA = the store's own storage type in warehouse SDC = last 3 characters of the store (HD22 -> D22), called "V02".
Same chain as SAP t-code ZWM_PICKMRP:
  1 pick qty per article  = ZVAR_ART_RATIO_TEST1 GET_DATA + FORM PICK (pickmrp.py, mode "tcode": MSA stock is pickable,
                            V01 only counts as stock) -> GT_UPLOAD8 (article, qty, IROD, status R-L / N-L / MIX, colour,
                            L/C status, OLD/NEW); prepacks as MATNR1 x PPC3 packs, other articles x PLQ1.
  2 bins + picklists      = ZSDC_STORE_PICKLIST1 (R4, read 20-11-2026):
      LQUA SDC / store / SLoc 0002 of the upload articles, ONLY the store MSA type (user 20-11-2026; SAP takes every
      non-V type) and no bin DIRECT-HU,
      quants by bin; today's open picks (ZST_PICK ERDAT = today: PICK_QTY - PICKED_QTY) taken off each quant;
      the article qty is taken bin by bin (lowest bin first) until it is met;
      pick status per bin: picked qty / bin stock x 100 >= 20 (P_AVG) -> F (full bin) else P (part bin);
      picklist numbers: F lines by bin, a new picklist after a bin once 300 pcs (COUNT) are reached; all P lines = 1 picklist.
  3 Push to SAP           = RFC Z_MSA_PICKLIST_SAVE (FG ZWM_MSA_PICK1, TR S4DK929528): numbers from ZWM_PICK/01,
                            MODIFY ZST_PICK + ZST_PICK1, ZZMARC MTVER / IROD of F articles - as SAVE_DATA of the t-code.
One difference: lines of the same bin x article in one picklist are added up (SAP's MODIFY would keep only the last quant).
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
from decimal import Decimal

import xlsxwriter

import live_stock
import pickmrp
import sap_push

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "RUN_LOG", "MSAPICK")
INDEX = os.path.join(OUT, "_register.json")
SAP_CFG = os.path.join(HERE, "config", "msa_sap.json")
LGNUM = "SDC"
P_AVG = 20          # ZSDC_STORE_PICKLIST1 P_AVG default: bin pick % for status F
COUNT = 300         # ZSDC_STORE_PICKLIST1 COUNT default: pcs per F picklist
SAP_TEXT = {"S": "Saved in SAP", "T": "Check OK (test)", "E": "Error"}
JOBS: dict[str, dict] = {}
_LOCK = threading.Lock()
_IDX_LOCK = threading.Lock()
_SAP_BUSY: set = set()


def _f(v):
    try:
        return float(str(v).replace(",", "").strip() or 0)
    except ValueError:
        return 0.0


def _read(cfg, env, table, fields, lines):
    return live_stock._rfc_read(cfg, env, table, fields, lines)


def _in(cfg, env, table, fields, head, col, values, size=60):
    out, values = [], list(values)
    for i in range(0, len(values), size):
        part = values[i:i + size]
        lines = [f"{head} AND {col} IN (" if head else f"{col} IN ("]
        lines += [f"'{v}'" + ("," if k < len(part) - 1 else ")") for k, v in enumerate(part)]
        out += _read(cfg, env, table, fields, lines)
    return out


def sap_cfg() -> dict:
    c = dict(env="dev", fm="Z_MSA_PICKLIST_SAVE")
    try:
        c.update(json.load(open(SAP_CFG, encoding="utf-8")))
    except FileNotFoundError:
        pass
    return c


def start(store, user, stock="live") -> dict:
    store = re.sub(r"[^A-Z0-9]", "", str(store or "").upper())
    if len(store) != 4:
        return dict(ok=False, message="Enter the 4-character store code, e.g. HD22")
    with _LOCK:
        if any(j["state"] == "running" and j["store"] == store for j in JOBS.values()):
            return dict(ok=False, message=f"An MSA picklist for {store} is already running")
        cfg = sap_push.load_config(with_secrets=True)
        env = cfg.get("live_env") or "prod"
        now = dt.datetime.now()
        jid = f"{store}_{now:%Y%m%d_%H%M%S}"
        j = dict(id=jid, store=store, msa=store[1:4], env=env, user=user, state="running", step="starting",
                 started=now.strftime("%d-%m-%Y %H:%M:%S"), finished="", summary={}, rows=[], groups=[], file="",
                 error="", sap={}, stock_src=("sf" if stock == "sf" else "live"))
        JOBS[jid] = j
    threading.Thread(target=_run, args=(j, cfg, env), daemon=True).start()
    return dict(ok=True, job=j)


def _run(j, cfg, env):
    t0 = time.time()
    st = j["store"]
    try:
        # 1 ZWM_PICKMRP pick qty (pure t-code: MSA pickable, V01 counted only)
        sfs = j.get("stock_src") == "sf"
        d = pickmrp.load(cfg, env, st, step=lambda x: j.__setitem__("step", x), stock=j.get("stock_src", "live"))
        j["step"] = "PICKMRP: ratio engine"
        pm = pickmrp.compute(d, "tcode")
        src = {}
        for r in pm["rows"]:
            src.setdefault(r["matnr1"] or r["matnr"], r)
        upload = OrderedDict()                       # GT_UPLOAD8, unpadded article -> line
        for a, x in pm["pick"].items():
            r = src.get(a, {})
            upload[a] = dict(matnr=a, menge=float(x["qty"]), irodc=str(x.get("irod") or "")[:12],
                             mtver=str(x.get("status") or "")[:4], color=str(r.get("color") or "")[:18],
                             zstatus=str(x.get("zstatus") or "")[:10], type=str(r.get("type") or "")[:3],
                             prepack=bool(x.get("prepack")))
        if not upload:
            raise RuntimeError(f"ZWM_PICKMRP gives no pick for store {st} (display / ROL met everywhere)")
        # 2 MSA quants of the upload articles (ZSDC_STORE_PICKLIST1 GET_LQUA_DATA)
        j["step"] = f"reading MSA bins of {len(upload):,} articles"
        quants = []
        if sfs:                                        # Snowflake closing stock (30-11-2026)
            src_q = [x for x in d["sf_quants"] if x[1].lstrip("0") in upload]
        else:
            src_q = _in(cfg, env, "LQUA", ["LQNUM", "MATNR", "LGTYP", "LGPLA", "VERME", "MEINS", "CHARG"],
                        f"LGNUM = '{LGNUM}' AND WERKS = '{st}' AND LGORT = '0002'", "MATNR",
                        [a.zfill(18) if a.isdigit() else a for a in upload], 60)
        for lq, m, t, b, v, me, ch in src_q:
            if t != j["msa"] or b == "DIRECT-HU":      # user 20-11: stock only from the store MSA type (HD22 -> D22)
                continue
            quants.append(dict(lqnum=lq, matnr_sap=m, art=m.lstrip("0"), lgtyp=t, lgpla=b, verme=_f(v), meins=me, charg=ch))
        quants.sort(key=lambda q: (q["lgpla"], q["art"], q["lqnum"]))
        # bin stock for the F / P rule: all quants of those bins (every article)
        j["step"] = "reading bin stock"
        bins = sorted({(q["lgtyp"], q["lgpla"]) for q in quants})
        bin_stk = defaultdict(float)
        src_b = ([(t, b, v) for _, _, t, b, v, _, _ in d["sf_quants"]] if sfs else
                 _in(cfg, env, "LQUA", ["LGTYP", "LGPLA", "VERME"],
                     f"LGNUM = '{LGNUM}' AND WERKS = '{st}' AND LGORT = '0002'", "LGPLA", sorted({b for _, b in bins}), 60))
        for t, b, v in src_b:
            if (t, b) in set(bins) and _f(v) > 0:
                bin_stk[(t, b)] += _f(v)
        # today's open picks (ZST_PICK ERDAT = today)
        j["step"] = "reading today's open picklists"
        open_q = defaultdict(float)
        for m, b, pq, pd in _read(cfg, env, "ZST_PICK", ["MATNR", "LGPLA", "PICK_QTY", "PICKED_QTY"],
                                  [f"WERKS = '{st}' AND ERDAT = '{dt.date.today():%Y%m%d}'"]):
            open_q[(m.lstrip("0"), b)] += _f(pq) - _f(pd)
        # 3 allocate bin by bin (PREPARE_DATA)
        left = {a: u["menge"] for a, u in upload.items()}
        lines = []
        for q in quants:
            v = q["verme"]
            k = (q["art"], q["lgpla"])
            if k in open_q:
                v -= open_q[k]
                if v <= 0:
                    continue
            if left.get(q["art"], 0) <= 0:
                continue
            take = min(left[q["art"]], v)
            left[q["art"]] -= take
            if take <= 0:
                continue
            u = upload[q["art"]]
            lines.append(dict(art=q["art"], matnr_sap=q["matnr_sap"], lgtyp=q["lgtyp"], lgpla=q["lgpla"], verme=v,
                              pick_qty=take, meins=q["meins"], charg=q["charg"], irodc=u["irodc"], mtver=u["mtver"],
                              color=u["color"], zstatus=u["zstatus"], type=u["type"], prepack=u["prepack"]))
        # pick status per bin (CALCULATATE_PER)
        bin_pick = defaultdict(float)
        for l in lines:
            bin_pick[(l["lgtyp"], l["lgpla"])] += l["pick_qty"]
        for l in lines:
            b = (l["lgtyp"], l["lgpla"])
            l["bin_stock"] = bin_stk.get(b, 0.0)
            l["bin_pct"] = round(bin_pick[b] / l["bin_stock"] * 100, 1) if l["bin_stock"] else 0.0
            l["pick_status"] = "F" if l["bin_stock"] and l["bin_pct"] >= P_AVG else "P"
        # same bin x article -> one line
        agg = OrderedDict()
        for l in lines:
            k = (l["pick_status"], l["lgpla"], l["art"])
            if k in agg:
                agg[k]["pick_qty"] += l["pick_qty"]
                agg[k]["verme"] += l["verme"]
            else:
                agg[k] = dict(l)
        lines = list(agg.values())
        # 4 picklist groups (SAVE_DATA): F by bin, new picklist after a bin once COUNT pcs are reached; P = one picklist
        f_lines = sorted([l for l in lines if l["pick_status"] == "F"], key=lambda l: (l["lgpla"], l["art"]))
        p_lines = sorted([l for l in lines if l["pick_status"] == "P"], key=lambda l: (l["lgpla"], l["art"]))
        grp, cum = 1, 0.0
        for i, l in enumerate(f_lines):
            l["grp"] = grp
            cum += l["pick_qty"]
            last_of_bin = i == len(f_lines) - 1 or f_lines[i + 1]["lgpla"] != l["lgpla"]
            if last_of_bin and cum >= COUNT and i < len(f_lines) - 1:
                grp, cum = grp + 1, 0.0
        pgrp = (grp + 1) if f_lines else 1
        for l in p_lines:
            l["grp"] = pgrp
        lines = f_lines + p_lines
        # 5 descriptions (MAKT, T023T)
        j["step"] = "article descriptions"
        arts = sorted({l["matnr_sap"] for l in lines})
        mk = {m.lstrip("0"): t for m, t in _in(cfg, env, "MAKT", ["MATNR", "MAKTX"], "SPRAS = 'E'", "MATNR", arts, 80)}
        mara = d["mara"]
        mkl = sorted({mara.get(l["art"], {}).get("matkl", "") for l in lines} - {""})
        wg = {k: t for k, t in _in(cfg, env, "T023T", ["MATKL", "WGBEZ"], "SPRAS = 'E'", "MATKL", mkl, 80)} if mkl else {}
        zmc = d["zmc"]
        for l in lines:
            a = mara.get(l["art"], {})
            l["maktx"] = mk.get(l["art"], "")
            l["matkl"] = a.get("matkl", "")
            l["wgbez"] = wg.get(l["matkl"], "")
            l["maj_cat"] = (zmc.get(l["matkl"]) or {}).get("maj_cat", "")
        groups = []
        for g in sorted({l["grp"] for l in lines}):
            gl = [l for l in lines if l["grp"] == g]
            groups.append(dict(grp=g, status=gl[0]["pick_status"], lines=len(gl), pcs=sum(l["pick_qty"] for l in gl),
                               bins=len({l["lgpla"] for l in gl}), first_bin=gl[0]["lgpla"], last_bin=gl[-1]["lgpla"]))
        short = {a: v for a, v in left.items() if v > 0}
        s = dict(articles=len(upload), pick_need=sum(u["menge"] for u in upload.values()),
                 prepacks=sum(1 for u in upload.values() if u["prepack"]), lines=len(lines),
                 pcs=sum(l["pick_qty"] for l in lines), bins=len({l["lgpla"] for l in lines}), picklists=len(groups),
                 f_pcs=sum(l["pick_qty"] for l in lines if l["pick_status"] == "F"),
                 p_pcs=sum(l["pick_qty"] for l in lines if l["pick_status"] == "P"),
                 not_in_msa=sum(short.values()), not_in_msa_arts=len(short), open_today=round(sum(open_q.values()), 3),
                 rol=pm["rol"], days=pm["days"], sale=f"{pm['sale_from']}-{pm['sale_to']}", secs=round(time.time() - t0, 1),
                 stock_src="Snowflake closing" if sfs else "Live SAP")
        d.pop("sf_quants", None)
        j["upload"] = [dict(u, short=round(left.get(a, 0), 3)) for a, u in upload.items()]
        j["pm_rows"] = [{k: (float(r.get(k)) if isinstance(r.get(k), Decimal) else r.get(k, ""))
                         for k, _ in pickmrp.DETAIL_COLS} for r in pm["rows"]]
        j["pmn_rows"] = pickmrp.build_sap_report(cfg, env, d)
        add_extra_cols(j)                                              # 30-11-2026 portal picklist columns          # ZWM_PICKMRPN = ZVAR_ART_RATIO4 logic          # ZWM_PICKMRPN report (23-11-2026)
        j["summary"], j["rows"], j["groups"] = s, lines, groups
        stamp = dt.datetime.now()
        j["finished"] = stamp.strftime("%d-%m-%Y %H:%M:%S")
        folder = os.path.join(OUT, stamp.strftime("%Y-%m-%d"))
        os.makedirs(folder, exist_ok=True)
        j["file"] = os.path.relpath(os.path.join(folder, f"MSA_PICKLIST_{st}_{stamp:%Y%m%d_%H%M%S}.xlsx"), OUT)
        _write(os.path.join(OUT, j["file"]), j)
        j["state"] = "done"
        j["step"] = "done"
        _save(j)
        return
    except Exception as e:
        traceback.print_exc()
        j["error"] = f"{type(e).__name__}: {e}"[:300]
    j["state"] = "done"
    j["step"] = "done"
    j["finished"] = dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S")


def add_extra_cols(j):
    """30-11-2026 (user): append LAST PIECE SWEEP / PORTAL TOTAL PICK / PICKLIST QTY (MSA BINS) / NOT IN MSA to every
    ZWM_PICKMRPN report row (store x variant), from this run's own PICKMRP calc (pm_rows), upload and picklist lines.
    Sweep + total = per variant (pm_rows f42 / flist4). Picklist qty + not-in-MSA = per picked article: on the variant
    row, or for a prepack on the first report row of that prepack. Sum of PICKLIST QTY = STORE SUMMARY Pick pcs."""
    rows = j.get("pmn_rows") or []
    if not rows:
        return j
    n0 = len(pickmrp.SAP_REPORT_COLS)
    a = lambda v: str(v or "").strip().lstrip("0")

    def f(v):
        try:
            return float(v or 0)
        except (TypeError, ValueError):
            return 0.0
    sweep, total = {}, {}
    for r in j.get("pm_rows") or []:
        m = a(r.get("matnr"))
        sweep[m] = sweep.get(m, 0.0) + f(r.get("f42"))
        total[m] = total.get(m, 0.0) + f(r.get("flist4"))
    picked, short = {}, {}
    for l in j.get("rows") or []:
        picked[a(l.get("art"))] = picked.get(a(l.get("art")), 0.0) + f(l.get("pick_qty"))
    for u in j.get("upload") or []:
        short[a(u.get("matnr"))] = f(u.get("short"))
    i_var, i_pp = 5, 8                                  # VARIANT, PRE-PACK
    var_rows = {a(r[i_var]) for r in rows}
    used = set()
    for r in rows:
        del r[n0:]
        v, pp = a(r[i_var]), a(r[i_pp])
        key = v if v in picked or v in short else (pp if pp and pp not in var_rows and pp not in used else "")
        if key and key != v:
            used.add(key)
        r += [round(sweep.get(v, 0.0), 3), round(total.get(v, 0.0), 3),
              round(picked.get(key, 0.0), 3) if key else 0.0, round(short.get(key, 0.0), 3) if key else 0.0]
    return j


def _save(j):
    with _IDX_LOCK:
        folder = os.path.join(OUT, os.path.dirname(j["file"]))
        with open(os.path.join(folder, f"MSAPICK_{j['id']}.json"), "w", encoding="utf-8") as fh:
            json.dump(j, fh, default=str)
        idx = _index()
        row = dict(id=j["id"], store=j["store"], started=j["started"], finished=j["finished"], user=j["user"],
                   summary=j["summary"], file=j["file"], sap=j.get("sap", {}), error=j.get("error", ""))
        idx[:] = [r for r in idx if r["id"] != j["id"]] + [row]
        tmp = INDEX + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(idx, fh, default=str)
        os.replace(tmp, INDEX)


_IDX = None


def _index():
    global _IDX
    if _IDX is None:
        try:
            _IDX = json.load(open(INDEX, encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            _IDX = []
    return _IDX


def get(jid):
    j = JOBS.get(jid)
    if j:
        return j
    for root, _, files in os.walk(OUT):
        if f"MSAPICK_{jid}.json" in files:
            return json.load(open(os.path.join(root, f"MSAPICK_{jid}.json"), encoding="utf-8"))
    return None


def recent(store="", limit=200):
    store = (store or "").strip().upper()
    with _IDX_LOCK:
        rows = list(_index())
    seen = {r["id"] for r in rows}
    rows += [dict(id=j["id"], store=j["store"], started=j["started"], finished=j.get("finished", ""), user=j["user"],
                  summary=j.get("summary", {}), state=j["state"], error=j.get("error", ""), sap=j.get("sap", {}))
             for j in list(JOBS.values()) if j["id"] not in seen]
    rows = [r for r in rows if not store or r["store"] == store]
    rows.sort(key=lambda r: dt.datetime.strptime(r["started"], "%d-%m-%Y %H:%M:%S"), reverse=True)
    return rows[:limit]


def _q(v):
    return round(float(v or 0), 3)


def sap_payload(j, by):
    items = [dict(grp=int(l["grp"]), lgnum=LGNUM, lgtyp=l["lgtyp"], lgpla=l["lgpla"], lgort="0002", matnr=l["matnr_sap"],
                  maktx=str(l.get("maktx") or "")[:40], matkl=str(l.get("matkl") or "")[:9],
                  wgbez=str(l.get("wgbez") or "")[:20], verme=_q(l["verme"]), pick_qty=_q(l["pick_qty"]),
                  meins=l.get("meins") or "", charg=l.get("charg") or "", color=l["color"], zstatus=l["zstatus"],
                  type=l["type"], irodc=l["irodc"], mtver=l["mtver"], pick_status=l["pick_status"])
             for l in j.get("rows", [])]
    return dict(portal_no=j["id"][:40], werks=j["store"], sent_by=str(by)[:40], items=items)


def send_sap(jid, by, test=False) -> dict:
    j = get(jid)
    if not j or j.get("state") != "done" or j.get("error") or not j.get("rows"):
        return dict(ok=False, message="Only a finished picklist with lines can be pushed")
    c = sap_cfg()
    env = c["env"]
    prev = (j.get("sap") or {}).get(env) or {}
    if prev.get("status") == "S" and not test:
        return dict(ok=True, already=True, sap=prev, message=f"Already in SAP {env.upper()}: picklist {prev.get('picnrs')}")
    if jid in _SAP_BUSY:
        return dict(ok=False, message="Already pushing this picklist - wait a moment")
    _SAP_BUSY.add(jid)
    try:
        cfg = sap_push.load_config(with_secrets=True)
        cfg.update(env=env, fm=c["fm"], mode="rfc_proxy")
        t0 = time.time()
        try:
            out = sap_push._call(cfg, sap_payload(j, by), test)
        except Exception as e:
            traceback.print_exc()
            out = dict(status="E", msg=f"{type(e).__name__}: {e}"[:300])
        res = dict(status=out.get("status") or "E", msg=str(out.get("msg") or "")[:300], picnrs=out.get("picnrs") or "",
                   lines=out.get("lines"), env=env, test=bool(test), by=by,
                   at=dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S"), secs=round(time.time() - t0, 1))
        res["text"] = SAP_TEXT.get(res["status"], res["status"])
        if not test:
            j.setdefault("sap", {})[env] = res
            if jid in JOBS:
                JOBS[jid]["sap"] = j["sap"]
            _save(j)
        return dict(ok=res["status"] in ("S", "T"), sap=res, message=f"{res['text']}: {res['msg']}")
    finally:
        _SAP_BUSY.discard(jid)


def _write(path, j):
    wb = xlsxwriter.Workbook(path)
    h = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#1F3A5F", "text_wrap": True, "valign": "top"})
    t = wb.add_format({"num_format": "@"})
    num = wb.add_format({"num_format": "#,##0.###"})

    def sheet(name, cols, rows, widths):
        ws = wb.add_worksheet(name)
        ws.write_row(0, 0, cols, h)
        for i, r in enumerate(rows, 1):
            for k, v in enumerate(r):
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    ws.write_number(i, k, v, num)
                else:
                    ws.write_string(i, k, "" if v is None else str(v), t)
        for k, w in enumerate(widths):
            ws.set_column(k, k, w)
        ws.freeze_panes(1, 1)
        ws.autofilter(0, 0, max(len(rows), 1), len(cols) - 1)

    rows = j["rows"]
    sheet("PICKLIST BIN-WISE",
          ["Picklist", "Pick status", "Storage type", "Bin", "Article", "Description", "MC", "MC description",
           "Major category", "Bin qty (after open picks)", "Pick qty", "Bin stock", "Bin pick %", "Status (MTVER)",
           "L/C status", "OLD/NEW", "Colour", "IROD", "Prepack"],
          [[r["grp"], r["pick_status"], r["lgtyp"], r["lgpla"], r["art"], r["maktx"], r["matkl"], r["wgbez"], r["maj_cat"],
            r["verme"], r["pick_qty"], r["bin_stock"], r["bin_pct"], r["mtver"], r["zstatus"], r["type"], r["color"],
            r["irodc"], "Y" if r["prepack"] else ""] for r in rows],
          [9, 8, 8, 12, 16, 34, 11, 20, 18, 12, 9, 10, 9, 10, 8, 8, 12, 10, 8])
    sheet("PICKLISTS", ["Picklist", "Pick status", "Lines", "Pcs", "Bins", "First bin", "Last bin"],
          [[g["grp"], g["status"], g["lines"], g["pcs"], g["bins"], g["first_bin"], g["last_bin"]] for g in j["groups"]],
          [9, 10, 8, 10, 8, 12, 12])
    sheet("PICKMRP UPLOAD (GT_UPLOAD8)", ["Article", "Pick qty", "Prepack", "Status (MTVER)", "L/C status", "OLD/NEW",
                                          "Colour", "IROD", "Not found in MSA"],
          [[u["matnr"], u["menge"], "Y" if u["prepack"] else "", u["mtver"], u["zstatus"], u["type"], u["color"], u["irodc"],
            u["short"]] for u in j["upload"]], [16, 9, 8, 10, 8, 8, 12, 10, 12])
    sheet("PICKMRP CALC", [hh for _, hh in pickmrp.DETAIL_COLS],
          [[r.get(k, "") for k, _ in pickmrp.DETAIL_COLS] for r in j["pm_rows"]], [14] * len(pickmrp.DETAIL_COLS))
    if j.get("pmn_rows"):
        pickmrp.add_sap_report_sheet(wb, j["pmn_rows"])
    ws = wb.add_worksheet("NOTES")
    ws.set_column(0, 0, 130)
    notes = [f"Store MSA (V02) picklist {j['store']} - MSA type {j['msa']} - run {j['finished']} by {j['user']}",
             "Pick qty per article = ZWM_PICKMRP (ZVAR_ART_RATIO_TEST1) with its masters, MSA stock pickable, V01 counted only.",
             f"Bins = ZSDC_STORE_PICKLIST1: LQUA SDC SLoc 0002, only MSA type {j['msa']} (no DIRECT-HU), today's open ZST_PICK qty taken off, "
             "lowest bin first.",
             f"Pick status F = bin pick % >= {P_AVG} (full bin), else P. F picklists split after a bin at {COUNT} pcs; all P = one picklist.",
             "Push to SAP = Z_MSA_PICKLIST_SAVE: picklist numbers ZWM_PICK/01, ZST_PICK + ZST_PICK1, ZZMARC MTVER / IROD."]
    for i, n in enumerate(notes):
        ws.write(i, 0, n)
    wb.close()
