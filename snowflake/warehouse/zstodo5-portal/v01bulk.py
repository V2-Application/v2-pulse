"""V01 picklist - ALL STORES at one time (user 24-11-2026: "create picklist for all store at a time, separate t_code,
report also").

One bulk run = the normal store V01 picklist (v01pick.py, same logic, same picklist number series, same register and
Excel per store) run for every active store, N stores in parallel. Active store = store with V01 stock in warehouse
SDC (LQUA LGTYP V01, live SAP). VIEW ONLY - nothing is sent to SAP; Send to SAP stays per picklist on /v01pick.

Output per bulk run (RUN_LOG/V01PICK/BULK/<bulk id>/):
  BULK_<id>.json                    store list + per-store result (picklist no, summary, error)
  V01_ALL_STORES_<id>.xlsx          consolidated report: store summary, store x major category, all lines, errors, notes
  per-store picklist files stay in RUN_LOG/V01PICK/<date>/ (ZIP download of all of them)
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
import sap_push
import v01pick

OUT = os.path.join(v01pick.OUT, "BULK")
BULKS: dict[str, dict] = {}
_LOCK = threading.Lock()
NOTHING = ("No V01 stock", "has no trading")      # store had nothing to pick -> not an error
MAX_LINES = 1_000_000                              # Excel sheet limit


def active_stores(cfg=None, env=None) -> list[dict]:
    """Stores with V01 stock in SDC (live SAP): store, quants, pcs."""
    cfg = cfg or sap_push.load_config(with_secrets=True)
    env = env or cfg.get("live_env") or "prod"
    n, q = Counter(), Counter()
    for w, v in live_stock._rfc_read(cfg, env, "LQUA", ["WERKS", "VERME"], [f"LGNUM = '{v01pick.LGNUM}' AND LGTYP = 'V01'"]):
        try:
            v = float(v or 0)
        except ValueError:
            v = 0.0
        if v > 0 and len(w) == 4:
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


def start(stores, user, workers=6) -> dict:
    workers = max(1, min(int(workers or 6), 10))
    with _LOCK:
        r = running()
        if r:
            return dict(ok=False, message=f"All-stores run {r['id']} is still running ({r['done']}/{r['total']} stores)")
        cfg = sap_push.load_config(with_secrets=True)
        env = cfg.get("live_env") or "prod"
        act = active_stores(cfg, env)
        allowed = {a["store"]: a for a in act}
        want = [s.strip().upper() for s in (stores or []) if s and s.strip()]
        pick = [s for s in want if s in allowed] if want else sorted(allowed)
        if not pick:
            return dict(ok=False, message="No store with V01 stock selected")
        bid = f"ALL_{dt.datetime.now():%Y%m%d_%H%M%S}"
        b = dict(id=bid, user=user, env=env, state="running", workers=workers, cancel=False,
                 started=dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S"), finished="", total=len(pick), done=0,
                 skipped=[s for s in want if s not in allowed], report="", error="",
                 stores=OrderedDict((s, dict(store=s, v01_pcs=allowed[s]["pcs"], state="waiting", jid="", pick_no="",
                                             error="", summary={}, file="", secs=None, started="", finished=""))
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
    res = v01pick.start(st, b["user"])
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
    x.update(pick_no=j.get("pick_no", ""), summary=j.get("summary", {}), file=j.get("file", ""),
             has_msa=j.get("has_msa"), secs=round(time.time() - t0, 1),
             finished=dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S"))
    if j.get("error"):
        x["error"] = j["error"]
        x["state"] = "nothing" if any(k in j["error"] for k in NOTHING) else "error"
    else:
        x["state"] = "done"
        v01pick.JOBS.pop(j["id"], None)      # saved to its JSON; keep memory low over 400+ stores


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
    if b.get("state") == "running":      # portal restarted during the run
        b["state"] = "interrupted"
    return b


def counts(b):
    c = Counter(x["state"] for x in b["stores"].values())
    tot = Counter()
    for x in b["stores"].values():
        for k in ("hus", "lines", "articles", "pcs", "to_0001", "to_msa"):
            tot[k] += (x.get("summary") or {}).get(k) or 0
    return dict(states=dict(c), **{k: round(v) for k, v in tot.items()})


def view(b, full=True):
    v = {k: b[k] for k in ("id", "user", "env", "state", "workers", "started", "finished", "total", "done", "skipped",
                           "report", "error") if k in b}
    v["note"] = b.get("state_note", "")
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
SUM_COLS = [("store", "Store"), ("state", "Status"), ("pick_no", "Picklist no"), ("has_msa", "Store has MSA"),
            ("hus", "HUs"), ("lines", "Lines"), ("articles", "Articles"), ("pcs", "V01 pcs (trading)"),
            ("to_0001", "To 0001 (display)"), ("to_msa", "To MSA"), ("no_hu", "V01 without HU"),
            ("deliveries", "Deliveries"), ("pm_need", "PICKMRP need (V01 articles)"), ("pm_arts", "PICKMRP articles"),
            ("msa_bins", "MSA bins"), ("new_bins", "Empty bins given"), ("no_bin", "Lines w/o MSA bin"),
            ("aged30", "Pcs older 30 days"), ("excl_pcs", "Left out pcs (non-trading)"), ("v01_pcs", "V01 pcs (all, LQUA)"),
            ("secs", "Run secs"), ("started", "Started"), ("finished", "Finished"), ("error", "Error / note"),
            ("file", "Picklist file")]
STATE_TXT = {"done": "Picklist created", "nothing": "Nothing to pick", "error": "Error", "skipped": "Skipped (stopped)",
             "waiting": "Not run", "running": "Not finished"}
LINE_COLS = ["Store", "Picklist no", "HU", "Article", "EAN", "Description", "Major category", "V01 qty", "To 0001 (display)",
             "To MSA", "MSA bin", "Why", "HU packed qty", "Delivery", "GR document(s)", "GR date", "Age (days)",
             "PICKMRP pick qty (article)", "0001 stock (live)", "Flag"]


def build_report(b) -> str:
    folder = os.path.join(OUT, b["id"])
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"V01_ALL_STORES_{b['id'][4:]}.xlsx")
    wb = xlsxwriter.Workbook(path, {"constant_memory": True})
    h = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#1F3A5F", "text_wrap": True, "valign": "top"})
    t = wb.add_format({"num_format": "@"})
    num = wb.add_format({"num_format": "#,##0"})
    tot = wb.add_format({"bold": True, "num_format": "#,##0", "bg_color": "#E8EEF6"})
    bold = wb.add_format({"bold": True, "font_size": 13})

    def cell(ws, i, k, v, f=None):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            ws.write_number(i, k, v, f or num)
        else:
            ws.write_string(i, k, "" if v is None else str(v), f or t)

    stores = list(b["stores"].values())
    # 1 store summary (with totals row)
    ws = wb.add_worksheet("STORE SUMMARY")
    ws.write_row(0, 0, [c for _, c in SUM_COLS], h)
    sums = Counter()
    for i, x in enumerate(stores, 1):
        s = x.get("summary") or {}
        for k, (key, _) in enumerate(SUM_COLS):
            if key == "state":
                v = STATE_TXT.get(x["state"], x["state"])
            elif key == "has_msa":
                v = "" if x.get("has_msa") is None else ("yes" if x["has_msa"] else "no")
            elif key in s:
                v = s[key]
                if isinstance(v, (int, float)):
                    sums[key] += v
            else:
                v = x.get(key, "")
                if key == "v01_pcs" and isinstance(v, (int, float)):
                    sums[key] += v
            cell(ws, i, k, v)
    r = len(stores) + 1
    ws.write_string(r, 0, "TOTAL", tot)
    ws.write_string(r, 1, f"{sum(1 for x in stores if x['state'] == 'done')} picklists", tot)
    for k, (key, _) in enumerate(SUM_COLS):
        if key in sums:
            ws.write_number(r, k, round(sums[key]), tot)
    ws.set_column(0, 0, 8)
    ws.set_column(1, 1, 17)
    ws.set_column(2, 2, 13)
    ws.set_column(3, len(SUM_COLS) - 4, 11)
    ws.set_column(len(SUM_COLS) - 2, len(SUM_COLS) - 1, 45)
    ws.freeze_panes(1, 1)
    ws.autofilter(0, 0, len(stores), len(SUM_COLS) - 1)

    # 2 + 3 read each store's saved run once: store x major category + all lines
    smc = OrderedDict()
    ws3 = wb.add_worksheet("ALL LINES")
    ws3.write_row(0, 0, LINE_COLS, h)
    n = 0
    cut = 0
    for x in stores:
        if x["state"] != "done" or not x.get("jid"):
            continue
        j = v01pick.get(x["jid"]) or {}
        seen = set()
        for l in j.get("rows", []):
            a = smc.setdefault((x["store"], l.get("mc") or "(none)"), [x["store"], l.get("mc") or "(none)", 0, 0, 0, 0, 0])
            a[2] += 1
            if l["art"] not in seen:
                seen.add(l["art"])
                a[3] += l.get("mbq") or 0
            a[4] += l["qty"]
            a[5] += l["to_0001"]
            a[6] += l["to_msa"]
            if n >= MAX_LINES:
                cut += 1
                continue
            n += 1
            for k, v in enumerate([x["store"], x["pick_no"], l["hu"], l["art"], l.get("ean", ""), l.get("desc", ""), l.get("mc", ""),
                                   l["qty"], l["to_0001"], l["to_msa"], l.get("bin", ""), l.get("why", ""), l.get("hu_qty"),
                                   l.get("dlv", ""), l.get("gr", ""), l.get("wdatu", ""),
                                   l["age"] if l.get("age") is not None else "", l.get("mbq"), l.get("st0001"), l.get("flag", "")]):
                cell(ws3, n, k, v)
        del j
    for k, w in enumerate([7, 12, 14, 15, 12, 36, 18, 8, 9, 8, 12, 44, 9, 12, 14, 10, 7, 9, 9, 12]):
        ws3.set_column(k, k, w)
    ws3.freeze_panes(1, 2)
    ws3.autofilter(0, 0, max(n, 1), len(LINE_COLS) - 1)

    ws2 = wb.add_worksheet("STORE x MAJ CAT")
    ws2.write_row(0, 0, ["Store", "Major category", "Lines", "PICKMRP pick qty (V01 articles)", "V01 qty", "To 0001", "To MSA"], h)
    for i, a in enumerate(smc.values(), 1):
        for k, v in enumerate(a):
            cell(ws2, i, k, round(v, 3) if isinstance(v, float) else v)
    ws2.set_column(0, 0, 8)
    ws2.set_column(1, 1, 24)
    ws2.set_column(2, 6, 12)
    ws2.freeze_panes(1, 2)
    ws2.autofilter(0, 0, max(len(smc), 1), 6)

    ws4 = wb.add_worksheet("ERRORS")
    ws4.write_row(0, 0, ["Store", "Status", "Message"], h)
    bad = [x for x in stores if x["state"] not in ("done",)]
    for i, x in enumerate(bad, 1):
        ws4.write_row(i, 0, [x["store"], STATE_TXT.get(x["state"], x["state"]), x.get("error", "")], t)
    ws4.set_column(0, 1, 18)
    ws4.set_column(2, 2, 120)

    c = counts(b)["states"]
    ws5 = wb.add_worksheet("NOTES")
    ws5.set_column(0, 0, 130)
    notes = [(f"V01 picklist - ALL STORES run {b['id']} - started {b['started']} by {b['user']} (SAP {b['env'].upper()})", bold),
             (f"Stores: {b['total']} selected · {c.get('done', 0)} picklists created · {c.get('nothing', 0)} nothing to pick · "
              f"{c.get('error', 0)} errors · {c.get('skipped', 0)} skipped", None),
             ("Each store = the normal Store V01 picklist (same logic, same picklist number series, own Excel file, "
              "listed in the /v01pick register). View only - nothing is sent to SAP by this run; Send to SAP per picklist on /v01pick.", None),
             ("Active store = store with V01 stock in warehouse SDC (LQUA storage type V01) at the start of the run.", None),
             ("Nothing to pick = V01 holds no trading APP / GM / MKT article (only carry bags, consumables, etc.).", None)]
    if cut:
        notes.append((f"ALL LINES sheet stopped at {MAX_LINES:,} lines (Excel limit); {cut:,} more lines are in the store files.", bold))
    for i, (x, f) in enumerate(notes):
        ws5.write(i, 0, x, f) if f else ws5.write(i, 0, x)
    wb.close()
    return os.path.relpath(path, v01pick.OUT)


def zip_files(b) -> str:
    """All per-store picklist Excel files of the run in one ZIP (built once, cached)."""
    path = os.path.join(OUT, b["id"], f"V01_ALL_STORES_{b['id'][4:]}_FILES.zip")
    if not os.path.isfile(path) or b["state"] == "running":
        with zipfile.ZipFile(path + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
            for x in b["stores"].values():
                if x.get("file") and os.path.isfile(os.path.join(v01pick.OUT, x["file"])):
                    z.write(os.path.join(v01pick.OUT, x["file"]), os.path.basename(x["file"]))
        os.replace(path + ".tmp", path)
    return path
