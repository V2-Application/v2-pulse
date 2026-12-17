"""0005 PRD HU Inter Store Transfer module: store return HUs (SLoc 0005). Own store's need first (0005 -> 0001 at the
store), rest of the HU to the nearest store that needs it; if < pass % of the HU is needed the whole HU goes to the
nearest RDC. Need is checked at category level and against the selected budget contribution grids (size, segment, ...).
Plans: "daily" = PULSE.IST_0005_HU_PLAN + V_IST_0005_HU_ART (14:35 IST, default settings, ist_0005_hu.py); custom runs =
built here on request with the user's grid / rule selection (Desktop\\INTER STORE TRANSFER\\automation\\ist_0005_engine.py)
and kept in RUN_LOG\\IST0005\\<run>.pkl.gz. View only - nothing is posted in SAP."""
from __future__ import annotations

import datetime as dt
import gzip
import io
import json
import os
import pickle
import sys
import threading
import time
import traceback
import uuid

from openpyxl import Workbook
from openpyxl.styles import Font

import data
from ist import _sheet

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\INTER STORE TRANSFER\automation")
import ist_0005_engine as engine  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RUN_DIR = os.path.join(HERE, "RUN_LOG", "IST0005")
PLAN = "V2RETAIL.PULSE.IST_0005_HU_PLAN"
DETAIL = "V2RETAIL.PULSE.V_IST_0005_HU_ART"
TTL = 600
COLS = ["STATUS", "PLAN_RANK", "HU", "HU_DATE", "AGING_DAYS", "FROM_ST_CD", "FROM_ST_NM", "FROM_ZONE", "FROM_REGION",
        "HU_QTY", "HU_VALUE", "HU_CATS", "HU_ARTICLES", "MAIN_MAJ_CAT", "MAIN_DIV", "KEEP_QTY", "KEEP_NEED_QTY",
        "SEND_QTY", "TO_ST_CD", "TO_ST_NM", "TO_ZONE", "TO_REGION", "KM", "TO_NEED_QTY", "RDC_QTY", "RDC_CD", "RDC_KM",
        "PASS_QTY", "PASS_PCT", "REASON", "OWN_SALE_30D"]
FILTERS = {"status": "STATUS", "from": "FROM_ST_CD", "to": "TO_ST_CD", "hu": "HU", "rdc": "RDC_CD",
           "from_zone": "FROM_ZONE", "from_region": "FROM_REGION", "div": "MAIN_DIV", "maj_cat": "MAIN_MAJ_CAT"}
ART_COLS = ["HU", "DEST_TYPE", "DEST", "DEST_NM", "DEST_KM", "MAJ_CAT", "GEN_ART", "ARTICLE", "ARTICLE_DESC", "COLOR",
            "SIZE", "MRP", "QTY", "KEEP_0001_QTY", "SEND_QTY", "VALUE"]

_CACHE = {"at": 0.0, "data": None}
_RUNS: dict[str, dict] = {}       # run id -> loaded run (plan rows + articles by HU); last few only
_JOBS: dict[str, dict] = {}       # job id -> build status
_LOCK = threading.Lock()
_BUILD = threading.Lock()         # one build at a time (each reads ~1-4 M rows from Snowflake)


def _v(v):
    if isinstance(v, (dt.date, dt.datetime)):
        return v.strftime("%d-%m-%Y")
    return float(v) if v is not None and not isinstance(v, str) else v


def _q(sql, params=None):
    conn = data.connect()
    try:
        cur = conn.cursor()
        cur.execute(sql, params or ())
        return cur.fetchall()
    finally:
        conn.close()


def _sale_text(basis, f, t):
    if basis == "OFF":
        return "not used (switched off)"
    if basis == "PLAN":
        return f"plan sale {_v(f)} to {_v(t)}"
    return f"actual last 30 days sale (plan has no rows for {_v(f)} to {_v(t)})"


def settings_text(p: dict) -> str:
    grids = " + ".join(engine.GRIDS[g]["label"] for g in p["grids"]) or "category only"
    return (f"Grids: {grids} · contribution {dt.date.fromisoformat(p['month']):%b-%Y} · pass {p['pass_pct']:.0%} · "
            f"≤ {p['max_km']:.0f} km · min {p['min_qty']:.0f} pc · 30D sale {'on' if p['sale30'] else 'off'} · "
            f"regular IST {'deducted' if p['ist_deduct'] else 'not deducted'}")


