"""ZSTODO5 Picklist Planner - local portal.  Run: python app.py  ->  http://127.0.0.1:8505"""
from __future__ import annotations

import csv
import shutil
import datetime as dt
import getpass
import gzip
import io
import json
import os
import re
import threading
import traceback
import uuid
import webbrowser

from flask import Flask, Response, jsonify, redirect, request, send_file, send_from_directory, session
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import auth
import data
import ist
import ist_grid
import ist_excess
import ist0005
import ist_masters
import listing
import notpicked
import putaway
import v01pick
import v01bulk
import msabulk
import msapick
import pickmrp
import live_stock
import sap_push
import engine
import masters

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 8505
LOG_DIR = os.path.join(HERE, "RUN_LOG")              # RUN_LOG\YYYY-MM-DD\HHMMSS_<id>_<file>\...
LOG_CSV = os.path.join(LOG_DIR, "run_log.csv")       # one line per picklist build
DO_RANGE = os.path.join(LOG_DIR, "do_number_range.json")   # running portal DO numbers, never reused
DO_PREFIX, DO_DIGITS = "PDO", 7
LOG_FIELDS = ["date", "time", "run_id", "user", "file", "dc", "rows", "valid_rows", "errors", "stores",
              "stos", "do_groups", "do_from", "do_to", "bin_lines", "qty_requested", "qty_on_picklist", "qty_not_picked", "fill_pct",
              "closing_stock", "bin_order", "hub_routing", "min_qty", "do_size", "folder"]
app = Flask(__name__, static_folder=os.path.join(HERE, "static"))
app.secret_key = auth.secret_key()
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  PERMANENT_SESSION_LIFETIME=dt.timedelta(hours=12))
RUNS: dict[str, dict] = {}
LAST = {"id": None}
LOG_LOCK = threading.Lock()
DO_LOCK = threading.Lock()


def add_map(result, map_price):
    """MAP (MBEW moving average price) of the article at the source plant + available Yes/No."""
    missing = set()
    for coll in ("picks", "sto_lines", "short"):
        for x in result[coll]:
            v = map_price.get((x["matnr"], x["lifnr"]))
            ok = v is not None and v > 0
            x["map_avail"] = "AVAILABLE" if ok else "NOT AVAILABLE"
            if not ok:
                missing.add((x["lifnr"], x["matnr"]))
    result["summary"]["map_missing"] = len(missing)


def assign_do_numbers(result):
    """Give every planned DO group a unique portal DO number from the running range PDO0000001..."""
    planned = [d for d in result["deliveries"] if d["status"] == "Planned"]
    with DO_LOCK:
        os.makedirs(LOG_DIR, exist_ok=True)
        nxt = 1
        if os.path.exists(DO_RANGE):
            with open(DO_RANGE, encoding="utf-8") as fh:
                nxt = int(json.load(fh).get("next", 1))
        start = nxt
        with open(DO_RANGE, "w", encoding="utf-8") as fh:
            json.dump({"prefix": DO_PREFIX, "next": start + len(planned),
                       "updated": dt.datetime.now().isoformat(timespec="seconds")}, fh)
    num = {}
    for i, d in enumerate(planned):
        no = f"{DO_PREFIX}{start + i:0{DO_DIGITS}d}"
        num[(d["sto_no"], d["section"])] = no
        d["do_ref"] = no
    for p in result["picks"]:
        no = num.get((p["sto_no"], p["section"]))
        p["do_ref"] = no if no and not p["dropped"] else "-"
        p["dest"] = f"V04 / {p['do_ref']}"
    result["do_from"] = num and min(num.values()) or ""
    result["do_to"] = num and max(num.values()) or ""


# ---------------------------------------------------------------- login
PUBLIC = {"login", "login_post", "logout"}
CHANGE_OK = {"account", "api_me", "api_password", "logout"}
ADMIN_ONLY = {"users_page", "api_users", "api_user_add", "api_user_update",
              "sap_settings_page", "api_sap_config", "api_sap_test"}


SCM_ALLOW = ("/static/", "/favicon", "/account", "/api/me", "/api/account/", "/logout", "/flow", "/api/history",
             "/api/result/", "/api/masters", "/api/meta", "/api/template", "/api/sample", "/api/run", "/api/push",
             "/api/livestock/", "/api/listing/", "/api/dolog", "/api/notpicked/", "/api/export/", "/api/picklist/")


SCM_MSAPICK_ALLOW = ("/msapick", "/api/msapick", "/api/password")
SCM_V01PICK_ALLOW = ("/v01pick", "/api/v01pick", "/api/password")


V01_ALLOW = ("/static/", "/favicon", "/account", "/api/me", "/api/account/", "/api/password", "/logout",
             "/v01pick", "/api/v01pick", "/msapick", "/api/msapick")


def current_user():
    u = session.get("user")
    return auth.get(u) if u else None


@app.before_request
def require_login():
    ep = request.endpoint or ""
    if ep in PUBLIC:
        return None
    user = current_user()
    if not user or not user.get("active", True):
        session.clear()
        if request.path.startswith("/api/"):
            return jsonify(ok=False, error="Not logged in - please log in again"), 401
        return redirect("/login?next=" + request.full_path.rstrip("?"))
    if user.get("must_change") and ep not in CHANGE_OK:
        if request.path.startswith("/api/"):
            return jsonify(ok=False, error="Change your password first"), 403
        return redirect("/account?first=1")
    if ep in ADMIN_ONLY and user["role"] != "admin":
        if request.path.startswith("/api/"):
            return jsonify(ok=False, error="Admin only"), 403
        return redirect("/")
    # v01 (16-11-2026): Store V01 picklist page and its APIs only
    if user["role"] == "v01" and not request.path.startswith(V01_ALLOW):
        if request.path.startswith("/api/"):
            return jsonify(ok=False, error="V01 ID - Store V01 picklist only"), 403
        return redirect("/v01pick")
    # scm (13-11-2026): picklist builder pages and their APIs only
    # scm + v01pick flag (04-12-2026): that scm ID may also use the Store V01 picklist (/v01pick, /v01pick/all)
    # scm + msapick flag (03-12-2026): that scm ID may also use the Store MSA picklist (/msapick)
    if user["role"] == "scm" and not (request.path == "/" or request.path.startswith(SCM_ALLOW)
                                      or (user.get("msapick") and request.path.startswith(SCM_MSAPICK_ALLOW))
                                      or (user.get("v01pick") and request.path.startswith(SCM_V01PICK_ALLOW))):
        if request.path.startswith("/api/"):
            return jsonify(ok=False, error="SCM ID - picklist builder only"), 403
        return redirect("/")
    # viewer: pages and downloads only - no run, build, SAP call or setting change
    if user["role"] == "viewer" and request.method not in ("GET", "HEAD", "OPTIONS") and ep not in CHANGE_OK:
        return jsonify(ok=False, error="View-only ID - you can open and download reports, not run or change anything"), 403
    return None


@app.get("/login")
def login():
    if current_user():
        return redirect("/")
    return send_from_directory(app.static_folder, "login.html")


@app.post("/login")
def login_post():
    body = request.get_json(silent=True) or request.form
    user, err = auth.verify(body.get("username", ""), body.get("password", ""))
    if not user:
        return jsonify(ok=False, error=err), 401
    session.clear()
    session.permanent = True
    session["user"] = user["username"]
    nxt = body.get("next") or "/"
    if not nxt.startswith("/") or nxt.startswith("//"):
        nxt = "/"
    return jsonify(ok=True, next="/account?first=1" if user.get("must_change") else nxt)


@app.get("/logout")
def logout():
    session.clear()
    return redirect("/login")


@app.get("/account")
def account():
    return send_from_directory(app.static_folder, "account.html")


@app.get("/api/me")
def api_me():
    return jsonify(ok=True, **current_user())


@app.post("/api/account/password")
def api_password():
    b = request.get_json(silent=True) or {}
    err = auth.change_password(session["user"], b.get("old", ""), b.get("new", ""))
    return (jsonify(ok=False, error=err), 400) if err else jsonify(ok=True)


@app.get("/users")
def users_page():
    return send_from_directory(app.static_folder, "users.html")


@app.get("/api/users")
def api_users():
    return jsonify(ok=True, users=auth.list_users())


@app.post("/api/users")
def api_user_add():
    b = request.get_json(silent=True) or {}
    pw, err = auth.add_user(b.get("username", ""), b.get("name", ""), b.get("role", "user"))
    return (jsonify(ok=False, error=err), 400) if err else jsonify(ok=True, temp_password=pw)


@app.post("/api/users/<username>")
def api_user_update(username):
    b = request.get_json(silent=True) or {}
    pw, err = auth.update_user(username, session["user"], role=b.get("role"), active=b.get("active"),
                               reset=bool(b.get("reset")), sap_post=b.get("sap_post"))
    return (jsonify(ok=False, error=err), 400) if err else jsonify(ok=True, temp_password=pw)


@app.after_request
def gzip_response(resp):
    """Compress big JSON / HTML / JS / CSS answers (the /ist list is about 9 MB raw) when the browser accepts gzip."""
    if (resp.status_code == 200 and not resp.direct_passthrough and "gzip" in request.headers.get("Accept-Encoding", "")
            and "Content-Encoding" not in resp.headers
            and (resp.mimetype or "").split("/")[-1] in ("json", "html", "javascript", "css")):
        body = resp.get_data()
        if len(body) > 20000:
            resp.set_data(gzip.compress(body, compresslevel=5))
            resp.headers["Content-Encoding"] = "gzip"
            resp.headers["Content-Length"] = str(len(resp.get_data()))
            resp.headers.add("Vary", "Accept-Encoding")
    return resp


@app.after_request
def access_log(resp):
    """One line per page / API call in portal.log: time, client IP, user, method, path, status."""
    if not request.path.startswith(("/static/", "/favicon")):
        print(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {request.remote_addr} {session.get('user', '-')} "
              f"{request.method} {request.path} {resp.status_code}", flush=True)
    return resp


# ---------------------------------------------------------------- pages
@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/flow")
def flow():
    return send_from_directory(app.static_folder, "flow.html")


