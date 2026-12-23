"""Article listing check for a picklist run - VIEW ONLY (nothing is changed in SAP).

For every article on the picklist SAP needs the article extended (MARC) at
  DC        = supplying plant of the STO (VENDOR)
  STO plant = receiving plant of the STO (hub, or the store when not routed via a hub)
  Store     = final store (when it differs from the STO plant)
Read live from SAP MARC through the V2 RFC proxy (RFC_READ_TABLE), system = SAP connection setting "live_env"
(default prod). Result: LISTING_CHECK_<time>.xlsx in the run folder + JSON summary for the portal.
  NOT LISTED      no MARC record           -> STO / DO / GR fails ("material not maintained in plant")
  DELETION FLAG   MARC-LVORM = X           -> STO item is rejected
  STATUS xx       MARC-MMSTA filled        -> plant-specific status, may block purchasing / warehouse
"""
from __future__ import annotations

import datetime as dt
import json
import os
import threading
import time
import traceback
from collections import OrderedDict, defaultdict

import xlsxwriter

import live_stock
import sap_push

JOBS: dict[str, dict] = {}
_LOCK = threading.Lock()
CHUNK = 100                      # articles per RFC_READ_TABLE call
ROLES = ("DC", "STO plant", "Store")


def _pairs(r, picklist_rows):
    """(plant, article) -> {roles, stores, pdos, qty} from the picklist; each picklist line counts once per plant."""
    out = OrderedDict()
    for p in picklist_rows(r):
        m = str(p["matnr"]).lstrip("0")
        sto_plant = p.get("plant") or p["store"]
        plants = OrderedDict()
        plants.setdefault(p["lifnr"], set()).add("DC")
        plants.setdefault(sto_plant, set()).add("STO plant")
        if p["store"] != sto_plant:
            plants.setdefault(p["store"], set()).add("Store")
        for plant, roles in plants.items():
            a = out.setdefault((plant, m), dict(roles=set(), stores=set(), pdos=set(), qty=0.0))
            a["roles"] |= roles
            a["stores"].add(p["store"])
            a["pdos"].add(p["do_ref"])
            a["qty"] += float(p["qty"])
    return out


def _read_marc(cfg, env, pairs, job):
    by_plant = defaultdict(set)
    for plant, m in pairs:
        by_plant[plant].add(m)
    calls = [(w, sorted(ms)[i:i + CHUNK]) for w, ms in sorted(by_plant.items()) for i in range(0, len(ms), CHUNK)]
    job["total"] = len(calls)
    marc = {}
    for w, part in calls:
        lines = [f"WERKS = '{w}' AND MATNR IN ("]
        lines += [f"'{m.zfill(18)}'" + ("," if i < len(part) - 1 else ")") for i, m in enumerate(part)]
        for mt, pl, lv, ms in live_stock._rfc_read(cfg, env, "MARC", ["MATNR", "WERKS", "LVORM", "MMSTA"], lines):
            marc[(pl, mt.lstrip("0"))] = (lv, ms)
        job["done"] += 1
    return marc


def start(r, picklist_rows, folder_of) -> dict:
    run_id = r["run_id"]
    with _LOCK:
        j = JOBS.get(run_id)
        if j and j["state"] == "running":
            return dict(ok=False, message="Listing check already running for this run", job=j)
        cfg = sap_push.load_config(with_secrets=True)
        env = cfg.get("live_env") or "prod"
        j = dict(run_id=run_id, state="running", env=env, started=dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S"),
                 finished="", done=0, total=0, file="", summary={}, issues=[], error="")
        JOBS[run_id] = j
    threading.Thread(target=_run, args=(j, r, cfg, env, picklist_rows, folder_of), daemon=True).start()
    return dict(ok=True, job=j)


def _status(rec):
    if rec is None:
        return "NOT LISTED", "E"
    lv, ms = rec
    if (lv or "").strip():
        return "DELETION FLAG", "E"
    if (ms or "").strip():
        return f"STATUS {ms.strip()}", "W"
    return "OK", "S"


