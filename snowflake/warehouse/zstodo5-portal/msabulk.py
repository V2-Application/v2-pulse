"""MSA (V02) picklist - ALL STORES at one time (user 24-11-2026: "do the same in v02 (msa) picklist process").

Twin of v01bulk.py. One bulk run = the normal store MSA picklist (msapick.py, same logic, same register, Excel per
store) for every active store, N stores in parallel. Active store = store with stock in its own MSA storage type
(warehouse SDC, SLoc 0002, LGTYP = store[1:4], HD22 -> D22; live SAP LQUA). VIEW ONLY - nothing is sent to SAP;
Push to SAP stays per picklist on /msapick.

Output (RUN_LOG/MSAPICK/BULK/<bulk id>/): BULK_<id>.json + MSA_ALL_STORES_<id>.xlsx (store summary, store x major
category, all lines, picklists, errors, notes) + ZIP of the store files.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import threading
import time
import traceback
import zipfile
from collections import Counter, OrderedDict

import xlsxwriter

import live_stock
import msapick
import pickmrp
import sap_push

OUT = os.path.join(msapick.OUT, "BULK")
BULKS: dict[str, dict] = {}
_LOCK = threading.Lock()
NOTHING = ("gives no pick",)
MAX_LINES = 1_000_000


def active_stores(cfg=None, env=None, stock="live") -> list[dict]:
    """Stores with stock in their own MSA type (live SAP, or Snowflake closing when stock="sf"): store, quants, pcs."""
    if stock == "sf":
        import sf_stock
        return sf_stock.active_stores()
    cfg = cfg or sap_push.load_config(with_secrets=True)
    env = env or cfg.get("live_env") or "prod"
    n, q = Counter(), Counter()
    for w, t, v in live_stock._rfc_read(cfg, env, "LQUA", ["WERKS", "LGTYP", "VERME"],
                                        [f"LGNUM = '{msapick.LGNUM}' AND LGORT = '0002' AND LGTYP NOT LIKE 'V%'"]):
        try:
            v = float(v or 0)
        except ValueError:
            v = 0.0
        if len(w) == 4 and t == w[1:4] and v > 0:
            n[w] += 1
            q[w] += v
    return [dict(store=w, quants=n[w], pcs=round(q[w])) for w in sorted(n)]


def _path(bid):
    return os.path.join(OUT, bid, f"BULK_{bid}.json")


def _save(b):
    os.makedirs(os.path.join(OUT, b["id"]), exist_ok=True)
    tmp = _path(b["id"]) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(b, fh, default=str)
    os.replace(tmp, _path(b["id"]))


def running():
    return next((b for b in BULKS.values() if b["state"] == "running"), None)


def start(stores, user, workers=6, stock="sf") -> dict:
    stock = "live" if stock == "live" else "sf"
    workers = max(1, min(int(workers or 6), 10))
    with _LOCK:
        r = running()
        if r:
            return dict(ok=False, message=f"All-stores run {r['id']} is still running ({r['done']}/{r['total']} stores)")
        cfg = sap_push.load_config(with_secrets=True)
        env = cfg.get("live_env") or "prod"
        allowed = {a["store"]: a for a in active_stores(cfg, env, stock)}
        as_of = ""
        if stock == "sf":
            import sf_stock
            as_of = sf_stock.as_of()
        want = [s.strip().upper() for s in (stores or []) if s and s.strip()]
        pick = [s for s in want if s in allowed] if want else sorted(allowed)
        if not pick:
            return dict(ok=False, message="No store with MSA stock selected")
        bid = f"ALL_{dt.datetime.now():%Y%m%d_%H%M%S}"
        b = dict(id=bid, kind="MSA", user=user, env=env, state="running", workers=workers, cancel=False, stock_src=stock,
                 stock_note=("Stock: Snowflake closing" + (f" (loaded {as_of} IST)" if as_of else "") + ", masters: live SAP")
                 if stock == "sf" else "Stock: live SAP",
                 started=dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S"), finished="", total=len(pick), done=0,
                 skipped=[s for s in want if s not in allowed], report="", error="",
                 stores=OrderedDict((s, dict(store=s, msa_pcs=allowed[s]["pcs"], state="waiting", jid="", error="",
                                             summary={}, file="", secs=None, started="", finished=""))
                                    for s in pick))
        BULKS[bid] = b
        _save(b)
    threading.Thread(target=_run, args=(b,), daemon=True).start()
    return dict(ok=True, bulk=view(b))


def cancel(bid) -> dict:
    b = BULKS.get(bid)
    if not b or b["state"] != "running":
        return dict(ok=False, message="This run is not running")
    b["cancel"] = True
    return dict(ok=True, message="Stopping - stores already started will finish, the rest are skipped")


def _one(b, st):
    x = b["stores"][st]
    x["state"], x["started"] = "running", dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S")
    t0 = time.time()
    res = msapick.start(st, b["user"], b.get("stock_src", "live"))
    if not res.get("ok"):
        x.update(state="error", error=res.get("message", "could not start"))
        return
    j = res["job"]
    j["bulk"] = b["id"]
    x["jid"] = j["id"]
    while j["state"] == "running":
        x["step"] = j.get("step", "")
        time.sleep(2)
    x.pop("step", None)
    x.update(summary=j.get("summary", {}), file=j.get("file", ""), secs=round(time.time() - t0, 1),
             finished=dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S"))
    if j.get("error"):
        x["error"] = j["error"]
        x["state"] = "nothing" if any(k in j["error"] for k in NOTHING) else "error"
    else:
        x["state"] = "done" if (j.get("summary") or {}).get("lines") else "nothing"
        if x["state"] == "nothing":
            x["error"] = "PICKMRP pick qty found no stock in the store MSA bins"
        msapick.JOBS.pop(j["id"], None)      # saved to its JSON; keep memory low


def _run(b):
    queue = list(b["stores"])
    qlock = threading.Lock()

    def worker():
        while True:
            with qlock:
                if b["cancel"] or not queue:
                    return
                st = queue.pop(0)
            try:
                _one(b, st)
            except Exception as e:
                traceback.print_exc()
                b["stores"][st].update(state="error", error=f"{type(e).__name__}: {e}"[:300])
            with qlock:
                b["done"] += 1
                _save(b)

    ts = [threading.Thread(target=worker, daemon=True) for _ in range(b["workers"])]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    for x in b["stores"].values():
        if x["state"] == "waiting":
            x["state"] = "skipped"
    try:
        b["state_note"] = "building report"
        b["report"] = build_report(b)
    except Exception as e:
        traceback.print_exc()
        b["error"] = f"report: {type(e).__name__}: {e}"[:300]
    b.pop("state_note", None)
    b["state"] = "cancelled" if b["cancel"] else "done"
    b["finished"] = dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S")
    _save(b)


def get(bid):
    b = BULKS.get(bid)
    if b:
        return b
    try:
        b = json.load(open(_path(bid), encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None
    if b.get("state") == "running":
        b["state"] = "interrupted"
    return b


def counts(b):
    c = Counter(x["state"] for x in b["stores"].values())
    tot = Counter()
    for x in b["stores"].values():
        for k in ("lines", "articles", "pcs", "pick_need", "bins", "picklists", "f_pcs", "p_pcs", "not_in_msa"):
            v = (x.get("summary") or {}).get(k)
            tot[k] += v if isinstance(v, (int, float)) else 0
    return dict(states=dict(c), **{k: round(v) for k, v in tot.items()})


def view(b, full=True):
    v = {k: b[k] for k in ("id", "user", "env", "state", "workers", "started", "finished", "total", "done", "skipped",
                           "report", "error", "stock_src", "stock_note") if k in b}
    v["note"] = " · ".join(x for x in (b.get("stock_note", ""), b.get("state_note", "")) if x)
    v["counts"] = counts(b)
    if full:
        v["stores"] = list(b["stores"].values())
    return v


def recent(limit=50):
    out = {b["id"]: b for b in BULKS.values()}
    if os.path.isdir(OUT):
        for d in os.listdir(OUT):
            if d not in out and os.path.isfile(_path(d)):
                b = get(d)
                if b:
                    out[d] = b
    items = sorted(out.values(), key=lambda b: b["id"], reverse=True)[:limit]
    return [view(b, full=False) for b in items]


# ---------------------------------------------------------------- consolidated report
SUM_COLS = [("store", "Store"), ("state", "Status"), ("articles", "PICKMRP articles"), ("pick_need", "PICKMRP pick need"),
            ("prepacks", "Prepacks"), ("lines", "Lines"), ("pcs", "Pick pcs"), ("bins", "Bins"), ("picklists", "Picklists"),
            ("f_pcs", "F pcs (full bin)"), ("p_pcs", "P pcs (part bin)"), ("not_in_msa", "Not found in MSA (pcs)"),
            ("not_in_msa_arts", "Not found in MSA (articles)"), ("open_today", "Open ZST_PICK today"),
            ("msa_pcs", "MSA stock pcs (LQUA)"), ("rol", "ROL"), ("days", "Days cover"), ("sale", "Sales period"),
            ("secs", "Run secs"), ("started", "Started"), ("finished", "Finished"), ("sap", "SAP PROD status"),
            ("error", "Error / note"), ("file", "Picklist file")]
STATE_TXT = {"done": "Picklist created", "nothing": "Nothing to pick", "error": "Error", "skipped": "Skipped (stopped)",
             "waiting": "Not run", "running": "Not finished"}
LINE_COLS = ["Store", "Picklist", "Pick status", "Storage type", "Bin", "Article", "Description", "MC", "MC description",
             "Major category", "Bin qty (after open picks)", "Pick qty", "Bin stock", "Bin pick %", "Status (MTVER)",
             "L/C status", "OLD/NEW", "Colour", "IROD", "Prepack"]
NO_SUM = {"rol", "days", "secs", "open_today"}


def build_report(b) -> str:
    folder = os.path.join(OUT, b["id"])
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"MSA_ALL_STORES_{b['id'][4:]}.xlsx")
    wb = xlsxwriter.Workbook(path, {"constant_memory": True})
    h = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#1F3A5F", "text_wrap": True, "valign": "top"})
    t = wb.add_format({"num_format": "@"})
    num = wb.add_format({"num_format": "#,##0.###"})
    tot = wb.add_format({"bold": True, "num_format": "#,##0", "bg_color": "#E8EEF6"})
    bold = wb.add_format({"bold": True, "font_size": 13})

    def cell(ws, i, k, v, f=None):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            ws.write_number(i, k, v, f or num)
        else:
            ws.write_string(i, k, "" if v is None else str(v), f or t)

    stores = list(b["stores"].values())
    ws = wb.add_worksheet("STORE SUMMARY")
    ws.write_row(0, 0, [c for _, c in SUM_COLS], h)
    sums = Counter()
    for i, x in enumerate(stores, 1):
        s = x.get("summary") or {}
        sap = ""
        if x.get("jid"):
            j = msapick.get(x["jid"]) or {}
            p = (j.get("sap") or {}).get("prod") or {}
            sap = f"{p.get('text', '')} {p.get('picnrs', '')}".strip()
        for k, (key, _) in enumerate(SUM_COLS):
            if key == "state":
                v = STATE_TXT.get(x["state"], x["state"])
            elif key == "sap":
                v = sap
            elif key in s:
                v = s[key]
            else:
                v = x.get(key, "")
            if key not in NO_SUM and isinstance(v, (int, float)) and not isinstance(v, bool):
                sums[key] += v
            cell(ws, i, k, v)
    r = len(stores) + 1
    ws.write_string(r, 0, "TOTAL", tot)
    ws.write_string(r, 1, f"{sum(1 for x in stores if x['state'] == 'done')} stores", tot)
    for k, (key, _) in enumerate(SUM_COLS):
        if key in sums:
            ws.write_number(r, k, round(sums[key]), tot)
    ws.set_column(0, 0, 8)
    ws.set_column(1, 1, 17)
    ws.set_column(2, len(SUM_COLS) - 4, 11)
    ws.set_column(len(SUM_COLS) - 3, len(SUM_COLS) - 1, 40)
    ws.freeze_panes(1, 1)
    ws.autofilter(0, 0, len(stores), len(SUM_COLS) - 1)

    smc = OrderedDict()
    grp_rows = []
    ws3 = wb.add_worksheet("ALL LINES")
    ws3.write_row(0, 0, LINE_COLS, h)
    n = cut = 0
    for x in stores:
        if x["state"] != "done" or not x.get("jid"):
            continue
        j = msapick.get(x["jid"]) or {}
        for g in j.get("groups", []):
            grp_rows.append([x["store"], g["grp"], g["status"], g["lines"], g["pcs"], g["bins"], g["first_bin"], g["last_bin"]])
        for l in j.get("rows", []):
            a = smc.setdefault((x["store"], l.get("maj_cat") or "(none)"), [x["store"], l.get("maj_cat") or "(none)", 0, 0, 0, 0, 0])
            a[2] += 1
            a[3] += l["pick_qty"]
            a[4] += l["pick_qty"] if l["pick_status"] == "F" else 0
            a[5] += l["pick_qty"] if l["pick_status"] == "P" else 0
            a[6] += 1 if l.get("prepack") else 0
            if n >= MAX_LINES:
                cut += 1
                continue
            n += 1
            for k, v in enumerate([x["store"], l["grp"], l["pick_status"], l["lgtyp"], l["lgpla"], l["art"], l.get("maktx", ""),
                                   l.get("matkl", ""), l.get("wgbez", ""), l.get("maj_cat", ""), l["verme"], l["pick_qty"],
                                   l.get("bin_stock"), l.get("bin_pct"), l.get("mtver", ""), l.get("zstatus", ""),
                                   l.get("type", ""), l.get("color", ""), l.get("irodc", ""), "Y" if l.get("prepack") else ""]):
                cell(ws3, n, k, v)
        del j
    for k, w in enumerate([7, 8, 8, 8, 12, 16, 34, 11, 20, 18, 11, 9, 10, 9, 10, 8, 8, 12, 10, 8]):
        ws3.set_column(k, k, w)
    ws3.freeze_panes(1, 2)
    ws3.autofilter(0, 0, max(n, 1), len(LINE_COLS) - 1)

    ws2 = wb.add_worksheet("STORE x MAJ CAT")
    ws2.write_row(0, 0, ["Store", "Major category", "Lines", "Pick pcs", "F pcs (full bin)", "P pcs (part bin)", "Prepack lines"], h)
    for i, a in enumerate(smc.values(), 1):
        for k, v in enumerate(a):
            cell(ws2, i, k, round(v, 3) if isinstance(v, float) else v)
    ws2.set_column(0, 0, 8)
    ws2.set_column(1, 1, 24)
    ws2.set_column(2, 6, 12)
    ws2.freeze_panes(1, 2)
    ws2.autofilter(0, 0, max(len(smc), 1), 6)

    ws6 = wb.add_worksheet("PICKLISTS")
    ws6.write_row(0, 0, ["Store", "Picklist", "Pick status", "Lines", "Pcs", "Bins", "First bin", "Last bin"], h)
    for i, g in enumerate(grp_rows, 1):
        for k, v in enumerate(g):
            cell(ws6, i, k, v)
    ws6.set_column(0, 7, 11)
    ws6.freeze_panes(1, 1)
    ws6.autofilter(0, 0, max(len(grp_rows), 1), 7)

    # ZWM_PICKMRPN detailed report, all stores in one sheet (27-11-2026, same as the store picklist Excel sheet)
    ws7 = wb.add_worksheet("ZWM_PICKMRPN REPORT")
    hdr7 = [hh for _, hh in pickmrp.SAP_REPORT_COLS] + pickmrp.EXTRA_COLS        # 30-11-2026 extra portal columns
    for k, w in enumerate(pickmrp.SAP_REPORT_WIDTHS + [12] * len(pickmrp.EXTRA_COLS)):
        ws7.set_column(k, k, w)
    ws7.write_row(0, 0, hdr7, h)
    pn = pcut = 0
    pmn_missing = []
    for x in stores:
        if not x.get("jid") or x["state"] not in ("done", "nothing"):
            continue
        j = msapick.get(x["jid"]) or {}
        rows = (msapick.add_extra_cols(j).get("pmn_rows") or []) if j else []
        if not rows:
            pmn_missing.append(x["store"])
        for r in rows:
            if pn >= MAX_LINES:
                pcut += 1
                continue
            pn += 1
            for k, v in enumerate(r):
                cell(ws7, pn, k, v)
        del j, rows
    ws7.freeze_panes(1, 6)
    ws7.autofilter(0, 0, max(pn, 1), len(hdr7) - 1)

    ws4 = wb.add_worksheet("ERRORS")
    ws4.write_row(0, 0, ["Store", "Status", "Message"], h)
    for i, x in enumerate([x for x in stores if x["state"] != "done"], 1):
        ws4.write_row(i, 0, [x["store"], STATE_TXT.get(x["state"], x["state"]), x.get("error", "")], t)
    ws4.set_column(0, 1, 18)
    ws4.set_column(2, 2, 120)

    c = counts(b)["states"]
    ws5 = wb.add_worksheet("NOTES")
    ws5.set_column(0, 0, 130)
    notes = [(f"MSA (V02) picklist - ALL STORES run {b['id']} - started {b['started']} by {b['user']} (SAP {b['env'].upper()})", bold),
             (f"Stores: {b['total']} selected · {c.get('done', 0)} with picklists · {c.get('nothing', 0)} nothing to pick · "
              f"{c.get('error', 0)} errors · {c.get('skipped', 0)} skipped", None),
             ("Each store = the normal Store MSA picklist (ZWM_PICKMRP pick qty -> MSA bins, F / P picklists, own Excel file, "
              "listed on /msapick). View only - nothing is sent to SAP by this run; Push to SAP per store on /msapick "
              "(SAP picklist numbers come from SAP at push).", None),
             ("Active store = store with stock in its own MSA storage type (SDC, SLoc 0002, HD22 -> D22) at the start of the run.", None),
             ((b.get("stock_note") or "Stock: live SAP") + ". Snowflake closing = BRONZE.LQUA / MARD / VBRP loaded overnight "
              "(previous day closing); masters (ZWM_* store tables, ZMC_MASTER, BOM, MARM, MAKT) and today's open picks "
              "(ZST_PICK) are always read live from SAP." if b.get("stock_src") == "sf" else "Stock: live SAP (LQUA / MARD / VBRP read per store).", None),
             ("Picklist = portal group no inside the store (F picklists by bin, 300 pcs each; all P lines = 1 picklist).", None)]
    notes.append(("ZWM_PICKMRPN REPORT = the same 67-column report as in each store picklist Excel (ALV columns of t-code "
                  "ZWM_PICKMRPN / ZVAR_ART_RATIO4), all stores one below the other (col ST CD = store). Values come from "
                  f"the portal engine, not from a SAP run. Rows: {pn:,}.", None))
    notes.append(("ZWM_PICKMRPN REPORT last 4 columns (portal, not in SAP): LAST PIECE SWEEP = qty added by the ZWM_PICKMRP "
                  "last-piece sweep (ZVAR_ART_RATIO_TEST1 only - RATIO4 / ZWM_PICKMRPN has no sweep, so its FINAL PICK is "
                  "lower); PORTAL TOTAL PICK = ZWM_PICKMRP total pick need; PICKLIST QTY (MSA BINS) = qty on the portal "
                  "picklist (sum = STORE SUMMARY Pick pcs); NOT IN MSA = need not found in the MSA bins.", None))
    if pmn_missing:
        notes.append((f"No ZWM_PICKMRPN rows for: {', '.join(pmn_missing)}", None))
    if pcut:
        notes.append((f"ZWM_PICKMRPN REPORT sheet stopped at {MAX_LINES:,} rows (Excel limit); {pcut:,} more rows are in the store files.", bold))
    if cut:
        notes.append((f"ALL LINES sheet stopped at {MAX_LINES:,} lines (Excel limit); {cut:,} more lines are in the store files.", bold))
    for i, (x, f) in enumerate(notes):
        ws5.write(i, 0, x, f) if f else ws5.write(i, 0, x)
    wb.close()
    return os.path.relpath(path, msapick.OUT)


def zip_files(b) -> str:
    path = os.path.join(OUT, b["id"], f"MSA_ALL_STORES_{b['id'][4:]}_FILES.zip")
    if not os.path.isfile(path) or b["state"] == "running":
        with zipfile.ZipFile(path + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
            for x in b["stores"].values():
                if x.get("file") and os.path.isfile(os.path.join(msapick.OUT, x["file"])):
                    z.write(os.path.join(msapick.OUT, x["file"]), os.path.basename(x["file"]))
        os.replace(path + ".tmp", path)
    return path