# ---------------------------------------------------------------- run log (date-wise)
def _log_rows():
    if not os.path.exists(LOG_CSV):
        return []
    old = {"Bin code": "ZIG-ZAG", "Largest qty first": "Relevant BIN"}   # renamed 08-10-2026
    with open(LOG_CSV, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        row["bin_order"] = old.get(row.get("bin_order"), row.get("bin_order"))
    return rows


def _folder_of(run_id):
    for row in _log_rows():
        if row["run_id"] == run_id:
            return os.path.join(LOG_DIR, row["folder"])
    return None


def get_run(run_id):
    """Run from memory, else reloaded from its saved log folder (survives portal restarts)."""
    if run_id == "last":
        run_id = LAST["id"] or (_log_rows()[-1]["run_id"] if _log_rows() else None)
    if not run_id:
        return None
    if run_id in RUNS:
        return RUNS[run_id]
    folder = _folder_of(run_id)
    path = folder and os.path.join(folder, "result.json.gz")
    if path and os.path.exists(path):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            RUNS[run_id] = json.load(fh)
        return RUNS[run_id]
    return None


def save_run(r, raw, upload_name):
    """Write the run to RUN_LOG\\<date>\\<time_id_file>\\ and append one line to run_log.csv."""
    now = dt.datetime.now()
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.splitext(upload_name)[0])[:60]
    rel = os.path.join(now.strftime("%Y-%m-%d"), f"{now:%H%M%S}_{r['run_id']}_{stem}")
    folder = os.path.join(LOG_DIR, rel)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "UPLOAD_" + re.sub(r"[^A-Za-z0-9._-]+", "_", upload_name)), "wb") as fh:
        fh.write(raw)
    with gzip.open(os.path.join(folder, "result.json.gz"), "wt", encoding="utf-8") as fh:
        json.dump(r, fh)
    with open(os.path.join(folder, "BIN_WISE_PICKLIST.xlsx"), "wb") as fh:
        fh.write(picklist_xlsx(r))
    with open(os.path.join(folder, "BIN_WISE_PICKLIST.txt"), "wb") as fh:
        fh.write(picklist_txt(r))
    with open(os.path.join(folder, "DETAIL_REPORT.xlsx"), "wb") as fh:
        fh.write(detail_xlsx(r))
    s, o = r["summary"], r["options"]
    row = dict(date=now.strftime("%d-%m-%Y"), time=now.strftime("%H:%M:%S"), run_id=r["run_id"],
               user=session.get("user") or getpass.getuser(), file=upload_name,
               dc=" ".join(sorted({x["lifnr"] for x in r["stos"]})), rows=r["rows"], valid_rows=r["valid_rows"],
               errors=sum(1 for i in r["issues"] if i["level"] == "Error"), stores=s["stores"],
               stos=s["stos"], do_groups=s["deliveries"], do_from=r.get("do_from", ""), do_to=r.get("do_to", ""), bin_lines=s["to_items"], qty_requested=s["req_qty"],
               qty_on_picklist=s["planned_qty"], qty_not_picked=s["short_qty"], fill_pct=s["fill_pct"],
               closing_stock=r["asof"], bin_order="ZIG-ZAG" if o["by_bin"] else "Relevant BIN",
               hub_routing="Yes" if o["hub_routing"] else "No", min_qty=o["p_qty"], do_size=o["p_max"],
               folder=rel)
    with LOG_LOCK:
        old = _log_rows()
        if old and list(old[0].keys()) != LOG_FIELDS:           # columns added later -> rewrite with new header
            with open(LOG_CSV, "w", newline="", encoding="utf-8-sig") as fh:
                w = csv.DictWriter(fh, fieldnames=LOG_FIELDS, extrasaction="ignore")
                w.writeheader()
                for o in old:
                    w.writerow({k: o.get(k, "") for k in LOG_FIELDS})
        new = not os.path.exists(LOG_CSV)
        with open(LOG_CSV, "a", newline="", encoding="utf-8-sig" if new else "utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=LOG_FIELDS)
            if new:
                w.writeheader()
            w.writerow(row)


@app.get("/api/history")
def history():
    rows = _log_rows()[::-1][:500]
    for row in rows:                                   # latest SAP simulation / posting per run
        st = sap_push.last_status(row["run_id"], _folder_of)
        row["sap"] = None if not st else dict(state=st.get("state"), test=st.get("test"), env=st.get("env"),
                                              done=st.get("done"), total=st.get("total"),
                                              counts=st.get("counts") or sap_push.summary(st.get("results", [])),
                                              finished=st.get("finished"))
        ls = listing.last(row["run_id"], _folder_of)
        row["listing"] = None if not ls else dict(state=ls.get("state"), env=ls.get("env"), done=ls.get("done"),
                                                  total=ls.get("total"), error=ls.get("error"),
                                                  finished=ls.get("finished"), summary=ls.get("summary") or {})
    return jsonify(ok=True, runs=rows, total=len(_log_rows()), log_dir=LOG_DIR, can_post=auth.can_post(current_user()))


ARCHIVE_DIR = os.path.join(HERE, "RUN_LOG_ARCHIVE")      # runs taken out of the log (never posted to SAP)


@app.post("/api/history/<run_id>/archive")
def history_archive(run_id):
    """Take a run that was only built / simulated (never POSTED to SAP) out of the log: its folder moves to
    RUN_LOG_ARCHIVE/<date>/, its line moves from run_log.csv to RUN_LOG_ARCHIVE/run_log_archived.csv.
    Portal DO numbers of the run are not reused."""
    user = current_user() or {}
    rows = _log_rows()
    row = next((r for r in rows if r["run_id"] == run_id), None)
    if not row:
        return jsonify(ok=False, message="Run not found in the log"), 404
    if user.get("role") != "admin" and auth.norm(user.get("username", "")) != auth.norm(row.get("user", "")):
        return jsonify(ok=False, message="Only the user who built the run or an admin can archive it"), 403
    folder = _folder_of(run_id)
    if folder and os.path.isdir(folder) and any(f.startswith("SAP_POST_") for f in os.listdir(folder)):
        return jsonify(ok=False, message="This run was POSTED to SAP - real STO / DO / TO exist, it stays in the log"), 409
    j = sap_push.JOBS.get(run_id)
    if j and j.get("state") == "running":
        return jsonify(ok=False, message="A SAP simulation is running for this run - wait for it to finish"), 409
    with LOG_LOCK:
        if folder and os.path.isdir(folder):
            dest = os.path.join(ARCHIVE_DIR, os.path.relpath(folder, LOG_DIR))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.move(folder, dest)
        arc = os.path.join(ARCHIVE_DIR, "run_log_archived.csv")
        os.makedirs(ARCHIVE_DIR, exist_ok=True)
        new = not os.path.exists(arc)
        with open(arc, "a", newline="", encoding="utf-8-sig" if new else "utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=LOG_FIELDS + ["archived_at", "archived_by"], extrasaction="ignore")
            if new:
                w.writeheader()
            w.writerow(dict(row, archived_at=dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S"),
                            archived_by=user.get("username", "")))
        keep = [r for r in rows if r["run_id"] != run_id]
        with open(LOG_CSV, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=LOG_FIELDS, extrasaction="ignore")
            w.writeheader()
            w.writerows(keep)
    RUNS.pop(run_id, None)
    sap_push.JOBS.pop(run_id, None)
    if LAST["id"] == run_id:
        LAST["id"] = None
    return jsonify(ok=True, message=f"Run {row['file']} archived")


@app.get("/api/history/<run_id>/<kind>")
def history_file(run_id, kind):
    folder = _folder_of(run_id)
    if not folder or not os.path.isdir(folder):
        return "Run not found in the log", 404
    names = {"picklist": "BIN_WISE_PICKLIST.xlsx", "txt": "BIN_WISE_PICKLIST.txt", "detail": "DETAIL_REPORT.xlsx"}
    if kind == "upload":
        name = next((n for n in os.listdir(folder) if n.startswith("UPLOAD_")), None)
    else:
        name = names.get(kind)
    if not name or not os.path.exists(os.path.join(folder, name)):
        return "File not found", 404
    dl = name if kind == "upload" else name.replace(".", f"_{os.path.basename(folder)}.", 1)
    return send_file(os.path.join(folder, name), as_attachment=True, download_name=dl)


# ---------------------------------------------------------------- core
@app.get("/api/result/<run_id>")
def result(run_id):
    r = get_run(run_id)
    if not r:
        return jsonify(ok=False, error="No run found - build a picklist first"), 404
    return jsonify(r)


@app.get("/api/masters")
def masters_catalogue():
    try:
        return jsonify(ok=True, **masters.catalogue(force=request.args.get("refresh") == "1"))
    except Exception as e:
        traceback.print_exc()
        return jsonify(ok=False, error=str(e)), 500


@app.get("/api/masters/<key>")
def masters_view(key):
    try:
        if key == "article":
            return jsonify(ok=True, **masters.article(request.args.get("q", ""), request.args.get("dc", "DH24")))
        return jsonify(ok=True, **masters.view(key, request.args.get("q", ""), request.args.get("dc", "DH24")))
    except Exception as e:
        traceback.print_exc()
        return jsonify(ok=False, error=str(e)), 500


@app.get("/api/meta")
def meta():
    try:
        return jsonify(ok=True, asof=data.stock_asof())
    except Exception as e:
        return jsonify(ok=False, error=str(e))


@app.get("/api/template")
def template():
    wb = Workbook()
    ws = wb.active
    ws.title = "UPLOAD"
    ws.append(data.HEADERS)
    ws.append([1, dt.date.today().strftime("%d.%m.%Y"), "N001", "DH24", "1111107151004", 12, "HB07", "FRI", "HUB"])
    _style(ws)
    return send_file(_wb_bytes(wb), as_attachment=True, download_name="ZSTODO5_UPLOAD_FORMAT.xlsx")


@app.get("/api/sample")
def sample():
    return send_file(os.path.join(HERE, "test", "sample_upload.txt"), as_attachment=True,
                     download_name="sample_upload.txt")


@app.post("/api/run")
def run():
    f = request.files.get("file")
    if not f:
        return jsonify(ok=False, error="No file uploaded"), 400
    opts = dict(hub_routing=request.form.get("hub", "1") == "1",
                by_bin=request.form.get("order", "bin") == "bin",
                p_qty=float(request.form.get("p_qty", 10) or 10),
                p_max=float(request.form.get("p_max", 400) or 400))
    stock = "live" if request.form.get("stock", "closing") == "live" else "closing"
    try:
        raw = f.read()
        df = data.read_upload(f.filename, raw)
        rows = data.clean_rows(df)
        if not rows:
            return jsonify(ok=False, error="The file has no data rows"), 400
        m = data.load_master(rows, stock)
        issues, valid = data.validate(rows, m, opts["hub_routing"])
        msa = {k: v for k, v in m["msa"].items() if not k.startswith("_")}
        result = engine.plan(valid, m["quants"], m["pack"], msa, m["hub"], fifo_arts=frozenset(m.get("fifo_arts", {})), **opts)
        nostock = sorted({r["matnr"] for r in valid} - {q.matnr for q in m["quants"]})
        run_id = uuid.uuid4().hex[:10]
        result.update(
            ok=True, run_id=run_id, file=f.filename, asof=m["asof"], options=opts, issues=issues,
            stock_source=stock, live_info=m.get("live_info"),
            rows=len(rows), valid_rows=len(valid),
            sap_would_reject=any(i["level"] == "Error" for i in issues),
            articles_no_stock=len(nostock),
            pack_missing=len({r["matnr"] for r in valid} - set(m["pack"])),
            created=dt.datetime.now().strftime("%d-%m-%Y %H:%M"),
        )
        fa = m.get("fifo_arts", {})
        fp = [p for p in result["picks"] if p.get("pick_rule", "").startswith("FIFO") and not p["dropped"]]
        result["fifo"] = dict(
            categories=m.get("fifo_cfg", {}).get("matkl", {}), enabled=m.get("fifo_cfg", {}).get("enabled", True),
            source=m.get("fifo_cfg", {}).get("source", ""),
            maj_cats=m.get("fifo_cfg", {}).get("maj_cats") or sorted(set(m.get("fifo_cfg", {}).get("matkl", {}).values())),
            articles=len({r["matnr"] for r in valid} & set(fa)), bin_lines=len(fp),
            qty=engine._fmt(sum(float(p["qty"]) for p in fp)),
            no_date_qty=engine._fmt(sum(float(p["qty"]) for p in fp if not p.get("gr_date"))))
        assign_do_numbers(result)
        add_map(result, m["map_price"])
        if stock == "live":                                # stock the plan was built on, for the later live check
            used = {(p["lifnr"], p["lgtyp"], p["lgpla"], p["matnr"]) for p in result["picks"]}
            bs = {}
            for q in m["quants"]:
                k = (q.werks, q.lgtyp, q.lgpla, q.matnr)
                if k in used:
                    bs[k] = bs.get(k, 0.0) + q.verme
            result["build_stock"] = [[*k, v] for k, v in bs.items()]
        RUNS[run_id] = result
        LAST["id"] = run_id
        try:
            save_run(result, raw, f.filename)
            result["logged"] = True
        except Exception:                                  # logging must never block the picklist
            traceback.print_exc()
            result["logged"] = False
        return jsonify(result)
    except Exception as e:
        traceback.print_exc()
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"), 500


# ---------------------------------------------------------------- files
def _style(ws):
    head = PatternFill("solid", fgColor="1F3A5F")
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = head
        c.alignment = Alignment(vertical="center")
    for i, col in enumerate(ws.columns, 1):
        width = max(len(str(c.value or "")) for c in list(col)[:500]) + 2
        ws.column_dimensions[get_column_letter(i)].width = min(max(width, 8), 45)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def _sheet(wb, title, rows, cols):
    ws = wb.create_sheet(title)
    ws.append([h for h, _ in cols])
    for r in rows:
        ws.append([r.get(k, "") for _, k in cols])
    _style(ws)


def _wb_bytes(wb):
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def detail_xlsx(r) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    s = r["summary"]
    info = [("File", r["file"]), ("Planned on", r["created"]), ("Live bin stock (SAP LQUA, read at build)" if r.get("stock_source") == "live" else "Closing bin stock (Snowflake BRONZE.LQUA_SNAPSHOT)", r["asof"]),
            ("Hub routing", "Yes" if r["options"]["hub_routing"] else "No"),
            ("Bin order", "ZIG-ZAG (R_BIN)" if r["options"]["by_bin"] else "Relevant BIN (R_QTY)"),
            ("Min DO qty (P_QTY)", r["options"]["p_qty"]), ("DO size (P_MAX)", r["options"]["p_max"]),
            ("Rows in file", r["rows"]), ("Rows planned (no errors)", r["valid_rows"]),
            ("SAP would reject the file", "YES - fix errors first" if r["sap_would_reject"] else "No"),
            ("Store-allocation groups (STO keys)", s["stos"]), ("Stores", s["stores"]), ("DO groups", s["deliveries"]),
            ("Bin pick lines", s["to_items"]), ("Groups dropped (< min qty)", s["dropped_chunks"]),
            ("STOs to be created in SAP", s["stos"]), ("DOs to be created in SAP", s["deliveries"]),
            ("Portal DO number range", f"{r.get('do_from', '')} - {r.get('do_to', '')}"),
            ("Qty requested", s["req_qty"]), ("Qty after stock cap", s["sto_qty"]),
            ("Qty on final picklist", s["planned_qty"]), ("Qty not picked", s["short_qty"]), ("Fill %", s["fill_pct"]),
            ("Articles without MAP at source plant (MBEW)", s.get("map_missing", "")),
            ("FIFO master (GM MAJ CAT)", (r.get("fifo") or {}).get("source", "") or "config\\fifo_categories.json"),
            ("FIFO MAJ CATs", ", ".join((r.get("fifo") or {}).get("maj_cats", [])) or "-"),
            ("FIFO MATKL codes", ", ".join(f"{k} {v}" for k, v in sorted((r.get("fifo") or {}).get("categories", {}).items())) or "-"),
            ("FIFO rule", "Articles of these categories: bins with no GR date first, then oldest GR date (LQUA-WDATU), "
                          "same date -> bin sequence; pack rule off so the oldest bin is never skipped. Walk order inside a DO stays bin sequence."),
            ("FIFO articles / bin lines / qty",
             f"{(r.get('fifo') or {}).get('articles', 0)} / {(r.get('fifo') or {}).get('bin_lines', 0)} / {(r.get('fifo') or {}).get('qty', 0)}"
             f" (no GR date qty {(r.get('fifo') or {}).get('no_date_qty', 0)})"),
            ("Run id", r.get("run_id", "")),
            ("Note", "Nothing is posted to SAP. Upload the BIN-WISE PICKLIST file to SAP for STO/DO/TO.")]
    ws.append(["Item", "Value"])
    for k, v in info:
        ws.append([k, v])
    _style(ws)
    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 60
    _sheet(wb, "Validation", r["issues"], [("File line", "line"), ("Serial No", "srno"), ("Level", "level"),
           ("DC", "lifnr"), ("Store", "store"), ("Article", "matnr"), ("Message", "message")])
    _sheet(wb, "Store x Article", r["sto_lines"], [("STO #", "sto_no"), ("DC", "lifnr"), ("Store", "store"),
           ("STO plant", "plant"), ("Alloc date", "alloc_d"), ("Alloc no", "alloc_n"), ("Sale/Display", "sale_d"),
           ("Batch", "abatch"), ("Item", "ebelp"), ("Article", "matnr"), ("Requested", "req_qty"),
           ("STO qty", "sto_qty"), ("Picked", "picked"), ("On DOs", "planned"), ("Open", "open_qty"), ("MAP status", "map_avail")])
    _sheet(wb, "DO Groups", r["deliveries"], [("Portal DO no", "do_ref"), ("STO #", "sto_no"), ("DC", "lifnr"),
           ("Store", "store"), ("STO plant", "plant"), ("Section / chunk", "section"), ("Merged section", "raw_section"),
           ("Qty", "qty"), ("Articles", "articles"), ("Bins", "bins"), ("TO items", "to_items"), ("Status", "status")])
    _sheet(wb, "Picklist", r["picks"], [("Portal DO no", "do_ref"), ("STO #", "sto_no"), ("Store", "store"),
           ("Section / chunk", "section"), ("Item", "ebelp"), ("Article", "matnr"), ("Source type", "lgtyp"),
           ("Source bin", "lgpla"), ("Bin sequence", "bin_seq"), ("GR date", "gr_date"), ("Pick rule", "pick_rule"), ("Qty", "qty"), ("MAP status", "map_avail"), ("Pass", "pass_no"), ("Destination", "dest"), ("Dropped", "dropped")])
    _sheet(wb, "Shortfall", r["short"], [("STO #", "sto_no"), ("DC", "lifnr"), ("Store", "store"),
           ("Article", "matnr"), ("Requested", "req_qty"), ("On DOs", "planned"), ("Short", "short_qty"),
           ("Reason", "reason")])
    return _wb_bytes(wb).getvalue()


PICK_COLS = [("Serial No", "srno"), ("Allocation Date", "alloc_d"), ("Allocation Number", "alloc_n"),
             ("VENDOR", "lifnr"), ("MATERIAL NO", "matnr"), ("QUANTITY", "qty"), ("RECEIVING STORE", "store"),
             ("Sale/Display", "sale_d"), ("Batch", "abatch"), ("STORAGE TYPE", "lgtyp"), ("STORAGE BIN", "lgpla"), ("BIN SEQUENCE", "bin_seq"),
             ("SECTION", "raw_section"), ("DO GROUP", "section"), ("PORTAL DO NO", "do_ref"), ("STO PLANT", "plant"),
             ("MAP STATUS", "map_avail"), ("SOURCE SR NO", "src_srno"), ("GR DATE", "gr_date"), ("PICK RULE", "pick_rule")]
NUMERIC_COLS = {"Serial No", "QUANTITY", "SOURCE SR NO"}
DO_LIST_COLS = [("PORTAL DO NO", "do_ref"), ("RECEIVING STORE", "store"), ("STO PLANT", "plant"), ("VENDOR", "lifnr"),
                ("Allocation Date", "alloc_d"), ("Allocation Number", "alloc_n"), ("DO GROUP", "section"),
                ("SECTION", "raw_section"), ("QUANTITY", "qty"), ("ARTICLES", "articles"), ("BINS", "bins"),
                ("BIN LINES", "to_items")]


def picklist_rows(r):
    """Final bin-wise picklist: same 9 SAP upload columns + bin columns; one row per store x article x bin."""
    out = []
    for p in r["picks"]:
        if p["dropped"]:
            continue
        d = p["alloc_d"]
        out.append(dict(p, srno=len(out) + 1, alloc_d=f"{d[6:8]}.{d[4:6]}.{d[0:4]}" if len(d) == 8 else d))
    return out


def picklist_txt(r) -> bytes:
    rows = picklist_rows(r)
    lines = ["\t".join(h for h, _ in PICK_COLS)]
    lines += ["\t".join(str(x.get(k, "")) for _, k in PICK_COLS) for x in rows]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def picklist_xlsx(r) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "PICKLIST"
    ws.append([h for h, _ in PICK_COLS])
    for x in picklist_rows(r):
        ws.append([x.get(k, "") for _, k in PICK_COLS])
    text_cols = {i for i, (h, _) in enumerate(PICK_COLS, 1) if h not in NUMERIC_COLS}
    for row in ws.iter_rows(min_row=2):              # keep codes as text so Excel/SAP don't drop zeros
        for c in row:
            if c.column in text_cols:
                c.value = "" if c.value is None else str(c.value)
                c.number_format = "@"
    _style(ws)
    # one row per DO that SAP will create
    dl = wb.create_sheet("DO LIST")
    dl.append([h for h, _ in DO_LIST_COLS])
    for d in r["deliveries"]:
        if d["status"] != "Planned":
            continue
        a = d["alloc_d"]
        d = dict(d, alloc_d=f"{a[6:8]}.{a[4:6]}.{a[0:4]}" if len(a) == 8 else a)
        dl.append([d.get(k, "") for _, k in DO_LIST_COLS])
    miss = sorted({(p["lifnr"], p["matnr"]) for p in r["picks"] if not p["dropped"] and p.get("map_avail") == "NOT AVAILABLE"})
    if miss:
        ms = wb.create_sheet("MAP NOT AVAILABLE")
        ms.append(["SOURCE PLANT", "MATERIAL NO", "MAP STATUS"])
        for w, mt in miss:
            ms.append([w, mt, "NOT AVAILABLE"])
        _style(ms)
    n = dl.max_row - 1
    dl.append([])
    dl.append([f"DOs to be created in SAP: {n}", f"{r.get('do_from', '')} - {r.get('do_to', '')}"])
    _style(dl)
    return _wb_bytes(wb).getvalue()


# ---------------------------------------------------------------- send to SAP (STO / DO / TO)
@app.post("/api/push/<run_id>")
def push(run_id):
    r = get_run(run_id)
    if not r:
        return jsonify(ok=False, message="Run not found - build the picklist again"), 404
    b = request.get_json(silent=True) or {}
    test = bool(b.get("test", True))
    if not test and r.get("sap_would_reject"):
        return jsonify(ok=False, message="File has validation errors - fix them before posting to SAP"), 400
    user = current_user()
    if not test and not auth.can_post(user):
        return jsonify(ok=False, message="You are not allowed to post to SAP - ask the admin (Users page)"), 403
    res = sap_push.start(r, picklist_rows, _folder_of, LOG_DIR, user["username"], test)
    return jsonify(res), (200 if res.get("ok") else 409)


def _split_job(st):
    """Copy of a push job with bin / article / qty split out of each SAP message."""
    if not st:
        return st
    st = dict(st)
    st["results"] = [dict(x, **{k: v for k, v in sap_push.split_fields(x.get("status") or "", x.get("msg") or "").items()
                                if k != "issues"}) for x in st.get("results") or []]
    return st


@app.get("/api/push-active")
def push_active():
    return jsonify(ok=True, jobs=sap_push.active())


@app.get("/api/push/<run_id>")
def push_status(run_id):
    cfg = sap_push.load_config()
    return jsonify(ok=True, job=_split_job(sap_push.last_status(run_id, _folder_of)), can_post=auth.can_post(current_user()),
                   sap={k: cfg.get(k) for k in ("mode", "env", "enabled", "fm")})


@app.get("/api/push/<run_id>/export")
def push_export(run_id):
    st = sap_push.last_status(run_id, _folder_of)
    if not st:
        return "No SAP result for this run", 404
    wb = Workbook()
    ws = wb.active
    ws.title = "SAP RESULT"
    ws.append(["Portal DO no", "Store", "DO group", "STO", "DO", "TO", "Status", "Issue type", "Storage bin", "Article",
               "Plant", "Need qty", "Available qty", "Short qty", "Issues in message", "Message"])
    dc = next((r.get("dc") for r in _log_rows() if r.get("run_id") == run_id), "")
    recs = []
    for x in st["results"]:
        f = sap_push.split_fields(x.get("status") or "", x.get("msg") or "")
        ws.append([x.get("pdo"), x.get("store"), x.get("grp"), x.get("ebeln"), x.get("vbeln"), x.get("tanum"),
                   sap_push.STATUS_TEXT.get(x.get("status"), x.get("status")), f["err_type"], f["bin"], f["article"],
                   f["plant"], f["need"], f["avail"], f["short"], f["n_issues"], x.get("msg")])
        recs.append(dict(pdo=x.get("pdo"), store=x.get("store"), dc=dc, posted=st.get("finished") or st.get("started", ""),
                         env=(st.get("env") or "").upper(), run_id=run_id, issues=f["issues"]))
    for row in ws.iter_rows(min_row=2):
        for c in row:
            if c.column in (1, 4, 5, 6, 10):
                c.value = "" if c.value is None else str(c.value)
                c.number_format = "@"
    _style(ws)
    _issue_sheets(wb, recs)
    kind = "SIMULATION" if st.get("test") else "POSTING"
    return send_file(_wb_bytes(wb), as_attachment=True,
                     download_name=f"SAP_{kind}_{run_id}_{dt.datetime.now():%Y%m%d_%H%M}.xlsx")


@app.get("/sap-settings")
def sap_settings_page():
    return send_from_directory(app.static_folder, "sap_settings.html")


@app.route("/api/sap/config", methods=["GET", "POST"])
def api_sap_config():
    if request.method == "POST":
        sap_push.save_config(request.get_json(silent=True) or {}, session["user"])
    return jsonify(ok=True, config=sap_push.load_config())


@app.post("/api/sap/test")
def api_sap_test():
    return jsonify(sap_push.test_connection())


# ---------------------------------------------------------------- live bin x article stock (view only)
@app.post("/api/livestock/<run_id>")
def livestock_start(run_id):
    r = get_run(run_id)
    if not r:
        return jsonify(ok=False, message="Run not found - build the picklist again"), 404
    res = live_stock.start(r, picklist_rows, _folder_of)
    return jsonify(res), (200 if res.get("ok") else 409)


@app.get("/api/livestock/<run_id>")
def livestock_status(run_id):
    return jsonify(ok=True, job=live_stock.last(run_id, _folder_of))


@app.get("/api/livestock/<run_id>/file")
def livestock_file(run_id):
    j = live_stock.last(run_id, _folder_of)
    folder = _folder_of(run_id)
    if not j or not j.get("file") or not folder:
        return "No live stock check for this run yet", 404
    return send_file(os.path.join(folder, j["file"]), as_attachment=True, download_name=j["file"])


# ---------------------------------------------------------------- article listing check (view only)
@app.post("/api/listing/<run_id>")
def listing_start(run_id):
    r = get_run(run_id)
    if not r:
        return jsonify(ok=False, message="Run not found - build the picklist again"), 404
    res = listing.start(r, picklist_rows, _folder_of)
    return jsonify(res), (200 if res.get("ok") else 409)


@app.get("/api/listing/<run_id>")
def listing_status(run_id):
    return jsonify(ok=True, job=listing.last(run_id, _folder_of))


@app.get("/api/listing/<run_id>/file")
def listing_file(run_id):
    j = listing.last(run_id, _folder_of)
    folder = _folder_of(run_id)
    if not j or not j.get("file") or not folder:
        return "No listing check for this run yet", 404
    return send_file(os.path.join(folder, j["file"]), as_attachment=True, download_name=j["file"])


@app.get("/api/listing/<run_id>/upload")
def listing_upload_file(run_id):
    j = listing.last(run_id, _folder_of)
    folder = _folder_of(run_id)
    up = ((j or {}).get("summary") or {}).get("upload_file")
    if not up or not folder or not os.path.exists(os.path.join(folder, up)):
        return "No upload file for this check - run the listing check again", 404
    return send_file(os.path.join(folder, up), as_attachment=True, download_name=up)


# ---------------------------------------------------------------- SAP DO log: portal DO -> SAP STO / DO / TO
_DOSTAT = {"t": 0.0, "key": None, "map": {}, "err": ""}
_DOSTAT_LOCK = threading.Lock()


def _live_do_status(rows, force=False):
    """Live SAP status of every created DO (LIKP), cached 2 min. Returns (map, error):
    map[(env, vbeln)] = (wbstk, gbstk, wadat_ist); a created DO missing from LIKP = deleted in SAP."""
    import time as _t
    import live_stock
    want = {}
    for r in rows:
        if r.get("do"):
            want.setdefault((r["env"] or "PROD").lower(), set()).add(r["do"].zfill(10))
    key = tuple(sorted((e, len(v)) for e, v in want.items()))
    with _DOSTAT_LOCK:
        if not force and _DOSTAT["key"] == key and _t.time() - _DOSTAT["t"] < 120:
            return _DOSTAT["map"], _DOSTAT["err"]
        cfg = sap_push.load_config(with_secrets=True)
        out, err = {}, ""
        try:
            for env, dos in want.items():
                dos = sorted(dos)
                for i in range(0, len(dos), 200):
                    part = dos[i:i + 200]
                    lines = ["VBELN IN ("] + [f"'{d}'" + ("," if k < len(part) - 1 else ")") for k, d in enumerate(part)]
                    for v, wb, gb, wi in live_stock._rfc_read(cfg, env, "LIKP", ["VBELN", "WBSTK", "GBSTK", "WADAT_IST"], lines):
                        out[(env, v)] = (wb, gb, wi)
        except Exception as e:                       # SAP not reachable: show the log as it is, delete nothing
            traceback.print_exc()
            out, err = None, f"{type(e).__name__}: {e}"[:200]
        _DOSTAT.update(t=_t.time(), key=key, map=out, err=err)
        return out, err


def _with_do_status(rows, force=False):
    """Adds do_status to every row; drops DOs that were deleted in SAP. Returns (kept, deleted, error)."""
    st, err = _live_do_status(rows, force)
    kept, deleted = [], []
    for r in rows:
        if not r.get("do"):
            r["do_status"] = "Not created"
            kept.append(r)
            continue
        if st is None:
            r["do_status"] = "SAP status not available"
            kept.append(r)
            continue
        x = st.get(((r["env"] or "PROD").lower(), r["do"].zfill(10)))
        if x is None:
            r["do_status"] = "Deleted in SAP"
            deleted.append(r)
            continue
        wb, gb, wi = x
        if wb == "C":
            d = wi[6:8] + "-" + wi[4:6] + "-" + wi[0:4] if len(wi) == 8 and wi.strip("0") else ""
            r["do_status"] = "PGI done" + (f" {d}" if d else "")
        elif wb == "B":
            r["do_status"] = "PGI partial"
        else:
            r["do_status"] = "Open - PGI pending"
        kept.append(r)
    return kept, deleted, err


_DOQTY = {"t": 0.0, "map": {}, "asof": "", "err": ""}


def _do_qty():
    """(run_id, portal DO) -> (portal DO qty, SAP DO qty) from GOLD.ZSTODO5_DO_DAILY (cached 2 min)."""
    import time as _t
    with _DOSTAT_LOCK:
        if _t.time() - _DOQTY["t"] < 120:
            return _DOQTY
        try:
            conn = data.connect()
            try:
                cur = conn.cursor()
                cur.execute("SELECT RUN_ID, PORTAL_DO, PLAN_QTY, SAP_DO_QTY, LOADED_AT::varchar "
                            "FROM V2RETAIL.GOLD.ZSTODO5_DO_DAILY")
                m, asof = {}, ""
                for rid, pdo, pq, sq, la in cur:
                    m[(str(rid), str(pdo))] = (pq, sq)
                    asof = max(asof, la or "")
            finally:
                conn.close()
            _DOQTY.update(t=_t.time(), map=m, asof=asof, err="")
        except Exception as e:
            traceback.print_exc()
            _DOQTY.update(t=_t.time(), err=f"{type(e).__name__}: {e}"[:200])
        return _DOQTY


def _with_qty(rows):
    """Portal DO qty / SAP DO qty / difference / qty status on every DO log row (user 14-11-2026)."""
    q = _do_qty()["map"]
    for r in rows:
        pq, sq = q.get((r.get("run_id", ""), r.get("pdo", "")), (None, None))
        r["pqty"] = round(pq) if pq is not None else ""
        if r.get("created") != "Y":
            sq = 0 if pq is not None else None
        elif r.get("do_status") == "Deleted in SAP":
            sq = 0
        r["sqty"] = round(sq) if sq is not None else ""
        r["qdiff"] = round(pq - sq) if pq is not None and sq is not None else ""
        r["qstat"] = ("Not in report yet" if pq is None else "SAP DO not created" if r.get("created") != "Y"
                      else "SAP DO deleted" if r.get("do_status") == "Deleted in SAP" else "SAP qty pending"
                      if sq is None else "Match" if r["qdiff"] == 0 else "SAP DO less" if r["qdiff"] > 0 else "SAP DO more")
    return rows


def _dolog_filtered(args):
    rows = sap_push.do_log(_log_rows(), _folder_of)
    rows, deleted, st_err = _with_do_status(rows, args.get("refresh") == "1")
    if args.get("deleted") == "1":
        rows = deleted
    _with_qty(rows)
    _dolog_filtered.last = (len(deleted), st_err)
    d, st, env, dc, q, et, bt, al = (args.get(k, "").strip() for k in ("date", "status", "env", "dc", "q", "etype", "batch", "alloc"))
    q = q.lower()
    res = []
    for r in rows:
        if d and r["date"] != d:
            continue
        if st == "created" and r["created"] != "Y" or st == "failed" and r["status"] != "E"                 or st == "nto" and r["status"] != "W" or st in ("S", "D") and r["status"] != st:
            continue
        if env and r["env"] != env.upper() or dc and r["dc"] != dc or et and r.get("err_type") != et:
            continue
        if bt and r.get("batch") != bt or al and al not in (r.get("alloc") or "").split(", "):
            continue
        qs = args.get("qstat", "")
        if qs == "diff" and r.get("qstat") in ("Match", "", "Not in report yet") or qs and qs != "diff" and r.get("qstat") != qs:
            continue
        ds = args.get("dostat", "")
        if ds and not r.get("do_status", "").startswith(ds):
            continue
        if q and q not in " ".join(str(r[k]) for k in ("pdo", "store", "sto", "do", "to", "file", "msg", "run_id", "bin", "article", "plant", "alloc")).lower():
            continue
        res.append(r)
    return rows, res


@app.get("/api/dolog")
def dolog():
    rows, res = _dolog_filtered(request.args)
    cnt = lambda rs, f: sum(1 for r in rs if f(r))
    return jsonify(ok=True, total=len(rows), rows=res[:3000], shown=len(res), limited=len(res) > 3000,
                   dates=sorted({r["date"] for r in rows}, key=lambda d: d[6:10] + d[3:5] + d[0:2], reverse=True),
                   dcs=sorted({r["dc"] for r in rows}), envs=sorted({r["env"] for r in rows}),
                   batches=list(dict.fromkeys(r["batch"] for r in rows)),
                   deleted=_dolog_filtered.last[0], status_error=_dolog_filtered.last[1],
                   pgi_done=sum(1 for r in res if r.get("do_status", "").startswith("PGI done")),
                   pqty=sum(r["pqty"] for r in res if r.get("pqty") != ""),
                   sqty=sum(r["sqty"] for r in res if r.get("sqty") != ""),
                   qdiff=sum(r["qdiff"] for r in res if r.get("qdiff") != ""),
                   qmis=sum(1 for r in res if r.get("qstat") not in ("Match", "", "Not in report yet")),
                   qty_asof=_DOQTY["asof"], qty_error=_DOQTY["err"],
                   allocs=sorted({a for r in rows for a in (r.get("alloc") or "").split(", ") if a}),
                   counts=dict(pdos=len(res), created=cnt(res, lambda r: r["created"] == "Y"),
                               full=cnt(res, lambda r: r["status"] == "S"), nto=cnt(res, lambda r: r["status"] == "W"),
                               earlier=cnt(res, lambda r: r["status"] == "D"), failed=cnt(res, lambda r: r["status"] == "E")))


def _issue_sheets(wb, res):
    """ISSUE LINES + BIN SHORT BY BIN sheets from rows with pdo/store/dc/posted/env/run_id/issues."""
    il = wb.create_sheet("ISSUE LINES")
    icols = ["Posted on", "Portal DO no", "Store", "DC", "Issue type", "Storage bin", "Article", "Plant",
             "Need qty", "Available qty", "Short qty", "SAP system", "Run id"]
    il.append(icols)
    for r in res:
        for x in r.get("issues") or []:
            sh = x["need"] - x["avail"] if isinstance(x["need"], (int, float)) and isinstance(x["avail"], (int, float)) else ""
            il.append([r.get("posted", ""), r["pdo"], r["store"], r.get("dc", ""), x["err_type"], x["bin"], x["article"], x["plant"],
                       x["need"], x["avail"], sh, r.get("env", ""), r.get("run_id", "")])
    for row in il.iter_rows(min_row=2):
        for c in row:
            if c.column in (2, 7, 13):
                c.value = "" if c.value is None else str(c.value)
                c.number_format = "@"
    bs = wb.create_sheet("BIN SHORT BY BIN")
    bs.append(["Storage bin", "Article", "DC", "Portal DOs", "Need qty", "Available qty (SAP)", "Short qty"])
    agg = {}
    for r in res:
        for x in r.get("issues") or []:
            if x["err_type"] == "Bin short":
                a = agg.setdefault((x["bin"], x["article"], r.get("dc", "")), [set(), 0, x["avail"]])
                a[0].add(r["pdo"]); a[1] += x["need"] if isinstance(x["need"], (int, float)) else 0
    for (b, m, dcx), (pdos, need, av) in sorted(agg.items(), key=lambda kv: -len(kv[1][0])):
        bs.append([b, m, dcx, len(pdos), need, av, need - av if isinstance(av, (int, float)) else ""])
    for row in bs.iter_rows(min_row=2):
        row[1].value = str(row[1].value); row[1].number_format = "@"
    _style(il)
    _style(bs)


@app.get("/api/dolog/export")
def dolog_export():
    _, res = _dolog_filtered(request.args)
    wb = Workbook()
    ws = wb.active
    ws.title = "SAP DO LOG"
    cols = [("Batch", "batch"), ("Allocation no", "alloc"), ("Posted on", "posted"), ("Portal DO no", "pdo"), ("Result", "result"), ("DO created", "created"),
            ("SAP STO", "sto"), ("SAP DO", "do"), ("SAP TO", "to"), ("Portal DO qty", "pqty"), ("SAP DO qty (incl. split deliveries)", "sqty"),
            ("Diff: Portal DO - SAP DO", "qdiff"), ("Portal vs SAP qty", "qstat"), ("Store", "store"), ("DC", "dc"),
            ("DO group", "grp"), ("Current DO status (SAP)", "do_status"), ("Issue type", "err_type"), ("Storage bin", "bin"), ("Article", "article"),
            ("Plant", "plant"), ("Need qty", "need"), ("Available qty", "avail"), ("Short qty", "short"),
            ("Issues in message", "n_issues"), ("Message", "msg"), ("SAP system", "env"), ("Posted by", "user"),
            ("Attempts", "attempts"), ("Picklist file", "file"), ("Run id", "run_id")]
    ws.append([h for h, _ in cols])
    for r in res:
        ws.append([r[k] for _, k in cols])
    for row in ws.iter_rows(min_row=2):
        for c in row:
            if c.column in (2, 4, 7, 8, 9, 20, 31):
                c.value = "" if c.value is None else str(c.value)
                c.number_format = "@"
    _issue_sheets(wb, res)
    bw = wb.create_sheet("BATCH SUMMARY")
    bw.append(["Batch", "Allocation no", "SAP system", "Portal DOs", "DO created", "STO+DO+TO", "TO failed",
               "Created earlier", "Failed", "Stores"])
    agg = {}
    for r in res:
        a = agg.setdefault((r["batch"], r.get("alloc", ""), r["env"]), [0, 0, 0, 0, 0, 0, set()])
        a[0] += 1; a[1] += r["created"] == "Y"; a[2] += r["status"] == "S"; a[3] += r["status"] == "W"
        a[4] += r["status"] == "D"; a[5] += r["status"] == "E"; a[6].add(r["store"])
    for (b, al, e), a in agg.items():
        bw.append([b, al, e, *a[:6], len(a[6])])
    _style(bw)
    sm = wb.create_sheet("SUMMARY")
    sm.append(["Portal DOs", "DO created", "of which STO+DO+TO", "of which TO failed", "created earlier", "Failed"])
    sm.append([len(res), sum(r["created"] == "Y" for r in res), sum(r["status"] == "S" for r in res),
               sum(r["status"] == "W" for r in res), sum(r["status"] == "D" for r in res),
               sum(r["status"] == "E" for r in res)])
    _style(ws)
    _style(sm)
    return send_file(_wb_bytes(wb), as_attachment=True,
                     download_name=f"SAP_DO_LOG_{dt.datetime.now():%Y%m%d_%H%M}.xlsx")


_ARTQ = {}


def _sap_art_qty(run_ids):
    """(run_id, portal DO, article) -> SAP DO qty from GOLD.ZSTODO5_DO_ART (cached 2 min per run set) + loaded at."""
    import time as _t
    key = tuple(sorted(run_ids))
    c = _ARTQ.get(key)
    if c and _t.time() - c[0] < 120:
        return c[1], c[2]
    m, asof = {}, ""
    if key:
        conn = data.connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT RUN_ID, PORTAL_DO, ARTICLE, ART_DO_QTY, LOADED_AT::varchar FROM V2RETAIL.GOLD.ZSTODO5_DO_ART "
                        "WHERE RUN_ID IN (" + ",".join(["%s"] * len(key)) + ")", key)
            for rid, pdo, art, q, la in cur:
                m[(str(rid), str(pdo), str(art).lstrip("0"))] = q
                asof = max(asof, la or "")
        finally:
            conn.close()
    _ARTQ.clear()
    _ARTQ[key] = (_t.time(), m, asof)
    return m, asof


@app.get("/api/dolog/export_art")
def dolog_export_art():
    """User 17-11-2026: DO x article Excel with the gap portal qty vs SAP DO qty (same filters as the DO log)."""
    _, res = _dolog_filtered(request.args)
    try:
        sapq, asof = _sap_art_qty({r["run_id"] for r in res})
        sap_err = ""
    except Exception as e:
        traceback.print_exc()
        sapq, asof, sap_err = {}, "", f"{type(e).__name__}: {e}"[:200]
    in_rep = {(k[0], k[1]) for k in sapq}
    by_do = {}
    for k in sapq:
        by_do.setdefault((k[0], k[1]), set()).add(k[2])
    rows = []
    for r in res:
        folder = _folder_of(r["run_id"])
        plan = sap_push.plan_art(folder).get(r["pdo"], {}) if folder else {}
        skip = {}
        for x in r.get("skipped") or []:
            skip.setdefault(str(x.get("article", "")).lstrip("0"), []).append(x)
        dk = (r["run_id"], r["pdo"])
        created = r["created"] == "Y" and r.get("do_status") != "Deleted in SAP"
        for a in sorted(set(plan) | by_do.get(dk, set()) | set(skip)):
            pq, bins = plan.get(a, [0.0, set()])
            if not created:
                sq = 0.0
            elif dk in in_rep:
                sq = sapq.get((r["run_id"], r["pdo"], a))
                sq = 0.0 if sq is None and (r["run_id"], r["pdo"], a) not in sapq else sq
            else:
                sq = None
            gap = round(pq - sq, 3) if sq is not None else ""
            if not created:
                why = "SAP DO deleted" if r.get("do_status") == "Deleted in SAP" else "SAP DO not created"
            elif sq is None:
                why = "SAP qty pending (report not refreshed yet)"
            elif gap == 0:
                why = "Match"
            elif gap > 0:
                why = "SAP DO less" if sq else "Not in SAP DO"
            else:
                why = "SAP DO more"
            reason = "; ".join(f"{x.get('action', 'skipped')}: {x.get('reason', '')}" + (
                f" (posted {x.get('posted_qty')})" if x.get("action") == "reduced" else "") for x in skip.get(a, []))
            if not reason and why != "Match" and r["status"] == "E":
                reason = r.get("msg", "")
            rows.append([r.get("batch", ""), r.get("alloc", ""), r.get("posted", ""), r["pdo"], r["store"], r.get("dc", ""),
                         r.get("sto", ""), r.get("do", ""), r.get("to", ""), r.get("do_status", ""), r.get("result", ""), a,
                         ", ".join(sorted(bins)), round(pq, 3), "" if sq is None else round(sq, 3), gap, why, reason,
                         r.get("env", ""), r.get("run_id", "")])
    cols = ["Batch", "Allocation no", "Posted on", "Portal DO no", "Store", "DC", "SAP STO", "SAP DO", "SAP TO",
            "Current DO status (SAP)", "Result", "Article", "Bins (type/bin)", "Portal qty", "SAP DO qty",
            "Gap: Portal - SAP", "Gap status", "Reason (portal skip / reduce / SAP message)", "SAP system", "Run id"]
    import xlsxwriter
    buf = io.BytesIO()
    wb = xlsxwriter.Workbook(buf, {"in_memory": True, "strings_to_numbers": False, "strings_to_formulas": False})
    hf = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#1F3A5F", "valign": "vcenter"})
    tf = wb.add_format({"num_format": "@"})

    def sheet(name, head, data, text_cols=()):
        ws = wb.add_worksheet(name)
        ws.write_row(0, 0, head, hf)
        wid = [len(h) + 2 for h in head]
        for i, row in enumerate(data, 1):
            for k, v in enumerate(row):
                if v is None or v == "":
                    continue
                if k in text_cols:
                    ws.write_string(i, k, str(v), tf)
                elif isinstance(v, (int, float)):
                    ws.write_number(i, k, v)
                else:
                    ws.write_string(i, k, str(v))
                if i <= 500:
                    wid[k] = max(wid[k], len(str(v)) + 2)
        for k, w in enumerate(wid):
            ws.set_column(k, k, min(max(w, 8), 45), tf if k in text_cols else None)
        ws.freeze_panes(1, 0)
        ws.autofilter(0, 0, max(len(data), 1), len(head) - 1)

    txt = (1, 3, 6, 7, 8, 11, 19)
    sheet("DO ARTICLE", cols, rows, txt)
    sheet("GAP ONLY", cols, [x for x in rows if x[16] != "Match"], txt)
    agg = {}
    for row in rows:
        x = agg.setdefault((row[11], row[5]), [set(), 0.0, 0.0, set()])
        x[0].add(row[3])
        x[1] += row[13]
        x[2] += row[14] or 0
        if row[16] != "Match":
            x[3].add(row[3])
    sheet("ARTICLE SUMMARY", ["Article", "DC", "Portal DOs", "Portal qty", "SAP DO qty", "Gap: Portal - SAP", "DOs with gap"],
          [[k[0], k[1], len(v[0]), round(v[1], 3), round(v[2], 3), round(v[1] - v[2], 3), len(v[3])]
           for k, v in sorted(agg.items(), key=lambda kv: -(kv[1][1] - kv[1][2]))], (0,))
    g = {}
    for row in rows:
        x = g.setdefault(row[16], [0, set(), 0.0, 0.0, 0.0])
        x[0] += 1
        x[1].add(row[3])
        x[2] += row[13]
        x[3] += row[14] or 0
        x[4] += row[15] or 0
    sm = [[k, x[0], len(x[1]), round(x[2], 3), round(x[3], 3), round(x[4], 3)] for k, x in sorted(g.items(), key=lambda kv: -kv[1][0])]
    sm += [[], [f"SAP DO qty from GOLD.ZSTODO5_DO_ART, as of {asof or '-'}" + (f" - ERROR {sap_err}" if sap_err else "")]]
    sheet("SUMMARY", ["Gap status", "Lines", "Portal DOs", "Portal qty", "SAP DO qty", "Gap qty"], sm)
    wb.close()
    buf.seek(0)
    return send_file(buf, as_attachment=True,
                     download_name=f"SAP_DO_ARTICLE_GAP_{dt.datetime.now():%Y%m%d_%H%M}.xlsx")


# ---------------------------------------------------------------- why not picked (per run)
@app.route("/api/notpicked/<run_id>", methods=["GET", "POST"])
def notpicked_report(run_id):
    folder = _folder_of(run_id)
    res = None if request.method == "POST" else notpicked.last(folder)
    if res is None:
        r = get_run(run_id)
        if not r or not folder:
            return jsonify(ok=False, message="Run not found"), 404
        try:
            res = notpicked.build(r, folder)
        except Exception as e:
            return jsonify(ok=False, message=f"{type(e).__name__}: {e}"), 500
    return jsonify(ok=True, report=res)


@app.get("/api/notpicked/<run_id>/file")
def notpicked_file(run_id):
    folder = _folder_of(run_id)
    res = notpicked.last(folder)
    if not res:
        return "No report yet", 404
    return send_file(os.path.join(folder, res["file"]), as_attachment=True, download_name=res["file"])


# ---------------------------------------------------------------- MSA putaway bin suggestion (per material document)
@app.get("/putaway")
def putaway_page():
    return send_from_directory(app.static_folder, "putaway.html")


@app.post("/api/putaway")
def putaway_start():
    b = request.get_json(silent=True) or {}
    res = putaway.start(b.get("mblnr"), b.get("mjahr"), current_user()["username"])
    return jsonify(res), (200 if res.get("ok") else 409)


@app.get("/api/putaway/recent")
def putaway_recent():
    return jsonify(ok=True, items=putaway.recent())


@app.get("/api/putaway/<jid>")
def putaway_status(jid):
    return jsonify(ok=True, job=putaway.get(jid))


@app.get("/api/putaway/<jid>/file")
def putaway_file(jid):
    j = putaway.get(jid)
    if not j or not j.get("file"):
        return "No file for this suggestion", 404
    return send_file(os.path.join(putaway.OUT, j["file"]), as_attachment=True, download_name=os.path.basename(j["file"]))


# ---------------------------------------------------------------- Store V01 picklist (HU -> 0001 display / store MSA bin)
@app.get("/v01pick")
def v01pick_page():
    return send_from_directory(app.static_folder, "v01pick.html")


@app.get("/v01pick/logic")
def v01pick_logic_page():   # 20-11-2026 process logic + masters of the V01 picklist
    return send_from_directory(app.static_folder, "v01pick_logic.html")


@app.post("/api/v01pick")
def v01pick_start():
    b = request.get_json(silent=True) or {}
    res = v01pick.start(b.get("store"), current_user()["username"])
    return jsonify(res), (200 if res.get("ok") else 409)


# ---- V01 picklist for ALL active stores at one time (24-11-2026)
@app.get("/v01pick/all")
def v01pick_all_page():
    return send_from_directory(app.static_folder, "v01pick_all.html")


@app.get("/api/v01pick/bulk/stores")
def v01bulk_stores():
    try:
        return jsonify(ok=True, stores=v01bulk.active_stores())
    except Exception as e:
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"[:300]), 500


@app.post("/api/v01pick/bulk/start")
def v01bulk_start():
    b = request.get_json(silent=True) or {}
    res = v01bulk.start(b.get("stores") or [], current_user()["username"], b.get("workers") or 6)
    return jsonify(res), (200 if res.get("ok") else 409)


@app.get("/api/v01pick/bulk/list")
def v01bulk_list():
    return jsonify(ok=True, items=v01bulk.recent())


@app.get("/api/v01pick/bulk/<bid>")
def v01bulk_status(bid):
    b = v01bulk.get(bid)
    return (jsonify(ok=True, bulk=v01bulk.view(b)) if b else (jsonify(ok=False, error="Run not found"), 404))


@app.post("/api/v01pick/bulk/<bid>/cancel")
def v01bulk_cancel(bid):
    return jsonify(v01bulk.cancel(bid))


@app.get("/api/v01pick/bulk/<bid>/report")
def v01bulk_report(bid):
    b = v01bulk.get(bid)
    if not b:
        return "Run not found", 404
    if b["state"] == "running" or not b.get("report"):   # running: build a progress report of the stores done so far
        if b["state"] != "running" and not b.get("report"):
            b["report"] = v01bulk.build_report(b)
            v01bulk._save(b)
        p = v01bulk.build_report(b) if b["state"] == "running" else b["report"]
    else:
        p = b["report"]
    return send_file(os.path.join(v01pick.OUT, p), as_attachment=True, download_name=os.path.basename(p))


@app.get("/api/v01pick/bulk/<bid>/zip")
def v01bulk_zip(bid):
    b = v01bulk.get(bid)
    if not b:
        return "Run not found", 404
    p = v01bulk.zip_files(b)
    return send_file(p, as_attachment=True, download_name=os.path.basename(p))


# ---- MSA (V02) picklist for ALL active stores at one time (24-11-2026) - twin of the V01 routes above
@app.get("/msapick/all")
def msapick_all_page():
    return send_from_directory(app.static_folder, "v01pick_all.html")


@app.get("/api/msapick/bulk/stores")
def msabulk_stores():
    try:
        stock = "live" if request.args.get("stock") == "live" else "sf"
        return jsonify(ok=True, stores=msabulk.active_stores(stock=stock), stock=stock)
    except Exception as e:
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"[:300]), 500


@app.post("/api/msapick/bulk/start")
def msabulk_start():
    b = request.get_json(silent=True) or {}
    res = msabulk.start(b.get("stores") or [], current_user()["username"], b.get("workers") or 6, b.get("stock") or "sf")
    return jsonify(res), (200 if res.get("ok") else 409)


@app.get("/api/msapick/bulk/list")
def msabulk_list():
    return jsonify(ok=True, items=msabulk.recent())


@app.get("/api/msapick/bulk/<bid>")
def msabulk_status(bid):
    b = msabulk.get(bid)
    return (jsonify(ok=True, bulk=msabulk.view(b)) if b else (jsonify(ok=False, error="Run not found"), 404))


@app.post("/api/msapick/bulk/<bid>/cancel")
def msabulk_cancel(bid):
    return jsonify(msabulk.cancel(bid))


@app.get("/api/msapick/bulk/<bid>/report")
def msabulk_report(bid):
    b = msabulk.get(bid)
    if not b:
        return "Run not found", 404
    if b["state"] == "running":
        p = msabulk.build_report(b)
    else:
        if not b.get("report"):
            b["report"] = msabulk.build_report(b)
            msabulk._save(b)
        p = b["report"]
    return send_file(os.path.join(msapick.OUT, p), as_attachment=True, download_name=os.path.basename(p))


@app.get("/api/msapick/bulk/<bid>/zip")
def msabulk_zip(bid):
    b = msabulk.get(bid)
    if not b:
        return "Run not found", 404
    p = msabulk.zip_files(b)
    return send_file(p, as_attachment=True, download_name=os.path.basename(p))


@app.get("/api/v01pick/recent")
def v01pick_recent():
    a = request.args
    return jsonify(ok=True, items=v01pick.recent(a.get("store", ""), a.get("dfrom", ""), a.get("dto", ""),
                                                 a.get("tfrom", ""), a.get("tto", ""), a.get("q", "")))


@app.get("/api/v01pick/<jid>")
def v01pick_status(jid):
    return jsonify(ok=True, job=_no_pmn(v01pick.get(jid)))


def _no_pmn(j):
    """Status payload without the big ZWM_PICKMRPN report rows (downloaded via /pmreport)."""
    if not j:
        return j
    return dict({k: v for k, v in j.items() if k != "pmn_rows"}, has_pmn=bool(j.get("pmn_rows")))


def _pmn_report(mod, jid, kind):
    """ZWM_PICKMRPN detailed report xlsx for a V01 / MSA picklist run (23-11-2026)."""
    j = mod.get(jid)
    if not j or not j.get("pmn_rows"):
        return ("No ZWM_PICKMRPN report for this run - runs made before 23-11-2026 11:15 don't have it; "
                "generate the picklist again"), 404
    folder = os.path.join(mod.OUT, os.path.dirname(j.get("file") or "")) if j.get("file") else mod.OUT
    name = f"ZWM_PICKMRPN_{j['store']}_{j.get('pick_no') or jid}.xlsx"
    path = os.path.join(folder, name)
    if kind == "MSA":
        n_before = max(len(r) for r in j["pmn_rows"])
        mod.add_extra_cols(j)
        if max(len(r) for r in j["pmn_rows"]) != n_before and os.path.exists(path):
            os.remove(path)                              # cached before the 30-11-2026 extra columns
    if not os.path.exists(path):
        pm = j.get("pickmrp") or {}
        notes = [f"ZWM_PICKMRPN detailed report - store {j['store']} - {kind} run {j.get('finished', '')} by {j.get('user', '')}"
                 + (f" - picklist {j['pick_no']}" if j.get("pick_no") else ""),
                 "Columns, order and headers = ALV of t-code ZWM_PICKMRPN (program ZVAR_ART_RATIO4, FORM FCAT, PRD).",
                 "Values = Python port of ZVAR_ART_RATIO4 FORM GET_DATA (pickmrpn.py) on the live SAP masters / stock read "
                 "for this picklist run, all articles of the store - the same numbers ZWM_PICKMRPN gives for that moment.",
                 "This report is information only: the portal picklist quantities themselves still come from the "
                 "ZWM_PICKMRP logic (ZVAR_ART_RATIO_TEST1)" + (", V01 stock counted as pickable." if kind == "V01" else "."),
                 f"ROL {pm.get('rol', '')} / days {pm.get('days', '')} / sale {pm.get('sale_from', '')}-{pm.get('sale_to', '')}"
                 if pm else "",
                 "Last 4 columns (portal, not in SAP): LAST PIECE SWEEP = ZWM_PICKMRP last-piece sweep qty (RATIO4 has no "
                 "sweep, so FINAL PICK is lower); PORTAL TOTAL PICK = ZWM_PICKMRP total pick need; PICKLIST QTY (MSA BINS) = "
                 "qty on this picklist (sum = Pick pcs); NOT IN MSA = need not found in the MSA bins." if kind == "MSA" else ""]
        pickmrp.write_sap_report(path, j["pmn_rows"], [n for n in notes if n])
    return send_file(path, as_attachment=True, download_name=name)


# ---- Run log (Excel) of all V01 / MSA picklist runs (user 23-11-2026: "add the run log in both picklists")
def _runlog_xlsx(kind, items, filt):
    import xlsxwriter
    bio = io.BytesIO()
    wb = xlsxwriter.Workbook(bio, {"in_memory": True})
    h = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#1F3A5F", "text_wrap": True, "valign": "top"})
    num = wb.add_format({"num_format": "#,##0.###"})
    txt = wb.add_format({"num_format": "@"})
    envs = ("prod", "qa", "dev")

    def when(x):
        try:
            w = dt.datetime.strptime(x.get("started") or "", "%d-%m-%Y %H:%M:%S")
            return w.strftime("%d-%m-%Y"), w.strftime("%H:%M:%S"), w
        except ValueError:
            return "", "", None

    def secs(x, w):
        try:
            return round((dt.datetime.strptime(x.get("finished") or "", "%d-%m-%Y %H:%M:%S") - w).total_seconds())
        except (ValueError, TypeError):
            return ""

    def status(x):
        return "running" if x.get("state") == "running" else ("error" if x.get("error") else "ready")

    if kind == "V01":
        cols = ["Picklist no", "Store", "Date", "Time", "Run of day", "Started", "Finished", "Run secs", "Generated by",
                "Status", "Error", "Store has MSA", "HUs", "Lines", "Articles", "V01 pcs", "To 0001", "To MSA", "No-HU pcs",
                "Deliveries", "PICKMRP need (0001)", "PICKMRP articles", "Excluded pcs (non-trading)", "Excel file"]

        def base(x, d, t, w):
            s = x.get("summary") or {}
            return [x.get("pick_no") or "", x.get("store", ""), d, t, x.get("run_of_day") or "", x.get("started", ""),
                    x.get("finished", ""), secs(x, w), x.get("user", ""), status(x), x.get("error", ""),
                    "yes" if x.get("has_msa") else "no", s.get("hus"), s.get("lines"), s.get("articles"), s.get("pcs"),
                    s.get("to_0001"), s.get("to_msa"), s.get("no_hu"), s.get("deliveries"), s.get("pm_need"),
                    s.get("pm_arts"), s.get("excl_pcs"), os.path.basename(x.get("file") or "")]
    else:
        cols = ["Run", "Store", "Date", "Time", "Started", "Finished", "Run secs", "Generated by", "Status", "Error",
                "Articles", "Lines", "Pick pcs", "PICKMRP need", "Bins", "Picklists", "F pcs (full bin)", "P pcs",
                "Not found in MSA", "Open ZST_PICK today", "ROL", "Days cover", "Sales period", "Excel file"]

        def base(x, d, t, w):
            s = x.get("summary") or {}
            return [x.get("id", ""), x.get("store", ""), d, t, x.get("started", ""), x.get("finished", ""), secs(x, w),
                    x.get("user", ""), status(x), x.get("error", ""), s.get("articles"), s.get("lines"), s.get("pcs"),
                    s.get("pick_need"), s.get("bins"), s.get("picklists"), s.get("f_pcs"), s.get("p_pcs"),
                    s.get("not_in_msa"), s.get("open_today"), s.get("rol"), s.get("days"), s.get("sale"),
                    os.path.basename(x.get("file") or "")]
    for e in envs:
        E = e.upper()
        cols += [f"SAP {E} status", f"SAP {E} result"] + ([f"SAP {E} picklist no(s)"] if kind == "MSA" else []) + \
                [f"SAP {E} by", f"SAP {E} at", f"SAP {E} message"]
    ws = wb.add_worksheet("RUN LOG")
    ws.write_row(0, 0, cols, h)
    summ = {}
    for i, x in enumerate(items, 1):
        d, t, w = when(x)
        row = base(x, d, t, w)
        for e in envs:
            s = (x.get("sap") or {}).get(e) or {}
            row += [s.get("status", ""), s.get("text", "")] + ([s.get("picnrs", "")] if kind == "MSA" else []) + \
                   [s.get("by", ""), s.get("at", ""), s.get("msg", "")]
        for k, v in enumerate(row):
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                ws.write_number(i, k, v, num)
            else:
                ws.write_string(i, k, "" if v is None else str(v), txt)
        sm = x.get("summary") or {}
        a = summ.setdefault((w.strftime("%Y-%m-%d") if w else "", x.get("store", "")), [0, 0, 0, 0, 0, set()])
        a[0] += 1
        a[1] += 1 if x.get("error") else 0
        a[2] += float(sm.get("pcs") or 0)
        a[3] += 1 if ((x.get("sap") or {}).get("prod") or {}).get("status") in ("S", "D") else 0
        a[4] += float(sm.get("to_0001") or 0) if kind == "V01" else float(sm.get("picklists") or 0)
        a[5].add(x.get("user", ""))
    ws.set_column(0, len(cols) - 1, 12)
    ws.set_column(0, 0, 14 if kind == "V01" else 24)
    ws.freeze_panes(1, 2)
    ws.autofilter(0, 0, max(len(items), 1), len(cols) - 1)
    s2 = wb.add_worksheet("SUMMARY DAY x STORE")
    s2.write_row(0, 0, ["Date", "Store", "Runs", "Runs with error", "Pcs", "Saved in SAP PROD",
                        "To 0001 pcs" if kind == "V01" else "Picklists", "Users"], h)
    for i, ((dd, st), a) in enumerate(sorted(summ.items(), reverse=True), 1):
        s2.write_string(i, 0, dd[8:10] + "-" + dd[5:7] + "-" + dd[:4] if dd else "")
        s2.write_string(i, 1, st)
        for k, v in enumerate(a[:5], 2):
            s2.write_number(i, k, v, num)
        s2.write_string(i, 7, ", ".join(sorted(u for u in a[5] if u)))
    s2.set_column(0, 6, 13)
    s2.set_column(7, 7, 40)
    s2.freeze_panes(1, 0)
    s3 = wb.add_worksheet("NOTES")
    s3.set_column(0, 0, 120)
    notes = [f"{'Store V01' if kind == 'V01' else 'Store MSA (V02)'} picklist run log - downloaded "
             f"{dt.datetime.now():%d-%m-%Y %H:%M} by {(current_user() or {}).get('username', '')}",
             "Filter: " + (", ".join(f"{k} {v}" for k, v in filt.items() if v) or "none (all runs)"),
             f"{len(items)} run(s), newest first. SAP columns = last Send to SAP result per system "
             "(S saved, D already in SAP, T test check, E error)."]
    for i, n in enumerate(notes):
        s3.write(i, 0, n)
    wb.close()
    bio.seek(0)
    return send_file(bio, as_attachment=True, download_name=f"{kind}_PICKLIST_RUN_LOG_{dt.datetime.now():%Y%m%d_%H%M}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def _in_dates(x, dfrom, dto):
    try:
        d = dt.datetime.strptime(x.get("started") or "", "%d-%m-%Y %H:%M:%S").strftime("%Y-%m-%d")
    except ValueError:
        return True
    return (not dfrom or d >= dfrom) and (not dto or d <= dto)


@app.get("/api/v01pick/runlog")
def v01pick_runlog():
    a = request.args
    f = dict(store=a.get("store", ""), dfrom=a.get("dfrom", ""), dto=a.get("dto", ""), tfrom=a.get("tfrom", ""),
             tto=a.get("tto", ""), q=a.get("q", ""))
    return _runlog_xlsx("V01", v01pick.recent(*f.values(), limit=100000), f)


@app.get("/api/msapick/runlog")
def msapick_runlog():
    a = request.args
    f = dict(store=a.get("store", ""), dfrom=a.get("dfrom", ""), dto=a.get("dto", ""))
    items = [x for x in msapick.recent(f["store"], limit=100000) if _in_dates(x, f["dfrom"], f["dto"])]
    return _runlog_xlsx("MSA", items, f)


@app.get("/api/v01pick/<jid>/pmreport")
def v01pick_pmreport(jid):
    return _pmn_report(v01pick, jid, "V01")


@app.get("/api/msapick/<jid>/pmreport")
def msapick_pmreport(jid):
    return _pmn_report(msapick, jid, "MSA")


@app.post("/api/v01pick/<jid>/sap")
def v01pick_sap(jid):
    """Send the picklist number + lines to SAP custom table (16-11-2026). Any portal ID except viewer."""
    b = request.get_json(silent=True) or {}
    return jsonify(v01pick.send_sap(jid, current_user()["username"], bool(b.get("test"))))


@app.get("/api/v01pick/sapcfg")
def v01pick_sapcfg():
    return jsonify(ok=True, **v01pick.sap_cfg())


@app.get("/api/v01pick/<jid>/file")
def v01pick_file(jid):
    j = v01pick.get(jid)
    if not j or not j.get("file"):
        return "No file for this picklist", 404
    return send_file(os.path.join(v01pick.OUT, j["file"]), as_attachment=True, download_name=os.path.basename(j["file"]))


# ---------------------------------------------------------------- Store MSA (V02) picklist, ZWM_PICKMRP logic (20-11-2026)
@app.get("/msapick")
def msapick_page():
    return send_from_directory(app.static_folder, "msapick.html")


@app.post("/api/msapick")
def msapick_start():
    b = request.get_json(silent=True) or {}
    res = msapick.start(b.get("store"), current_user()["username"])
    return jsonify(res), (200 if res.get("ok") else 409)


@app.get("/api/msapick/recent")
def msapick_recent():
    return jsonify(ok=True, items=msapick.recent(request.args.get("store", "")))


@app.get("/api/msapick/sapcfg")
def msapick_sapcfg():
    return jsonify(ok=True, **msapick.sap_cfg())


@app.get("/api/msapick/<jid>")
def msapick_status(jid):
    return jsonify(ok=True, job=_no_pmn(msapick.get(jid)))


@app.post("/api/msapick/<jid>/sap")
def msapick_sap(jid):
    """Push the MSA picklist to SAP ZST_PICK (RFC Z_MSA_PICKLIST_SAVE)."""
    b = request.get_json(silent=True) or {}
    return jsonify(msapick.send_sap(jid, current_user()["username"], bool(b.get("test"))))


@app.get("/api/msapick/<jid>/file")
def msapick_file(jid):
    j = msapick.get(jid)
    if not j or not j.get("file"):
        return "No file for this picklist", 404
    return send_file(os.path.join(msapick.OUT, j["file"]), as_attachment=True, download_name=os.path.basename(j["file"]))


# ---------------------------------------------------------------- Inter Store Transfer (excess -> nearest short store)
@app.get("/ist")
def ist_page():
    return send_from_directory(app.static_folder, "ist.html")


@app.get("/api/ist/data")
def ist_data():
    try:
        return jsonify(ok=True, **ist.load(force=request.args.get("refresh") == "1", plan=request.args.get("plan")))
    except KeyError as e:
        return jsonify(ok=False, error=str(e)), 404
    except Exception as e:
        traceback.print_exc()
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"), 500


@app.get("/api/ist/articles")
def ist_articles():
    try:
        return jsonify(ok=True, **ist.articles(request.args))
    except Exception as e:
        traceback.print_exc()
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"), 500


@app.get("/api/ist/rdc")
def api_ist_rdc():
    try:
        return jsonify(ok=True, **ist.rdc(request.args))
    except Exception as e:  # shown on the page
        traceback.print_exc()
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"), 500


@app.get("/api/ist/upc")
def api_ist_upc():
    try:
        return jsonify(ok=True, **ist.upc(request.args))
    except Exception as e:  # shown on the page
        traceback.print_exc()
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"), 500


@app.get("/api/ist/upc/export")
def api_ist_upc_export():
    try:
        body, name = ist.export_upc_xlsx(request.args)
    except Exception as e:
        traceback.print_exc()
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"), 500
    return send_file(io.BytesIO(body), as_attachment=True, download_name=name,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.get("/api/ist/sizes")
def api_ist_sizes():
    try:
        return jsonify(ok=True, **ist.sizes(request.args))
    except Exception as e:  # shown on the page
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"), 500


@app.get("/api/ist/export_sizes")
def api_ist_export_sizes():
    try:
        body, name = ist.export_sizes_xlsx(request.args)
    except Exception as e:
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"), 500
    return send_file(io.BytesIO(body), as_attachment=True, download_name=name,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.get("/api/ist/export")
def ist_export():
    body, name = ist.export_xlsx(request.args)
    return send_file(io.BytesIO(body), as_attachment=True, download_name=name)


# "Excess (all stores)" tab on /ist: store-wise excess of every store, information only (ist_excess.py, 24-10-2026)
@app.get("/api/ist/excess")
def api_ist_excess():
    try:
        return jsonify(ok=True, **ist_excess.excess(request.args))
    except Exception as e:  # shown on the page
        traceback.print_exc()
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"), 500


# variant articles carrying a store's excess (user 05-11-2026)
@app.get("/api/ist/excess/articles")
def api_ist_excess_articles():
    try:
        return jsonify(ok=True, **ist_excess.articles(request.args))
    except Exception as e:
        traceback.print_exc()
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"), 500


@app.get("/api/ist/excess/articles.csv")
def api_ist_excess_articles_csv():
    gen, name = ist_excess.art_csv(request.args)
    return Response(gen, mimetype="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/api/ist/excess/export")
def api_ist_excess_export():
    try:
        body, name = ist_excess.export_xlsx(request.args, ist._sheet)
    except Exception as e:
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"), 500
    return send_file(io.BytesIO(body), as_attachment=True, download_name=name,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# grid plan: the user ticks grids on /ist and the plan is built here (ist_grid.py)
@app.get("/api/ist/grid/options")
def ist_grid_options():
    return jsonify(ok=True, grids=[{"code": g, "label": l} for g, l in ist_grid.GRIDS], plans=ist_grid.plans())


@app.post("/api/ist/grid/build")
def ist_grid_build():
    grids = (request.get_json(silent=True) or {}).get("grids") or []
    bad = [g for g in grids if g not in ist_grid.GRID_KEYS]
    if bad:
        return jsonify(ok=False, error=f"Unknown grid {', '.join(bad)}"), 400
    return jsonify(ok=True, plan=ist_grid.start(grids, current_user()["username"]))


@app.get("/api/ist/grid/status/<pid>")
def ist_grid_status(pid):
    p = ist_grid.status(pid)
    return (jsonify(ok=True, plan=p), 200) if p else (jsonify(ok=False, error="Plan not found"), 404)


# Masters tab (view only) of /ist and /ist0005 (ist_masters.py)
@app.get("/api/istmasters/<page>")
def ist_masters_list(page):
    if page not in ("ist", "ist0005"):
        return jsonify(ok=False, error="Unknown page"), 404
    try:
        return jsonify(ok=True, masters=ist_masters.catalogue(page, force=request.args.get("refresh") == "1"),
                       month=ist_masters.MONTH[:7])
    except Exception as e:
        traceback.print_exc()
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"), 500


@app.get("/api/istmasters/<page>/<key>")
def ist_masters_view(page, key):
    try:
        return jsonify(ok=True, **ist_masters.view(page, key, request.args))
    except KeyError as e:
        return jsonify(ok=False, error=str(e)), 404
    except Exception as e:
        traceback.print_exc()
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"), 500


@app.get("/api/istmasters/<page>/<key>/export")
def ist_masters_export(page, key):
    body, name = ist_masters.export_xlsx(page, key, request.args)
    return send_file(io.BytesIO(body), as_attachment=True, download_name=name)


# ---------------------------------------------------------------- 0005 PRD HU Inter Store Transfer (whole HU to short store)
@app.get("/ist0005")
def ist0005_page():
    return send_from_directory(app.static_folder, "ist0005.html")


@app.get("/api/ist0005/data")
def ist0005_data():
    try:
        return jsonify(ok=True, **ist0005.load(force=request.args.get("refresh") == "1", run=request.args.get("run")))
    except KeyError as e:
        return jsonify(ok=False, error=str(e)), 404
    except Exception as e:
        traceback.print_exc()
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}"), 500


@app.get("/api/ist0005/hu/<hu>")
def ist0005_hu(hu):
    return jsonify(ok=True, items=ist0005.hu_articles(hu, run=request.args.get("run")))


@app.get("/api/ist0005/options")
def ist0005_options():
    return jsonify(ok=True, **ist0005.options(), runs=ist0005.runs())


@app.post("/api/ist0005/plan")
def ist0005_plan_start():
    try:
        res = ist0005.start_build(request.get_json(silent=True) or {}, current_user()["username"])
    except ValueError as e:
        return jsonify(ok=False, error=str(e)), 400
    return jsonify(res), (200 if res.get("ok") else 409)


@app.get("/api/ist0005/plan/<jid>")
def ist0005_plan_status(jid):
    j = ist0005.job(jid)
    return (jsonify(ok=True, job=j), 200) if j else (jsonify(ok=False, error="Job not found"), 404)


@app.get("/api/ist0005/export")
def ist0005_export():
    body, name = ist0005.export_xlsx(request.args)
    return send_file(io.BytesIO(body), as_attachment=True, download_name=name)


@app.get("/api/export/<run_id>")
def export(run_id):
    r = get_run(run_id)
    if not r:
        return "Run not found - please run the plan again", 404
    stem = os.path.splitext(r["file"])[0]
    return send_file(io.BytesIO(detail_xlsx(r)), as_attachment=True,
                     download_name=f"ZSTODO5_DETAIL_{stem}_{dt.datetime.now():%Y%m%d_%H%M}.xlsx")


@app.get("/api/picklist/<run_id>")
def picklist(run_id):
    r = get_run(run_id)
    if not r:
        return "Run not found - please run the plan again", 404
    stem = f"BIN_WISE_PICKLIST_{os.path.splitext(r['file'])[0]}_{dt.datetime.now():%Y%m%d_%H%M}"
    if request.args.get("fmt") == "txt":
        return send_file(io.BytesIO(picklist_txt(r)), as_attachment=True, download_name=stem + ".txt",
                         mimetype="text/plain")
    return send_file(io.BytesIO(picklist_xlsx(r)), as_attachment=True, download_name=stem + ".xlsx")


if __name__ == "__main__":
    import sys
    if sys.stdout is None or sys.stderr is None:          # pythonw: no console
        log = open(os.path.join(HERE, "portal.log"), "a", buffering=1, encoding="utf-8")
        sys.stdout = sys.stderr = log
    if os.environ.get("NO_BROWSER") != "1" and "--no-browser" not in sys.argv:
        threading.Timer(1.2, lambda: webbrowser.open(f"http://127.0.0.1:{PORT}")).start()
    # network mode by default (colleagues use http://<this PC>:8505); --local = this PC only
    host = "127.0.0.1" if "--local" in sys.argv else "0.0.0.0"
    from waitress import serve
    ist.start_warm()   # fill the Inter Store Transfer caches in the background before anyone opens /ist
    print(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} ZSTODO5 portal listening on {host}:{PORT}", flush=True)
    # also IPv6: HOPC494.v2rd.com resolves to an IPv6 address first, and an IPv4-only server made every request wait for
    # the IPv6 attempt to fail (0.2-2.3 s each, 23-10-2026)
    listen = f"127.0.0.1:{PORT} [::1]:{PORT}" if host == "127.0.0.1" else f"0.0.0.0:{PORT} [::]:{PORT}"
    serve(app, listen=listen, threads=8, channel_timeout=300, ident="ZSTODO5-portal")