# ---------------------------------------------------------------- plans: daily (Snowflake) or a custom run (file)
def load(force=False, run=None) -> dict:
    if run and run != "daily":
        return _run(run)["data"]
    with _LOCK:
        if not force and _CACHE["data"] and time.time() - _CACHE["at"] < TTL:
            return _CACHE["data"]
        raw = _q(f"SELECT {', '.join(COLS)}, CLOSING_DATE, AS_OF_DT, SALE_BASIS, SALE_FROM_DT, SALE_TO_DT FROM {PLAN} "
                 f"ORDER BY PLAN_RANK NULLS LAST, HU_QTY DESC, HU")
        res = {"cols": COLS, "rows": [[_v(v) for v in r[:-5]] for r in raw], "run": "daily",
               "closing": _v(raw[0][-5]) if raw else None, "as_of": _v(raw[0][-4]) if raw else None,
               "sale": _sale_text(*raw[0][-3:]) if raw else None,
               "settings": settings_text(engine.settings()), "label": "Daily plan (14:35 IST, default settings)",
               "loaded_at": f"{dt.datetime.now():%d-%m-%Y %H:%M}"}
        _CACHE.update(at=time.time(), data=res)
        return res


def _run(run_id: str) -> dict:
    with _LOCK:
        if run_id in _RUNS:
            return _RUNS[run_id]
    f = os.path.join(RUN_DIR, f"{os.path.basename(run_id)}.pkl.gz")
    if not os.path.exists(f):
        raise KeyError(f"Plan {run_id} not found")
    with gzip.open(f, "rb") as fh:
        saved = pickle.load(fh)
    m, info = saved["meta"], saved["info"]
    hus = saved["hus"]
    hus.sort(key=lambda h: (h["PLAN_RANK"] is None, h["PLAN_RANK"] or 0, -h["HU_QTY"], h["HU"]))
    by_hu = {}
    names = {h["TO_ST_CD"]: h["TO_ST_NM"] for h in hus if h["TO_ST_CD"]}
    for a in saved["arts"]:
        a["DEST_NM"] = names.get(a["DEST"]) if a["DEST_TYPE"] == "STORE" else None
        by_hu.setdefault(a["HU"], []).append(a)
    loaded = {"data": {"cols": COLS, "rows": [[_v(h.get(c)) for c in COLS] for h in hus], "run": run_id,
                       "closing": _v(dt.date.fromisoformat(m["closing"])) if m.get("closing") else None,
                       "as_of": _v(dt.date.fromisoformat(m["as_of"])) if m.get("as_of") else None,
                       "sale": _sale_text(m["sale_basis"], dt.date.fromisoformat(m["sale_from"]),
                                          dt.date.fromisoformat(m["sale_to"])),
                       "settings": settings_text(m["settings"]), "label": info["label"],
                       "loaded_at": info["built_at"]},
              "arts": by_hu, "status": {h["HU"]: h["STATUS"] for h in hus}}
    with _LOCK:
        _RUNS[run_id] = loaded
        for k in list(_RUNS)[:-3]:   # keep the last 3 runs in memory
            _RUNS.pop(k, None)
    return loaded


def runs() -> list[dict]:
    """Saved custom runs, newest first (summary only)."""
    out = []
    if os.path.isdir(RUN_DIR):
        for f in sorted(os.listdir(RUN_DIR), reverse=True):
            if f.endswith(".json"):
                try:
                    out.append(json.load(open(os.path.join(RUN_DIR, f), encoding="utf-8")))
                except Exception:
                    pass
    return out[:30]


def options() -> dict:
    return {"grids": [{"code": g, "label": v["label"], "match": v["match"]} for g, v in engine.GRIDS.items()],
            "months": [{"value": m, "label": f"{dt.date.fromisoformat(m):%b-%Y}"} for m in engine.MONTHS],
            "defaults": engine.settings()}


def start_build(params: dict, user: str) -> dict:
    p = engine.settings(params)            # validate before starting
    if _BUILD.locked():
        return {"ok": False, "error": "A plan is already being built - wait for it to finish"}
    jid = f"{dt.datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:6]}"
    job = {"id": jid, "status": "running", "steps": [], "user": user, "settings": settings_text(p),
           "started": f"{dt.datetime.now():%d-%m-%Y %H:%M:%S}"}
    _JOBS[jid] = job

    def work():
        with _BUILD:
            try:
                res = engine.build(p, progress=lambda s: job["steps"].append(s))
                os.makedirs(RUN_DIR, exist_ok=True)
                m = res["meta"]
                info = {"id": jid, "user": user, "built_at": f"{dt.datetime.now():%d-%m-%Y %H:%M}",
                        "settings": settings_text(p), "grids": p["grids"],
                        "label": f"{dt.datetime.now():%d-%m %H:%M} · {user} · "
                                 + (" + ".join(engine.GRIDS[g]["label"] for g in p["grids"]) or "category only")
                                 + f" · {p['pass_pct']:.0%}",
                        "summary": {k: m[k] for k in ("hus", "qty", "keep_qty", "send_qty", "rdc_qty")},
                        "outcomes": m["outcomes"], "seconds": m["seconds"]}
                with gzip.open(os.path.join(RUN_DIR, f"{jid}.pkl.gz"), "wb") as fh:
                    pickle.dump({"meta": m, "info": info, "hus": res["hus"], "arts": res["arts"]}, fh)
                json.dump(info, open(os.path.join(RUN_DIR, f"{jid}.json"), "w", encoding="utf-8"))
                job.update(status="done", info=info)
            except Exception as e:
                traceback.print_exc()
                job.update(status="error", error=f"{type(e).__name__}: {e}")

    threading.Thread(target=work, daemon=True).start()
    return {"ok": True, "job": job}