def _run(j, r, cfg, env, picklist_rows, folder_of):
    t0 = time.time()
    try:
        pairs = _pairs(r, picklist_rows)
        marc = _read_marc(cfg, env, pairs, j)
        rows = []
        for (plant, m), a in pairs.items():
            st, lvl = _status(marc.get((plant, m)))
            rows.append(dict(plant=plant, matnr=m, roles=", ".join(x for x in ROLES if x in a["roles"]),
                             status=st, level=lvl, stores=sorted(a["stores"]), pdos=sorted(a["pdos"]), qty=a["qty"]))
        stamp = dt.datetime.now()
        folder = folder_of(r["run_id"])
        name = f"LISTING_CHECK_{stamp:%Y%m%d_%H%M%S}.xlsx"
        s = _write(os.path.join(folder, name), r, rows, env, stamp)
        up = name.replace("LISTING_CHECK_", "LISTING_UPLOAD_")
        s["upload"] = _write_upload(os.path.join(folder, up), r, picklist_rows, marc, stamp)
        s["upload_file"] = up
        s["seconds"] = round(time.time() - t0, 1)
        issues = [dict(plant=x["plant"], matnr=x["matnr"], roles=x["roles"], status=x["status"], level=x["level"],
                       stores=len(x["stores"]), pdos=len(x["pdos"]), qty=x["qty"],
                       pdo_list=", ".join(x["pdos"][:6]) + (" …" if len(x["pdos"]) > 6 else ""))
                  for x in rows if x["level"] != "S"]
        issues.sort(key=lambda x: (x["level"], -x["pdos"], x["plant"], x["matnr"]))
        j.update(summary=s, file=name, issues=issues[:1500])
        with open(os.path.join(folder, name.replace(".xlsx", ".json")), "w", encoding="utf-8") as fh:
            json.dump(dict(j, state="done"), fh, indent=1)
    except Exception as e:
        traceback.print_exc()
        j["error"] = f"{type(e).__name__}: {e}"[:300]
    j["state"] = "done"
    j["finished"] = dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S")


def _write(path, r, rows, env, stamp):
    all_pdos = sorted({d for x in rows for d in x["pdos"]})
    bad_pdos = sorted({d for x in rows if x["level"] == "E" for d in x["pdos"]})
    warn_pdos = sorted({d for x in rows if x["level"] == "W" for d in x["pdos"]} - set(bad_pdos))
    by_role = OrderedDict((k, dict(checked=0, ok=0, not_listed=0, deletion=0, status=0)) for k in ROLES)
    for x in rows:
        for role in x["roles"].split(", "):
            b = by_role[role]
            b["checked"] += 1
            b["ok"] += x["status"] == "OK"
            b["not_listed"] += x["status"] == "NOT LISTED"
            b["deletion"] += x["status"] == "DELETION FLAG"
            b["status"] += x["status"].startswith("STATUS")

    wb = xlsxwriter.Workbook(path)
    h = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#1F3A5F", "text_wrap": True, "valign": "top"})
    t = wb.add_format({"num_format": "@"})
    num = wb.add_format({"num_format": "#,##0"})
    bad = wb.add_format({"font_color": "#B42318", "bold": True})
    warn = wb.add_format({"font_color": "#8A5A00", "bold": True})
    okf = wb.add_format({"font_color": "#0F7B6C"})
    bold = wb.add_format({"bold": True, "font_size": 13})
    it = wb.add_format({"italic": True, "font_color": "#5A6676"})

    sm = wb.add_worksheet("SUMMARY")
    lines = [("Article listing check - DC, STO plant (hub) and store - view only", bold),
             (f"Run {r['run_id']} · {r.get('file', '')} · SAP {env.upper()} MARC read {stamp:%d-%m-%Y %H:%M}", it), ("", None),
             (f"Plant x article checks: {len(rows):,}   |   portal DOs: {len(all_pdos):,}", None),
             (f"Portal DOs with an ERROR (not listed / deletion flag): {len(bad_pdos):,}   |   only status warnings: "
              f"{len(warn_pdos):,}   |   clean: {len(all_pdos) - len(bad_pdos) - len(warn_pdos):,}", bold), ("", None)]
    for k, b in by_role.items():
        lines.append((f"{k}: checked {b['checked']:,} · OK {b['ok']:,} · NOT LISTED {b['not_listed']:,} · "
                      f"DELETION FLAG {b['deletion']:,} · STATUS set {b['status']:,}", None))
    lines += [("", None),
              ("NOT LISTED = no MARC at that plant -> STO / DO / GR fails 'material not maintained in plant'.", it),
              ("DELETION FLAG = MARC-LVORM set -> STO item rejected.  STATUS = MARC-MMSTA filled -> may block, check the status.", it),
              ("Nothing is changed in SAP - extend / list the articles (e.g. WSP / MM50 / listing) and run the check again.", it)]
    for i, (x, f) in enumerate(lines):
        sm.write(i, 0, x, f) if f else sm.write(i, 0, x)
    sm.set_column(0, 0, 130)

    cols = ["Plant", "Role", "Article", "Status", "Pieces on picklist", "Stores", "Portal DOs (count)", "Portal DOs"]

    def sheet(name, data):
        ws = wb.add_worksheet(name)
        ws.write_row(0, 0, cols, h)
        for i, x in enumerate(data, 1):
            ws.write_string(i, 0, x["plant"], t)
            ws.write_string(i, 1, x["roles"], t)
            ws.write_string(i, 2, x["matnr"], t)
            ws.write_string(i, 3, x["status"], bad if x["level"] == "E" else warn if x["level"] == "W" else okf)
            ws.write_number(i, 4, x["qty"], num)
            ws.write_string(i, 5, ", ".join(x["stores"][:20]), t)
            ws.write_number(i, 6, len(x["pdos"]), num)
            ws.write_string(i, 7, ", ".join(x["pdos"]), t)
        ws.set_column(0, 3, 15)
        ws.set_column(4, 6, 12)
        ws.set_column(7, 7, 60)
        ws.freeze_panes(1, 0)
        ws.autofilter(0, 0, max(len(data), 1), len(cols) - 1)

    sheet("ISSUES", sorted([x for x in rows if x["level"] != "S"], key=lambda x: (x["level"], x["plant"], x["matnr"])))
    pd_ = wb.add_worksheet("PORTAL DOs")
    pd_.write_row(0, 0, ["Portal DO", "Result", "Articles not listed / deletion flag", "Articles with status"], h)
    per = defaultdict(lambda: [0, 0])
    for x in rows:
        for d in x["pdos"]:
            if x["level"] == "E":
                per[d][0] += 1
            elif x["level"] == "W":
                per[d][1] += 1
    for i, d in enumerate(all_pdos, 1):
        e, w = per[d]
        pd_.write_string(i, 0, d, t)
        pd_.write_string(i, 1, "ERROR - fix listing first" if e else "WARNING - check status" if w else "OK",
                         bad if e else warn if w else okf)
        pd_.write_number(i, 2, e, num)
        pd_.write_number(i, 3, w, num)
    pd_.set_column(0, 3, 22)
    pd_.freeze_panes(1, 0)
    pd_.autofilter(0, 0, max(len(all_pdos), 1), 3)
    sheet("ALL CHECKS", sorted(rows, key=lambda x: (x["plant"], x["matnr"])))
    sm.activate()
    wb.close()
    return dict(checks=len(rows), pdos=len(all_pdos), pdos_error=len(bad_pdos), pdos_warning=len(warn_pdos),
                by_role=by_role,
                not_listed=sum(1 for x in rows if x["status"] == "NOT LISTED"),
                deletion=sum(1 for x in rows if x["status"] == "DELETION FLAG"),
                status=sum(1 for x in rows if x["status"].startswith("STATUS")))


