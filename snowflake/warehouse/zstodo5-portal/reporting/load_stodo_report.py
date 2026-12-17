"""ZSTODO5 portal -> business review data in Snowflake (user 2026-11-11).

GOLD.ZSTODO5_DO_DAILY   one row per portal DO of every run POSTED to SAP PRD (+ SAP uploader DOs from PRD ZPORTAL_DO_LOG),
                        with STO / DO / TO, live SAP DO qty + PGI status, and the bin / article split of failures.
GOLD.ZSTODO5_GAP_LINES  one row per allocation line (store x article) of those runs: allocation -> STO (stock cap)
                        -> picklist (DO planned) -> created in SAP, each gap with its reason.
Sources: portal RUN_LOG (result.json.gz + SAP_POST_*.json, env PROD only) and live SAP PRD via the RFC proxy
(ZPORTAL_DO_LOG, LIKP, LIPS). Run: python reporting/load_stodo_report.py   (Windows task ZSTODO5-Report-Load)."""
import datetime as dt
import glob
import gzip
import json
import os
import sys
from collections import defaultdict




HERE = os.path.dirname(os.path.abspath(__file__))
PORTAL = os.path.dirname(HERE)
sys.path.insert(0, PORTAL)
import data          # noqa: E402
import sap_push      # noqa: E402
from live_stock import _rfc_read   # noqa: E402

LOG = os.path.join(PORTAL, "RUN_LOG")
ENV = "prod"
STATUS = {"S": "CREATED", "W": "DO CREATED - TO FAILED", "D": "CREATED (RE-POST)", "E": "FAILED - NOT CREATED"}
RANK = {"S": 4, "W": 3, "D": 2, "E": 1}
TMP = f"_NEW_{os.getpid()}"                      # 13-11: per-process staging tables (parallel loads duplicated rows)
LOCK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "load_stodo_report.lock")
AGAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "load_stodo_report.again")


def _d(s):
    """'11-11-2026 09:07:53' -> (date, 'HH:MM')."""
    try:
        x = dt.datetime.strptime(s, "%d-%m-%Y %H:%M:%S")
        return x.date(), x.strftime("%H:%M")
    except Exception:
        return None, ""


def portal_runs():
    """Runs with at least one PRD POST: (folder, result, [post jsons])."""
    out = []
    folders = sorted({os.path.dirname(f) for f in glob.glob(os.path.join(LOG, "*", "*", "SAP_POST_*.json"))})
    for fo in folders:
        posts = []
        for f in sorted(glob.glob(os.path.join(fo, "SAP_POST_*.json"))):
            j = json.load(open(f, encoding="utf-8"))
            if (j.get("env") or "").lower() == ENV:
                posts.append(j)
        if posts and os.path.exists(os.path.join(fo, "result.json.gz")):
            out.append((fo, json.load(gzip.open(os.path.join(fo, "result.json.gz"))), posts))
    return out


def batch_map():
    """run_id -> portal batch label, same rule as the portal DO log (sap_push.do_log): runs with any SAP_POST_*.json,
    numbered per run date in date/time order -> 'Batch n · dd-mm HH:MM · file'."""
    import csv
    path = os.path.join(LOG, "run_log.csv")
    if not os.path.exists(path):
        return {}
    rows = list(csv.DictReader(open(path, newline="", encoding="utf-8-sig")))
    key = lambda r: r.get("date", "")[6:10] + r.get("date", "")[3:5] + r.get("date", "")[0:2] + r.get("time", "")
    out, day_no = {}, {}
    for run in sorted(rows, key=key):
        fo = os.path.join(LOG, run.get("folder", ""))
        if not run.get("folder") or not os.path.isdir(fo) or not glob.glob(os.path.join(fo, "SAP_POST_*.json")):
            continue
        day_no[run.get("date", "")] = n = day_no.get(run.get("date", ""), 0) + 1
        out[run["run_id"]] = f"Batch {n} · {run.get('date', '')[:5]} {run.get('time', '')[:5]} · {run.get('file', '')}"
    return out


def best_results(posts):
    """Best result per portal DO over all PRD posts of a run (S > W > D > E); a re-post never hides a creation."""
    best = {}
    for j in posts:
        when = j.get("finished") or j.get("started") or ""
        for x in j.get("results") or []:
            cur = best.get(x["pdo"])
            if cur and x["status"] == "D" and cur["status"] in ("S", "W"):
                continue
            if cur is None or RANK.get(x["status"], 0) >= RANK.get(cur["status"], 0):
                best[x["pdo"]] = dict(x, posted=when, user=j.get("user", ""))
    return best