def job(jid: str) -> dict | None:
    return _JOBS.get(jid)


def hu_articles(hu: str, run=None) -> list[dict]:
    if run and run != "daily":
        return [{c: _v(a.get(c)) for c in ART_COLS} for a in _run(run)["arts"].get(hu, [])]
    rows = _q(f"SELECT {', '.join(ART_COLS)} FROM {DETAIL} WHERE HU = %s ORDER BY DEST_TYPE, MAJ_CAT, ARTICLE", (hu,))
    return [dict(zip(ART_COLS, [_v(v) for v in r])) for r in rows]


def _filtered(args) -> list[dict]:
    d = load(run=args.get("run"))
    idx = {c: i for i, c in enumerate(d["cols"])}
    want = {col: {v.strip().upper() for v in args.get(key, "").split(",") if v.strip()} for key, col in FILTERS.items()}
    return [dict(zip(d["cols"], r)) for r in d["rows"]
            if all(not vals or str(r[idx[col]] or "").upper() in vals for col, vals in want.items())]


P_COLS = [("PLAN RANK", "PLAN_RANK"), ("OUTCOME", "STATUS"), ("HU", "HU"), ("HU DATE", "HU_DATE"),
          ("AGING DAYS", "AGING_DAYS"), ("FROM STORE", "FROM_ST_CD"), ("FROM STORE NAME", "FROM_ST_NM"),
          ("FROM ZONE", "FROM_ZONE"), ("FROM REGION", "FROM_REGION"), ("HU QTY", "HU_QTY"), ("HU VALUE", "HU_VALUE"),
          ("CATEGORIES", "HU_CATS"), ("ARTICLES", "HU_ARTICLES"), ("MAIN MAJ CAT", "MAIN_MAJ_CAT"),
          ("MAIN DIV", "MAIN_DIV"), ("KEEP AT OWN STORE 0005>0001", "KEEP_QTY"), ("OWN STORE NEED", "KEEP_NEED_QTY"),
          ("SEND TO STORE QTY", "SEND_QTY"), ("TO STORE", "TO_ST_CD"), ("TO STORE NAME", "TO_ST_NM"),
          ("TO ZONE", "TO_ZONE"), ("KM", "KM"), ("TO STORE NEED", "TO_NEED_QTY"), ("SEND TO RDC QTY", "RDC_QTY"),
          ("RDC", "RDC_CD"), ("RDC KM (approx)", "RDC_KM"), ("NEEDED QTY", "PASS_QTY"), ("NEEDED %", "PASS_PCT"),
          ("OWN STORE 30D SALE (HU cats)", "OWN_SALE_30D"), ("NOTE", "REASON")]
A_COLS = [("FROM STORE", "FROM_ST_CD"), ("HU", "HU"), ("OUTCOME", "STATUS"), ("DEST TYPE", "DEST_TYPE"),
          ("DESTINATION", "DEST"), ("DEST NAME", "DEST_NM"), ("KM", "DEST_KM"), ("MAJ CAT", "MAJ_CAT"),
          ("GEN ART", "GEN_ART"), ("ARTICLE", "ARTICLE"), ("DESCRIPTION", "ARTICLE_DESC"), ("COLOR", "COLOR"),
          ("SIZE", "SIZE"), ("MRP", "MRP"), ("HU QTY", "QTY"), ("KEEP 0005>0001", "KEEP_0001_QTY"),
          ("SEND QTY", "SEND_QTY"), ("VALUE", "VALUE")]