def _write_upload(path, r, picklist_rows, marc, stamp):
    """Upload-ready file, ONE sheet: error article x plant for HUB and STORE - not listed / deletion flag."""
    def st(plant, m):
        return _status(marc.get((plant, m)))

    plant_rows = OrderedDict()              # (article, plant) -> type, status, stores, pcs
    for p in picklist_rows(r):
        m = str(p["matnr"]).lstrip("0")
        sto_plant = p.get("plant") or p["store"]
        hub = sto_plant if sto_plant != p["store"] else ""
        roles = [("HUB" if hub else "STORE", sto_plant)]          # store and hub only (no DC)
        if hub:
            roles.append(("STORE", p["store"]))
        for typ, plant in roles:
            status, lvl = st(plant, m)
            if lvl == "E":
                x = plant_rows.setdefault((m, plant), dict(type=set(), status=status, stores=set(), pcs=0.0))
                x["type"].add(typ)
                x["stores"].add(p["store"])
                x["pcs"] += float(p["qty"])

    wb = xlsxwriter.Workbook(path)
    h = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#1F3A5F", "text_wrap": True, "valign": "top"})
    t = wb.add_format({"num_format": "@"})
    num = wb.add_format({"num_format": "#,##0"})
    bad_f = wb.add_format({"num_format": "@", "font_color": "#B42318", "bold": True})

    ws = wb.add_worksheet("ARTICLE PLANT")
    ws.write_row(0, 0, ["ARTICLE", "PLANT", "PLANT TYPE", "ISSUE", "STORES", "PIECES ON PICKLIST"], h)
    order = {"HUB": 0, "STORE": 1}
    data = sorted(plant_rows.items(), key=lambda kv: (kv[0][0], min(order[x] for x in kv[1]["type"]), kv[0][1]))
    for i, ((m, plant), x) in enumerate(data, 1):
        ws.write_string(i, 0, m, t)
        ws.write_string(i, 1, plant, t)
        ws.write_string(i, 2, " / ".join(sorted(x["type"], key=order.get)), t)
        ws.write_string(i, 3, x["status"], bad_f)
        ws.write_string(i, 4, ", ".join(sorted(x["stores"])[:30]), t)
        ws.write_number(i, 5, x["pcs"], num)
    ws.set_column(0, 3, 16)
    ws.set_column(4, 4, 40)
    ws.set_column(5, 5, 14)
    ws.freeze_panes(1, 0)
    ws.autofilter(0, 0, max(len(data), 1), 5)

    wb.close()
    return dict(article_plant=len(data),
                articles=len({m for m, _ in plant_rows}), plants=len({pl for _, pl in plant_rows}))


def last(run_id, folder_of):
    j = JOBS.get(run_id)
    if j:
        return j
    folder = folder_of(run_id)
    if not folder or not os.path.isdir(folder):
        return None
    files = sorted(f for f in os.listdir(folder) if f.startswith("LISTING_CHECK_") and f.endswith(".json"))
    return json.load(open(os.path.join(folder, files[-1]), encoding="utf-8")) if files else None