def sap_rows(cfg, table, fields, key, values, prefix=""):
    out = []
    vals = sorted({v for v in values if v})
    for i in range(0, len(vals), 60):
        part = vals[i:i + 60]
        lines = ([prefix] if prefix else []) + [f"{key} IN ("] + \
            [f"'{v}'" + ("," if k < len(part) - 1 else ")") for k, v in enumerate(part)]
        out += _rfc_read(cfg, ENV, table, fields, lines)
    return out


def main():
    cfg = sap_push.load_config(with_secrets=True)
    stamp = dt.datetime.now().strftime("%d-%m-%Y %H:%M")
    do_rows, gap_rows = [], []
    plan_art = defaultdict(lambda: dict(q=0.0, bins=set()))     # (run_id, portal DO, article) -> picklist qty + bins
    bmap = batch_map()
    run_meta = {}

    # ---------------- portal runs posted to PRD
    runs = portal_runs()
    best_by_run = {r["run_id"]: best_results(posts) for fo, r, posts in runs}
    # 16-11 user: actual remark per SAP-failed portal DO (who / what emptied the bin, listing, timeout ...)
    import fail_remarks
    remarks = fail_remarks.build(cfg, _rfc_read, ENV, runs, best_by_run)
    for (rid, pdo), rem in remarks.items():           # proxy timeout but SAP log says created -> count as created
        if rem.get("created"):
            x = best_by_run[rid][pdo]
            best_by_run[rid][pdo] = dict(x, status=rem["created"][0], ebeln=rem["created"][1], vbeln=rem["created"][2],
                                         msg="Created in SAP (ZPORTAL_DO_LOG) - portal got HTTP 524 timeout")
    for fo, r, posts in runs:
        best = best_by_run[r["run_id"]]
        run_date, _ = _d(posts[0].get("finished") or posts[0].get("started") or "")
        run_meta[r["run_id"]] = dict(bs=r.get("build_stock") or [], date=run_date)
        for d in r.get("deliveries", []):
            if d["do_ref"] == "-":
                continue
            x = best.get(d["do_ref"]) or {}
            st = x.get("status", "")
            f = sap_push.split_fields(st, x.get("msg", ""))
            pdate, ptime = _d(x["posted"]) if x else (None, "")
            do_rows.append(dict(
                POST_DATE=pdate or run_date, POST_TIME=ptime, SOURCE="PORTAL", RUN_ID=r["run_id"], BATCH=bmap.get(r["run_id"], r["run_id"]), FILE=r["file"],
                ALLOC_NO=d.get("alloc_n", ""), ALLOC_DATE=d.get("alloc_d", ""), DC=d["lifnr"], STORE=d["store"],
                HUB=d["plant"] if d["plant"] != d["store"] else "", PORTAL_DO=d["do_ref"], DO_GROUP=d["section"],
                PLAN_QTY=float(d["qty"]), PLAN_ARTICLES=d["articles"], PLAN_BINS=d["bins"], PLAN_LINES=d["to_items"],
                STATUS_CODE=st or "N", STATUS=STATUS.get(st, "NOT SENT"), CREATED="Y" if st in ("S", "W", "D") else "N",
                STO=x.get("ebeln") or "", SAP_DO=x.get("vbeln") or "", SAP_TO=str(x.get("tanum") or "").lstrip("0"),
                ISSUE_TYPE=f["err_type"], ISSUE_BIN=f["bin"], ISSUE_ARTICLE=f["article"], ISSUE_PLANT=f["plant"],
                NEED_QTY=f["need"] if f["need"] != "" else None, AVAIL_QTY=f["avail"] if f["avail"] != "" else None,
                SAP_MESSAGE=(x.get("msg") or "")[:500], POSTED_BY=x.get("user", ""),
                FAIL_CATEGORY=(remarks.get((r["run_id"], d["do_ref"])) or {}).get("category", "") if st == "E" else "",
                FAIL_REMARK=(remarks.get((r["run_id"], d["do_ref"])) or {}).get("remark", "") if st == "E" else "",
                FAIL_TAKEN_BY=(remarks.get((r["run_id"], d["do_ref"])) or {}).get("taken_by", "") if st == "E" else ""))
        # allocation line -> STO -> picklist -> SAP
        created_do = {k for k, v in best.items() if v["status"] in ("S", "W", "D")}
        failed_do = {k: v for k, v in best.items() if v["status"] == "E"}
        plan_by_line = defaultdict(lambda: defaultdict(float))
        for p in r.get("picks", []):
            if not p["dropped"]:
                plan_by_line[(p["sto_no"], p["ebelp"])][p["do_ref"]] += float(p["qty"])
                pa = plan_art[(r["run_id"], p["do_ref"], str(p["matnr"]).lstrip("0"))]
                pa["q"] += float(p["qty"])
                pa["bins"].add(p.get("lgpla") or "")
        for ln in r.get("sto_lines", []):
            dos = plan_by_line.get((ln["sto_no"], ln["ebelp"]), {})
            planned = sum(dos.values())
            created = sum(q for k, q in dos.items() if k in created_do)
            fail_q = sum(q for k, q in dos.items() if k in failed_do)
            fail_types = sorted({sap_push.split_fields("E", failed_do[k].get("msg", ""))["err_type"]
                                 for k in dos if k in failed_do})
            req, sto_q = float(ln["req_qty"]), float(ln["sto_qty"])
            gap_rows.append(dict(
                RUN_DATE=run_date, RUN_ID=r["run_id"], BATCH=bmap.get(r["run_id"], r["run_id"]), FILE=r["file"], DC=ln["lifnr"], STORE=ln["store"],
                HUB=ln["plant"] if ln["plant"] != ln["store"] else "", ALLOC_NO=ln.get("alloc_n", ""),
                ALLOC_DATE=ln.get("alloc_d", ""), ARTICLE=ln["matnr"], ALLOC_QTY=req, STO_QTY=sto_q,
                PLANNED_QTY=planned, CREATED_QTY=created,
                GAP_NO_STOCK=max(req - sto_q, 0.0), GAP_NOT_PLANNED=max(sto_q - planned, 0.0),
                GAP_SAP_FAILED=fail_q, GAP_NOT_SENT=max(planned - created - fail_q, 0.0),
                GAP_TOTAL=max(req - created, 0.0),
                PLAN_REASON=(ln.get("reason") or "below min DO size / pack") if sto_q - planned > 0 else "",
                SAP_FAIL_REASON=", ".join(t for t in fail_types if t), PORTAL_DOS=", ".join(sorted(dos))[:300],
                SAP_FAIL_CATEGORY=", ".join(sorted({remarks[(r["run_id"], k)]["category"] for k in dos
                                                    if k in failed_do and (r["run_id"], k) in remarks})),
                SAP_FAIL_REMARK=" | ".join(f"{k}: " + remarks[(r["run_id"], k)]["remark"] for k in sorted(dos)
                                           if k in failed_do and (r["run_id"], k) in remarks)[:4000]))
        # allocation lines that never reached an STO (no stock in pick bins at all)
        for s in r.get("short", []):
            if not str(s.get("reason", "")).startswith("no stock"):
                continue
            req = float(s["req_qty"])
            gap_rows.append(dict(
                RUN_DATE=run_date, RUN_ID=r["run_id"], BATCH=bmap.get(r["run_id"], r["run_id"]), FILE=r["file"], DC=s["lifnr"], STORE=s["store"],
                HUB=s["plant"] if s["plant"] != s["store"] else "", ALLOC_NO=s.get("alloc_n", ""),
                ALLOC_DATE=s.get("alloc_d", ""), ARTICLE=s["matnr"], ALLOC_QTY=req, STO_QTY=0.0,
                PLANNED_QTY=0.0, CREATED_QTY=0.0, GAP_NO_STOCK=req, GAP_NOT_PLANNED=0.0, GAP_SAP_FAILED=0.0,
                GAP_NOT_SENT=0.0, GAP_TOTAL=req, PLAN_REASON="", SAP_FAIL_REASON="", PORTAL_DOS="",
                SAP_FAIL_CATEGORY="", SAP_FAIL_REMARK=""))

    # ---------------- SAP uploader DOs (ZSTODO_BINWISE) are NOT reported - user 11-11: Pulse shows portal DOs only.
    # Set INCLUDE_UPLOADER = True to add them back from SAP ZPORTAL_DO_LOG.
    INCLUDE_UPLOADER = False
    zl = _rfc_read(cfg, ENV, "ZPORTAL_DO_LOG", ["RUN_ID", "PDO", "STORE", "PLANT", "DC", "DOGRP", "EBELN", "VBELN",
                                                 "TANUM", "STATUS", "PUSER", "ERDAT", "ERZET"],
                   ["MANDT = '600'"]) if INCLUDE_UPLOADER else []
    portal_ids = {r["RUN_ID"] for r in do_rows}
    for run, pdo, store, plant, dcx, grp, ebeln, vbeln, tanum, st, puser, erdat, erzet in zl:
        if run in portal_ids:
            continue
        do_rows.append(dict(
            POST_DATE=dt.datetime.strptime(erdat, "%Y%m%d").date() if erdat.strip("0") else None,
            POST_TIME=f"{erzet[:2]}:{erzet[2:4]}" if erzet else "", SOURCE="SAP UPLOADER", RUN_ID=run, BATCH="SAP UPLOADER", FILE="",
            ALLOC_NO="", ALLOC_DATE="", DC=dcx, STORE=store, HUB=plant if plant != store else "", PORTAL_DO=pdo,
            DO_GROUP=grp, PLAN_QTY=None, PLAN_ARTICLES=None, PLAN_BINS=None, PLAN_LINES=None, STATUS_CODE=st,
            STATUS=STATUS.get(st, st), CREATED="Y" if st in ("S", "W", "D") else "N", STO=ebeln, SAP_DO=vbeln,
            SAP_TO=tanum.lstrip("0"), ISSUE_TYPE="", ISSUE_BIN="", ISSUE_ARTICLE="", ISSUE_PLANT="", NEED_QTY=None,
            AVAIL_QTY=None, SAP_MESSAGE="", POSTED_BY=puser))

    # ---------------- live SAP DO qty + PGI
    dos = [r["SAP_DO"] for r in do_rows if r["SAP_DO"]]
    likp = {v: (wb, wa, ed, ez) for v, wb, wa, ed, ez in
            sap_rows(cfg, "LIKP", ["VBELN", "WBSTK", "WADAT_IST", "ERDAT", "ERZET"], "VBELN", dos)}
    qty = defaultdict(float)
    art_q = defaultdict(float)                                   # (SAP DO, article) -> DO qty (LIPS)
    for v, q, m, posnr, uecha in sap_rows(cfg, "LIPS", ["VBELN", "LFIMG", "MATNR", "POSNR", "UECHA"], "VBELN", dos):
        # 13-11: skip HU packaging lines (POSNR 9xxxxx, e.g. material 22 crate) and batch-split sub-items (UECHA)
        if posnr.strip().startswith("9") or (uecha or "").strip("0 "):
            continue
        qty[v] += float(q or 0)
        art_q[(v, m.strip().lstrip("0"))] += float(q or 0)
    # ---------------- 13-11: split deliveries. DW01 loading splits a portal DO with VLSPS: the loaded lines move to a
    # NEW delivery (same STO) that is PGI'd; only the not-loaded lines stay on the portal DO. All deliveries of the STO
    # come from EKBE (BEWTP L); the extra ones are added to the portal DO (qty, PGI, delivery list, who split).
    sto_of = {r["STO"].zfill(10): r["SAP_DO"] for r in do_rows if r["SAP_DO"] and r["STO"]}
    split_of = defaultdict(set)                                   # portal SAP DO -> split deliveries
    for e, b_ in sap_rows(cfg, "EKBE", ["EBELN", "BELNR"], "EBELN", list(sto_of), prefix="BEWTP = 'L' AND"):
        d0, d1 = sto_of.get(e.strip()), b_.strip()
        if d0 and d1 and d1 != d0:
            split_of[d0].add(d1)
    extra = sorted({d for s_ in split_of.values() for d in s_})
    xlk = {v: (wb, wa, en) for v, wb, wa, en in
           sap_rows(cfg, "LIKP", ["VBELN", "WBSTK", "WADAT_IST", "ERNAM"], "VBELN", extra)} if extra else {}
    xq = defaultdict(float)
    xart = defaultdict(float)
    for v, q, m, posnr, uecha in (sap_rows(cfg, "LIPS", ["VBELN", "LFIMG", "MATNR", "POSNR", "UECHA"], "VBELN", extra)
                                  if extra else []):
        if posnr.strip().startswith("9") or (uecha or "").strip("0 "):
            continue
        xq[v] += float(q or 0)
        xart[(v, m.strip().lstrip("0"))] += float(q or 0)
    owner = {d: d0 for d0, ds_ in split_of.items() for d in ds_}   # split delivery -> portal DO
    for (v, m), q in xart.items():                                  # article qty of the splits counts on the portal DO
        if v in owner and v in xlk:
            art_q[(owner[v], m)] += q
    print(f"split deliveries: {len(extra)} on {len(split_of)} portal DOs, qty {sum(xq.values()):.0f}", flush=True)

    def d8(x):
        x = (x or "").strip()
        return dt.datetime.strptime(x, "%Y%m%d").date() if x.strip("0") else None
    for r in do_rows:
        v = r["SAP_DO"]
        wb, wa, ed, ez = likp.get(v, ("", "", "", ""))
        ed, ez = (ed or "").strip(), (ez or "").strip()
        r["DO_DATE"] = d8(ed)                                          # SAP DO created on (LIKP)
        r["DO_TIME"] = f"{ez[:2]}:{ez[2:4]}:{ez[4:6]}" if len(ez) >= 6 else ""
        sp = sorted(d for d in split_of.get(v, ()) if d in xlk)
        orig = qty.get(v, 0.0) if v in likp else 0.0
        sq = sum(xq.get(d, 0.0) for d in sp)
        r["ORIG_DO_QTY"] = orig if v else None
        r["SPLIT_QTY"] = sq
        r["SPLIT_DOS"] = ", ".join(sp)[:500]
        r["SPLIT_BY"] = ", ".join(sorted({xlk[d][2].strip() for d in sp}))[:200]
        r["SAP_DO_QTY"] = (orig + sq) if v else None
        pgi_q = (orig if wb == "C" else 0.0) + sum(xq.get(d, 0.0) for d in sp if xlk[d][0] == "C")
        r["PGI_QTY"] = pgi_q if v else None
        dates = [x for x in [d8(wa)] + [d8(xlk[d][1]) for d in sp] if x]
        r["PGI_DATE"] = max(dates) if dates else None
        if not v:
            r["PGI_STATUS"] = ""
        elif v not in likp and not sp:
            r["PGI_STATUS"] = "DO DELETED"
        elif r["SAP_DO_QTY"] and pgi_q >= r["SAP_DO_QTY"]:
            r["PGI_STATUS"] = "PGI DONE"
        elif pgi_q > 0:
            r["PGI_STATUS"] = "PARTLY PGI"
        else:
            r["PGI_STATUS"] = "PGI PENDING"
        r["LOADED_AT"] = stamp
    for g in gap_rows:
        g["LOADED_AT"] = stamp
    # 13-11 user: deleted DOs back IN the report (status DO DELETED, own DELETED_QTY, kept out of the difference)
    for r in do_rows:
        r["DELETED_QTY"] = r["PLAN_QTY"] if r["PGI_STATUS"] == "DO DELETED" else 0.0

    # ---------------- DO list article-wise (user 12-11): per portal DO x article, picklist qty (portal) vs SAP DO qty (LIPS live)
    plan_idx = defaultdict(dict)
    for (run, pdo, m), pa in plan_art.items():
        plan_idx[(run, pdo)][m] = pa
    sap_idx = defaultdict(dict)
    for (v, m), q in art_q.items():
        sap_idx[v][m] = q
    art_rows = []
    for r in do_rows:
        pl = plan_idx.get((r["RUN_ID"], r["PORTAL_DO"]), {})
        sq = sap_idx.get(r["SAP_DO"], {}) if r["SAP_DO"] else {}
        for m in sorted(set(pl) | set(sq)):
            pa = pl.get(m)
            art_rows.append(dict(RUN_ID=r["RUN_ID"], PORTAL_DO=r["PORTAL_DO"], SAP_DO=r["SAP_DO"], ARTICLE=m,
                                 ART_PLAN_QTY=pa["q"] if pa else 0.0,
                                 ART_DO_QTY=sq.get(m, 0.0) if r["SAP_DO"] else None,
                                 ART_BINS=", ".join(sorted(b for b in pa["bins"] if b))[:300] if pa else "",
                                 LOADED_AT=stamp))

    # ---------------- user 12-11: refresh DO STATUS ONLY. TO vs picked + bin impact are frozen: their tables
    # are kept as is and the DO rows keep their last TO/picked/bin values. Set DO_STATUS_ONLY = False to restore.
    DO_STATUS_ONLY = True
    if DO_STATUS_ONLY:
        pick_rows, bin_rows = [], []
        keep = ["TO_QTY", "PICKED_QTY", "PICK_STATUS", "PICKER", "PICK_START", "PICK_END",
                "BINS_TOUCHED", "BINS_EMPTY_AFTER", "BINS_LEFT_LT5", "BINS_TO_LT5"]
        old = {}
        oc = data.connect()
        ocur = oc.cursor()
        ocur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
        ocur.execute("USE WAREHOUSE COMPUTE_WH")
        ocur.execute("select SAP_DO, " + ", ".join(f'"{c}"' for c in keep) + " from V2RETAIL.GOLD.ZSTODO5_DO_DAILY where SAP_DO <> ''")
        for row in ocur.fetchall():
            old[row[0]] = dict(zip(keep, row[1:]))
        oc.close()
        for r in do_rows:
            o = old.get(r["SAP_DO"]) or {}
            for c in keep:
                v = o.get(c)
                r[c] = v if v is not None else ("" if c in ("PICK_STATUS", "PICKER", "PICK_START", "PICK_END")
                                                else None if c in ("TO_QTY", "PICKED_QTY") else 0.0)
    else:
        # ---------------- TO (picklist) vs HHT picked: LTAP lines vs ZWM_HU_BIN scans, per DO x article x bin
        to_of = {r["SAP_TO"].zfill(10): r for r in do_rows if r["SAP_TO"]}
        to_qty = defaultdict(float)
        to_pos = defaultdict(list)
        for tanum, tapos, matnr, vltyp, vlpla, vsola, vbeln in sap_rows(
                cfg, "LTAP", ["TANUM", "TAPOS", "MATNR", "VLTYP", "VLPLA", "VSOLA", "VBELN"], "TANUM", list(to_of),
                prefix="LGNUM = 'V2R' AND"):
            k = (vbeln, matnr.lstrip("0"), vlpla)
            to_qty[k] += float(vsola or 0)
            to_pos[k].append((tanum.lstrip("0"), vltyp))
        scan_q = defaultdict(float)
        scan_info = defaultdict(lambda: dict(users=set(), hus=set(), first="", last=""))
        for vbeln, matnr, lgpla, user, menge, hu, erdat, uzeit in sap_rows(
                cfg, "ZWM_HU_BIN", ["VBELN", "MATNR", "LGPLA", "HHT_USER", "MENGE", "EXIDV", "ERDAT", "UZEIT"], "VBELN", dos):
            k = (vbeln, matnr.lstrip("0"), lgpla)
            scan_q[k] += float(menge or 0)
            s = scan_info[k]
            s["users"].add(user.strip().upper())
            if hu.strip():
                s["hus"].add(hu.strip().lstrip("0"))
            ts = f"{erdat} {uzeit}"
            s["first"] = min(s["first"] or ts, ts)
            s["last"] = max(s["last"], ts)
        by_do = {r["SAP_DO"]: r for r in do_rows if r["SAP_DO"]}

        def fmt_ts(ts):
            try:
                return dt.datetime.strptime(ts, "%Y%m%d %H%M%S").strftime("%d-%m-%Y %H:%M")
            except Exception:
                return ""
        pick_rows = []
        do_pick = defaultdict(lambda: dict(to=0.0, picked=0.0, users=set(), first="", last=""))
        for k in sorted(set(to_qty) | set(scan_q)):
            vbeln, art, binn = k
            d = by_do.get(vbeln)
            if not d:
                continue
            tq, pq = to_qty.get(k, 0.0), scan_q.get(k, 0.0)
            s = scan_info.get(k) or dict(users=set(), hus=set(), first="", last="")
            st = ("PICKED - NOT ON TO (OTHER BIN)" if tq == 0 else "NOT PICKED" if pq == 0 else
                  "FULLY PICKED" if abs(pq - tq) < 1e-6 else "SHORT PICKED" if pq < tq else "EXCESS PICKED")
            pick_rows.append(dict(
                POST_DATE=d["POST_DATE"], SOURCE=d["SOURCE"], DC=d["DC"], HUB=d["HUB"], STORE=d["STORE"],
                PORTAL_DO=d["PORTAL_DO"], BATCH=d.get("BATCH", ""), STO=d["STO"], SAP_DO=vbeln, SAP_TO=d["SAP_TO"],
                TO_ITEMS=", ".join(sorted({t for t, _ in to_pos.get(k, [])})), STORAGE_TYPE=", ".join(sorted({y for _, y in to_pos.get(k, [])})),
                BIN=binn, ARTICLE=art, TO_QTY=tq, PICKED_QTY=pq, DIFF_QTY=pq - tq, SHORT_QTY=max(tq - pq, 0.0),
                PICK_STATUS=st, PICKER=", ".join(sorted(u for u in s["users"] if u)), HU=", ".join(sorted(s["hus"]))[:300],
                FIRST_SCAN=fmt_ts(s["first"]), LAST_SCAN=fmt_ts(s["last"]), PGI_STATUS=d["PGI_STATUS"], LOADED_AT=stamp))
            a = do_pick[vbeln]
            a["to"] += tq
            a["picked"] += pq
            a["users"] |= s["users"]
            if s["first"]:
                a["first"] = min(a["first"] or s["first"], s["first"])
                a["last"] = max(a["last"], s["last"])
        for r in do_rows:
            a = do_pick.get(r["SAP_DO"]) if r["SAP_DO"] else None
            r["TO_QTY"] = a["to"] if a else None
            r["PICKED_QTY"] = a["picked"] if a else None
            r["PICK_STATUS"] = "" if not a else ("NOT STARTED" if a["picked"] == 0 else
                                                "FULLY PICKED" if a["picked"] >= a["to"] else "PARTLY PICKED")
            r["PICKER"] = ", ".join(sorted(u for u in a["users"] if u))[:200] if a else ""
            r["PICK_START"] = fmt_ts(a["first"]) if a else ""
            r["PICK_END"] = fmt_ts(a["last"]) if a else ""

        # ---------------- batch bin impact (user 11-11): per batch, bins the SAP TOs pick from, stock left after picking.
        # Bin stock before = stock the batch was planned on (result build_stock, live SAP at build) for the picked
        # articles + LQUA_SNAPSHOT (latest closing <= run date) for the other articles in the same bin.
        bins = defaultdict(lambda: dict(q=0.0, arts=defaultdict(float), dos=defaultdict(float)))
        for k, q in to_qty.items():
            vbeln, art, binn = k
            d = by_do.get(vbeln)
            if not d or q <= 0:
                continue
            typ = to_pos[k][0][1] if to_pos.get(k) else ""
            b = bins[(d["RUN_ID"], d["DC"], typ, binn)]
            b["q"] += q
            b["arts"][art] += q
            b["dos"][vbeln] += q
        snap = defaultdict(float)                       # (run_id, dc, lgtyp, bin, art) -> closing stock
        want = defaultdict(set)
        for run, dc, typ, binn in bins:
            want[(run, dc)].add(binn)
        if want:
            sconn = data.connect()
            scur = sconn.cursor()
            for (run, dc), bl in want.items():
                rd = run_meta.get(run, {}).get("date") or dt.date.today()
                scur.execute("""select q.lgtyp, q.lgpla, ltrim(q.matnr, '0'), sum(q.verme::float)
                                  from V2RETAIL.BRONZE.LQUA_SNAPSHOT q
                                 where q.lgnum = 'V2R' and q.werks = %(w)s
                                   and q.snap_date = (select max(snap_date) from V2RETAIL.BRONZE.LQUA_SNAPSHOT
                                                       where werks = %(w)s and snap_date <= %(d)s)
                                   and q.lgpla in (select value::string from table(flatten(input => parse_json(%(b)s))))
                                 group by 1, 2, 3""", {"w": dc, "d": rd, "b": json.dumps(sorted(bl))})
                for t, b_, m, v in scur.fetchall():
                    snap[(run, dc, t, b_, m)] += v
            sconn.close()
        built = {}
        for run, m in run_meta.items():
            for w, t, b_, art, v in m["bs"]:
                built[(run, w, t, b_, art)] = built.get((run, w, t, b_, art), 0.0) + float(v)
        bin_rows = []
        per_do = defaultdict(lambda: dict(BINS_TOUCHED=0, BINS_EMPTY_AFTER=0, BINS_LEFT_LT5=0, BINS_TO_LT5=0))
        for (run, dc, typ, binn), b in sorted(bins.items()):
            picked_st = sum(built.get((run, dc, typ, binn, a), snap.get((run, dc, typ, binn, a), 0.0)) for a in b["arts"])
            other_st = sum(v for (r_, w, t, b_, a), v in snap.items()
                           if r_ == run and w == dc and t == typ and b_ == binn and a not in b["arts"])
            before = picked_st + other_st
            after = max(before - b["q"], 0.0)
            res = "EMPTY AFTER PICK" if after <= 0 else "LEFT 1-4 PCS" if after < 5 else "LEFT 5+ PCS"
            owner = max(b["dos"].items(), key=lambda x: x[1])[0]          # DO taking most from the bin
            d = by_do[owner]
            bin_rows.append(dict(
                POST_DATE=d["POST_DATE"], BATCH=d["BATCH"], RUN_ID=run, DC=dc, HUB=d["HUB"], STORE=d["STORE"],
                OWNER_DO=owner, STORAGE_TYPE=typ, BIN=binn, ARTICLES=len(b["arts"]), DOS=len(b["dos"]),
                ARTICLE_LIST=", ".join(sorted(b["arts"]))[:500], TO_QTY=b["q"], STOCK_PICKED_ARTS=picked_st,
                STOCK_OTHER_ARTS=other_st, STOCK_BEFORE=before, STOCK_AFTER=after, BIN_RESULT=res,
                TO_SIZE="TO < 5 PCS" if b["q"] < 5 else "TO 5+ PCS", BIN_CNT=1.0,
                BIN_EMPTY_CNT=1.0 if res == "EMPTY AFTER PICK" else 0.0, BIN_LEFT_LT5_CNT=1.0 if res == "LEFT 1-4 PCS" else 0.0,
                BIN_TO_LT5_CNT=1.0 if b["q"] < 5 else 0.0, LOADED_AT=stamp))
            x = per_do[owner]
            x["BINS_TOUCHED"] += 1
            x["BINS_EMPTY_AFTER"] += res == "EMPTY AFTER PICK"
            x["BINS_LEFT_LT5"] += res == "LEFT 1-4 PCS"
            x["BINS_TO_LT5"] += b["q"] < 5
        for r in do_rows:                                   # bin counts on the DO that takes most from each bin
            x = per_do.get(r["SAP_DO"]) or {}
            for c in ("BINS_TOUCHED", "BINS_EMPTY_AFTER", "BINS_LEFT_LT5", "BINS_TO_LT5"):
                r[c] = float(x.get(c, 0))

    conn = data.connect()
    cur = conn.cursor()
    cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    cur.execute("USE WAREHOUSE COMPUTE_WH")
    cur.execute("USE SCHEMA V2RETAIL.GOLD")
    for name, rows in (("ZSTODO5_DO_DAILY", do_rows), ("ZSTODO5_GAP_LINES", gap_rows), ("ZSTODO5_TO_PICK", pick_rows), ("ZSTODO5_BATCH_BIN", bin_rows),
                       ("ZSTODO5_DO_ART", art_rows)):
        cols = list(rows[0].keys()) if rows else []
        if not cols:
            print(name, "no rows - table kept as is")
            continue

        def typ(c):
            vals = [r[c] for r in rows if r[c] not in (None, "")]
            if vals and all(isinstance(v, dt.date) for v in vals):
                return "DATE"
            if vals and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals):
                return "FLOAT"
            if c in ("NEED_QTY", "AVAIL_QTY", "PLAN_QTY", "PLAN_ARTICLES", "PLAN_BINS", "PLAN_LINES", "SAP_DO_QTY", "TO_QTY", "PICKED_QTY", "ART_PLAN_QTY", "ART_DO_QTY", "DELETED_QTY", "ORIG_DO_QTY",
                     "SPLIT_QTY", "PGI_QTY"):
                return "FLOAT"
            if c in ("PGI_DATE", "POST_DATE", "RUN_DATE", "DO_DATE"):
                return "DATE"
            return "VARCHAR"
        types = {c: typ(c) for c in cols}
        cur.execute(f"CREATE OR REPLACE TABLE {name}{TMP} (" + ", ".join(f'"{c}" {types[c]}' for c in cols) + ")")
        data_rows = [[(None if r[c] == "" and types[c] != "VARCHAR" else r[c]) for c in cols] for r in rows]
        # 13-11: bulk load (CSV -> table stage -> COPY) instead of executemany (5,000 rows / ~10 s = 10+ min per table).
        # Every value quoted so '' stays an empty string; None is written as unquoted \N -> NULL.
        import csv
        import tempfile
        fd, path = tempfile.mkstemp(suffix=".csv", prefix=f"{name}_")
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as fh:
            for r_ in data_rows:
                fh.write(",".join("\\N" if v is None else '"' + (v.isoformat() if isinstance(v, dt.date) else str(v))
                                  .replace('"', '""') + '"' for v in r_) + "\n")
        try:
            cur.execute(f"PUT 'file://{path.replace(chr(92), '/')}' @%{name}{TMP} AUTO_COMPRESS=TRUE OVERWRITE=TRUE")
            cur.execute(f"""COPY INTO {name}{TMP} FROM @%{name}{TMP}
                            FILE_FORMAT = (TYPE = CSV FIELD_OPTIONALLY_ENCLOSED_BY = '"' NULL_IF = ('\\\\N')
                                           EMPTY_FIELD_AS_NULL = FALSE ENCODING = 'UTF8') PURGE = TRUE""")
        finally:
            os.remove(path)
        cur.execute(f"SELECT COUNT(*) FROM {name}{TMP}")
        if cur.fetchone()[0] != len(data_rows):
            raise RuntimeError(f"{name}: bulk load row count mismatch")
        cur.execute(f"CREATE TABLE IF NOT EXISTS {name} LIKE {name}{TMP}")
        cur.execute(f"ALTER TABLE {name}{TMP} SWAP WITH {name}")
        cur.execute(f"DROP TABLE {name}{TMP}")
        print(name, len(rows), flush=True)
    # 12-11: materialise the DO dashboard dataset (PULSE.V_WM_ZSTODO5_DO_BI reads this table; live view = 5-30 s per visual)
    cur.execute(f"CREATE OR REPLACE TABLE ZSTODO5_DO_BI{TMP} AS SELECT * FROM V2RETAIL.PULSE.V_WM_ZSTODO5_DO_BI_LIVE")
    cur.execute(f"ALTER TABLE ZSTODO5_DO_BI{TMP} SWAP WITH ZSTODO5_DO_BI")
    cur.execute(f"DROP TABLE ZSTODO5_DO_BI{TMP}")
    cur.execute("SELECT COUNT(*) FROM ZSTODO5_DO_BI")
    print("ZSTODO5_DO_BI", cur.fetchone()[0], flush=True)
    conn.close()


def run_locked():
    """13-11: one load at a time. Portal posts close together used to start parallel loads that wrote into the same
    staging tables (allocation / created qty doubled on 12-11). A post during a load only queues one more pass."""
    import time
    try:
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        if time.time() - os.path.getmtime(LOCK) > 3600:          # stale lock (crashed run)
            os.remove(LOCK)
            return run_locked()
        open(AGAIN, "w").write(dt.datetime.now().isoformat())
        print("another load is running - one more pass queued", flush=True)
        return
    try:
        while True:
            if os.path.exists(AGAIN):
                os.remove(AGAIN)
            main()
            if not os.path.exists(AGAIN):
                break
            print(f"--- {dt.datetime.now():%d-%m-%Y %H:%M:%S} re-run (post arrived during load)", flush=True)
    finally:
        os.close(fd)
        os.remove(LOCK)


if __name__ == "__main__":
    run_locked()