def export_xlsx(args) -> tuple[bytes, str]:
    run = args.get("run") or "daily"
    hus = _filtered(args)
    d = load(run=run)
    wb = Workbook()
    ws = wb.active
    ws.title = "NOTES"
    used = [f"{k} = {args.get(k)}" for k in FILTERS if args.get(k)]
    picking = bool(args.get("from") or args.get("to") or args.get("hu"))
    tot = {s: [0, 0.0] for s in ("KEEP AT STORE", "KEEP + SEND TO STORE", "SEND TO STORE", "SEND TO RDC")}
    for h in hus:
        tot.setdefault(h["STATUS"], [0, 0.0])
        tot[h["STATUS"]][0] += 1
        tot[h["STATUS"]][1] += h["HU_QTY"]
    for line in [["0005 PRD HU - INTER STORE TRANSFER"],
                 ["Plan", d["label"]], ["Settings", d["settings"]],
                 ["Data", f"0005 HU closing {d['closing']}, store stock / MBQ {d['as_of']}"],
                 ["30-day sale used", d["sale"]],
                 ["Downloaded", f"{dt.datetime.now():%d-%m-%Y %H:%M}"], ["Filters", "; ".join(used) or "none (all stores)"],
                 [], ["Outcome", "HUs", "HU qty"], *[[s, n, q] for s, (n, q) in tot.items()], [],
                 ["Rules"],
                 ["HU never split", "Every HU is kept whole or sent whole (user 23-10-2026); plans built before 23-10 can show KEEP + SEND TO STORE"],
                 ["1. Own store first", "Own store keeps MBQ + next 30 days sale (as in Inter Store Transfer): if its need (MBQ + 30D sale - stock - pipeline) >= pass % of the HU, the WHOLE HU stays (0005 -> 0001)"],
                 ["Grid check", "Need also checked against each selected budget contribution grid (size, price segment, ...): grid target = category target x contribution of the article's value - stock - pipeline of that value; a piece counts only within its category need and every selected grid's need (a store x category without the grid, or a value not in it, skips that grid; XXL read as 2XL)"],
                 ["Vendor (all divisions)", "Budget vendor contribution: kids BUDGET_CONT_ST_MAJ_VND_CONT_KIDS (+ BUDGET_CONT_KIDS where missing), men / ladies BUDGET_CONT_LADIES_AND_MENS, GM BUDGET_CONT_GM; against the article merge vendor code"],
                 ["MVGR (all divisions)", "Budget display-MVGR contribution (BUDGET_CONT_ST_MAJ_MENS_LADIES + _KIDS_GM) against the article macro MVGR - Men, Ladies, Kids and GM"],
                 ["Combined grids", "Size x MVGR (all divisions) / Size x Micro MVGR (all divisions; micro = kids micro contribution, else budget micro MVGR display plan qty share): need of the exact cell = category target x both contributions - stock - pipeline of that cell, nearest piece; else either grid alone"],
                 ["2. Nearest store", "Else the WHOLE HU goes to the nearest operating store within the km limit that alone needs >= pass % of it"],
                 ["3. Else RDC", "If neither the own store nor a store within the km limit needs >= pass % of the HU, the WHOLE HU goes to the nearest RDC"],
                 ["Short", "MBQ (budget display qty) - stock (0001+0002+0006+0017) - pipeline - regular Inter Store Transfer qty in"],
                 ["RDC", "DH24 / DW01 by straight-line distance (approx coordinates from PIN code)"],
                 ["Scope", "HU-packed 0005 stock only; loose 0005 stock not included"],
                 ["Posting", "View only - do the 0005 -> 0001 posting and the transfers in SAP"],
                 [], ["HU ARTICLE sheet", "Included when a from store, to store or HU is filtered" if picking
                      else "Filter a from store / to store to get the HU x article picking sheet"]]:
        ws.append(line)
    ws["A1"].font = Font(bold=True, size=13)
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 100
    _sheet(wb, "HU PLAN", hus, P_COLS)
    if picking and hus:
        keys = sorted({h["HU"] for h in hus})
        arts = []
        if run == "daily":
            cols = [c for _, c in A_COLS if c not in ("STATUS", "FROM_ST_CD")]
            for i in range(0, len(keys), 1000):
                part = keys[i:i + 1000]
                rows = _q(f"SELECT FROM_ST_CD, STATUS, {', '.join(cols)} FROM {DETAIL} WHERE HU IN "
                          f"({', '.join(['%s'] * len(part))}) ORDER BY FROM_ST_CD, HU, DEST_TYPE, MAJ_CAT, ARTICLE",
                          tuple(part))
                arts += [dict(zip(["FROM_ST_CD", "STATUS"] + cols, [_v(v) for v in r])) for r in rows]
        else:
            r = _run(run)
            for hu in keys:
                arts += [{**a, "STATUS": r["status"].get(hu)} for a in r["arts"].get(hu, [])]
        _sheet(wb, "HU ARTICLE", arts, A_COLS)
    buf = io.BytesIO()
    wb.save(buf)
    tag = "-".join(args.get(k).replace(",", "+") for k in ("from", "to", "hu") if args.get(k)) or "ALL"
    runtag = "" if run == "daily" else f"_RUN{run[-6:]}"
    return buf.getvalue(), f"0005_HU_INTER_STORE_TRANSFER{runtag}_{tag}_{dt.datetime.now():%Y%m%d_%H%M}.xlsx"
