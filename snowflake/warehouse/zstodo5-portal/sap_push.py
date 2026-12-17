"""Send a portal picklist run to SAP (STO / DO / TO) through the V2 RFC proxy or an SAP SICF service.

SAP side: function module Z_PORTAL_PICKLIST_POST_V4 (IM_JSON, IM_TEST -> EX_JSON), one call per portal DO
number (PDO) = one STO + one DO + one TO in SAP. Results per portal DO number are kept in the run folder and push_log.csv.
"""
from __future__ import annotations

import base64
import csv
import datetime as dt
import json
import os
import re
import threading
import time
import traceback

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
CFG_FILE = os.path.join(HERE, "config", "sap_push.json")
DEFAULTS = dict(mode="rfc_proxy", url="https://sap-api.v2retail.net/api/rfc/proxy", env="dev",
                fm="Z_PORTAL_PICKLIST_POST_V4", client="210", user="", timeout=300, hub="X", live_env="prod",
                enabled=False)
SECRET_FIELDS = ("api_key", "password")
JOBS: dict[str, dict] = {}
_LOCK = threading.Lock()
STATUS_TEXT = {"S": "Posted (STO, DO, TO)", "W": "DO created - TO failed", "E": "Error - not posted",
               "T": "Simulation OK", "D": "Already posted earlier"}


# ---------------------------------------------------------------- config (secrets encrypted with Windows DPAPI)
def _protect(s: str) -> str:
    import win32crypt
    return base64.b64encode(win32crypt.CryptProtectData(s.encode("utf-8"), "zstodo5", None, None, None, 0)).decode()


def _unprotect(s: str) -> str:
    import win32crypt
    return win32crypt.CryptUnprotectData(base64.b64decode(s), None, None, None, 0)[1].decode("utf-8")


def load_config(with_secrets=False) -> dict:
    cfg = dict(DEFAULTS)
    if os.path.exists(CFG_FILE):
        cfg.update(json.load(open(CFG_FILE, encoding="utf-8")))
    for f in SECRET_FIELDS:
        enc = cfg.pop(f + "_enc", "")
        cfg["has_" + f] = bool(enc)
        if with_secrets and enc:
            cfg[f] = _unprotect(enc)
    return cfg


def save_config(new: dict, by: str):
    cur = {}
    if os.path.exists(CFG_FILE):
        cur = json.load(open(CFG_FILE, encoding="utf-8"))
    for k in ("mode", "url", "env", "fm", "client", "user", "hub", "live_env"):
        if k in new:
            cur[k] = str(new[k]).strip()
    cur["timeout"] = int(new.get("timeout") or cur.get("timeout") or 300)
    cur["enabled"] = bool(new.get("enabled", cur.get("enabled", False)))
    if "parallel" in new:
        cur["parallel"] = max(1, min(int(new["parallel"] or 5), 10))
    if "parallel_post" in new:
        cur["parallel_post"] = bool(new["parallel_post"])
    for f in SECRET_FIELDS:
        if new.get(f):                                   # blank = keep the stored secret
            cur[f + "_enc"] = _protect(new[f])
    cur["updated"] = f"{dt.datetime.now():%Y-%m-%d %H:%M} by {by}"
    os.makedirs(os.path.dirname(CFG_FILE), exist_ok=True)
    with open(CFG_FILE, "w", encoding="utf-8") as fh:
        json.dump(cur, fh, indent=1)


# ---------------------------------------------------------------- transport
def _call(cfg, payload: dict, test: bool) -> dict:
    body = json.dumps(payload, separators=(",", ":"))
    t = int(cfg.get("timeout") or 300)
    if cfg["mode"] == "rfc_proxy":
        r = requests.post(cfg["url"], params={"env": cfg["env"]}, timeout=t,
                          headers={"X-RFC-Key": cfg.get("api_key", ""), "Content-Type": "application/json"},
                          json={"bapiname": cfg["fm"], "IM_JSON": body, "IM_TEST": "X" if test else ""})
        r.raise_for_status()
        j = r.json()
        ex = j.get("EX_JSON") if isinstance(j, dict) else None
        if not ex:
            ret = (j or {}).get("EX_RETURN") or {}
            raise RuntimeError(ret.get("MESSAGE") or f"No EX_JSON in SAP response: {str(j)[:300]}")
        return json.loads(ex)
    # SICF REST service (POST JSON, basic auth)
    r = requests.post(cfg["url"], params={"sap-client": cfg.get("client", ""), "test": "X" if test else ""},
                      data=body.encode("utf-8"), timeout=t, auth=(cfg.get("user", ""), cfg.get("password", "")),
                      headers={"Content-Type": "application/json"})
    r.raise_for_status()
    return r.json()


def test_connection() -> dict:
    cfg = load_config(with_secrets=True)
    t0 = time.time()
    try:
        if cfg["mode"] == "rfc_proxy":
            r = requests.post(cfg["url"], params={"env": cfg["env"]}, timeout=30,
                              headers={"X-RFC-Key": cfg.get("api_key", ""), "Content-Type": "application/json"},
                              json={"bapiname": "STFC_CONNECTION", "REQUTEXT": "ZSTODO5 PORTAL"})
            r.raise_for_status()
            j = r.json()
            msg = j.get("RESPTEXT") or j.get("EX_RETURN", {}).get("MESSAGE") or str(j)[:200]
            ok = bool(j.get("RESPTEXT"))
        else:
            r = requests.get(cfg["url"], params={"sap-client": cfg.get("client", "")}, timeout=30,
                             auth=(cfg.get("user", ""), cfg.get("password", "")))
            ok = r.status_code == 200
            msg = r.text[:200]
        return dict(ok=ok, message=msg, ms=int((time.time() - t0) * 1000), mode=cfg["mode"], env=cfg.get("env"))
    except Exception as e:
        return dict(ok=False, message=f"{type(e).__name__}: {e}", ms=int((time.time() - t0) * 1000))


# ---------------------------------------------------------------- payloads (one per portal DO = one STO)
def payloads(r, picklist_rows, user: str, hub: str):
    groups = {}
    for p in picklist_rows(r):
        d = p["alloc_d"]
        alloc = f"{d[6:10]}{d[3:5]}{d[0:2]}" if len(d) == 10 and d[2] == "." else d
        key = (p["lifnr"], p["store"], alloc, p["alloc_n"], p["sale_d"], p["abatch"], p["do_ref"])
        groups.setdefault(key, []).append(dict(
            dc=p["lifnr"], store=p["store"], alloc_d=alloc, alloc_n=p["alloc_n"], sale_d=p["sale_d"],
            abatch=p["abatch"], pdo=p["do_ref"], grp=p["section"], sec=p["raw_section"], matnr=p["matnr"],
            qty=p["qty"], lgtyp=p["lgtyp"], lgpla=p["lgpla"]))
    return [(k, dict(run_id=r["run_id"], user=user, hub=hub, items=items)) for k, items in groups.items()]


# ---------------------------------------------------------------- background job
def _folder(run_id, folder_of):
    f = folder_of(run_id)
    return f if f and os.path.isdir(f) else None


def start(r, picklist_rows, folder_of, log_dir, user: str, test: bool) -> dict:
    run_id = r["run_id"]
    with _LOCK:
        j = JOBS.get(run_id)
        if j and j["state"] == "running":
            return dict(ok=False, message="Already running for this run - wait for it to finish", job=public(j))
        cfg = load_config(with_secrets=True)
        if not cfg.get("enabled"):
            return dict(ok=False, message="SAP connection is not set up / enabled (admin: SAP connection page)")
        work = payloads(r, picklist_rows, user, "X" if r.get("options", {}).get("hub_routing", True) else "")
        now = dt.datetime.now()
        j = dict(run_id=run_id, state="running", test=test, mode=cfg["mode"], env=cfg.get("env", ""),
                 user=user, started=now.strftime("%d-%m-%Y %H:%M:%S"), finished="",
                 total=len(work), done=0, results=[], errors=[], file=r.get("file", ""),
                 out_file=f"SAP_{'SIMULATE' if test else 'POST'}_{now:%Y%m%d_%H%M%S}.json", t0=time.time())
        JOBS[run_id] = j
        _progress(j, folder_of, force=True)
    threading.Thread(target=_run, args=(j, cfg, work, folder_of, log_dir), daemon=True).start()
    j["_folder_of"] = folder_of
    return dict(ok=True, job=public(j))


_PLOCK = threading.Lock()


def _progress(j, folder_of, force=False):
    """Writes the job as it is now to its SAP_*.json (every ~3 s while running), so the DO log shows DOs as they are
    created and nothing is lost if the portal stops in the middle."""
    if not force and time.time() - j.get("_pt", 0) < 3:
        return
    folder = _folder(j["run_id"], folder_of)
    if not folder:
        return
    with _PLOCK:
        j["_pt"] = time.time()
        path = os.path.join(folder, j["out_file"])
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(public(j), fh, indent=1)
        os.replace(tmp, path)


def active():
    """Running (and just finished, < 10 min) SAP jobs for the portal-wide status pill."""
    out = []
    for j in list(JOBS.values()):
        fin = j.get("_fin_t")
        if j["state"] != "running" and (not fin or time.time() - fin > 600):
            continue
        el = time.time() - j.get("t0", time.time())
        eta = round(el / j["done"] * (j["total"] - j["done"])) if j["done"] and j["state"] == "running" else None
        out.append(dict(run_id=j["run_id"], state=j["state"], test=j["test"], env=j.get("env", ""), user=j["user"],
                        file=j.get("file", ""), started=j["started"], finished=j["finished"], done=j["done"],
                        total=j["total"], lanes=j.get("lanes", 1), counts=summary(j["results"]),
                        elapsed=round(el), eta=eta))
    return out


LOCK_WORDS = ("lock", "gesperrt", "blocked by", "being processed", "enqueue", "currently processing")


SKIP_ROUNDS = 15
NET_WAITS = (20, 60, 120)   # user 17-11-2026: connection drops to the SAP API are retried automatically


def _net_fail(e):
    """Connection / SSL drop, timeout or proxy 5xx - the call may not have reached SAP."""
    if isinstance(e, (requests.ConnectionError, requests.Timeout)):
        return True
    return isinstance(e, requests.HTTPError) and e.response is not None and e.response.status_code >= 500


def _call_retry(j, cfg, key, payload):
    """_call with up to 3 retries on network failures (20 s / 60 s / 120 s apart). Safe for a real post: if the
    dropped call did reach SAP, V4 finds the portal DO in ZPORTAL_DO_LOG and answers D (already posted) with the
    STO / DO / TO numbers instead of posting again; the wait lets a call still running in SAP finish first."""
    for n, wait in enumerate((0,) + NET_WAITS):
        if wait:
            time.sleep(wait)
        try:
            out = _call(cfg, payload, j["test"])
            if n:
                j["net_retries"] = j.get("net_retries", 0) + n
            return out
        except Exception as e:
            if not _net_fail(e) or n == len(NET_WAITS):
                raise
            print(f"SAP call {key[1]} {key[6]} network failure ({type(e).__name__}) - retry {n + 1} in {NET_WAITS[n]} s",
                  flush=True)


def _bad_lines(payload, res):
    """Items of the payload that SAP refused by article: bin short (no stock / qty less than the picklist) or
    article not in the receiving plant. Returns (items to drop, reason per item)."""
    drop = []
    for x in res:
        if x.get("status") != "E":
            continue
        for iss in parse_msg(x.get("msg") or ""):
            art = str(iss["article"]).lstrip("0")
            for it in payload["items"]:
                if str(it["matnr"]).lstrip("0") != art or it in [d[0] for d in drop]:
                    continue
                if iss["err_type"] == "Bin short" and str(it["lgpla"]).strip() != str(iss["bin"]).strip():
                    continue
                why = (f"no stock in bin {iss['bin']}" if iss["err_type"] == "Bin short" and not iss["avail"] else
                       f"qty mismatch in bin {iss['bin']}: need {iss['need']}, available {iss['avail']}"
                       if iss["err_type"] == "Bin short" else
                       f"article blocked ({iss['plant']})" if iss["err_type"] == "Blocked"
                       else f"article not in plant {iss['plant']}")
                drop.append((it, why, iss["avail"] if iss["err_type"] == "Bin short" else 0))
    return drop


def _one(j, cfg, key, payload):
    """One portal DO -> SAP. Returns the result rows (never raises).
    User 17-11-2026: an article with no stock in its bin (or not in the plant) is SKIPPED, a qty mismatch (bin has
    less) is sent with the bin qty, and the
    DO is sent again with the remaining articles (SAP stops at the first bad article, so up to SKIP_ROUNDS rounds;
    nothing is created in SAP by a refused call). Skipped lines are kept on the result (skipped / msg)."""
    skipped = []
    try:
        for _ in range(SKIP_ROUNDS):
            out = _call_retry(j, cfg, key, payload)
            res = out.get("results") or []
            if not res and out.get("msg"):
                j["errors"].append(f"{key[1]}: {out['msg']}")
            drop = _bad_lines(payload, res) if res and all(x.get("status") == "E" for x in res) else []
            if not drop:
                break
            for it, why, avail in drop:
                part = isinstance(avail, (int, float)) and avail > 0
                if part:   # user 17-11-2026: qty mismatch -> post the qty that is in the bin
                    avail = int(avail) if float(it["qty"]).is_integer() else avail
                    part = avail > 0
                rec = dict(article=str(it["matnr"]).lstrip("0"), bin=it["lgpla"], lgtyp=it["lgtyp"], qty=it["qty"],
                           posted_qty=avail if part else 0, reason=why, action="reduced" if part else "skipped")
                if part:
                    it["qty"] = avail
                else:
                    payload["items"].remove(it)
                skipped.append(rec)
            if not payload["items"]:
                res = [dict(x, msg="All articles skipped - " + x.get("msg", "")) for x in res]
                break
        if skipped:
            sk = [s for s in skipped if s["action"] == "skipped"]
            rd = [s for s in skipped if s["action"] == "reduced"]
            note = " ; ".join(t for t in (
                (f"Skipped {len(sk)} article(s): " + "; ".join(f"{s['article']} ({s['reason']})" for s in sk)) if sk else "",
                (f"Qty reduced for {len(rd)} article(s): " + "; ".join(
                    f"{s['article']} bin {s['bin']} {s['qty']} -> {s['posted_qty']}" for s in rd)) if rd else "") if t)
            for x in res:
                x["skipped"] = skipped
                x["n_skipped"] = len(sk)
                x["n_reduced"] = len(rd)
                x["msg"] = (note + " | " + x.get("msg", "")) if x.get("status") == "E" else (x.get("msg", "") + " | " + note)
        return res
    except Exception as e:
        traceback.print_exc()
        msg = f"{type(e).__name__}: {e}"[:300]
        j["errors"].append(f"{key[1]}: {msg}")
        return [dict(pdo=pdo, store=key[1], grp="", ebeln="", vbeln="", tanum="", status="E",
                     msg="Call to SAP failed: " + msg) for pdo in sorted({i["pdo"] for i in payload["items"]})]


def _lock_fail(res):
    """Nothing was created and SAP said something was locked -> safe to send again."""
    return bool(res) and all(x.get("status") == "E" and any(w in (x.get("msg") or "").lower() for w in LOCK_WORDS)
                             for x in res)


def _run(j, cfg, work, folder_of, log_dir):
    """Sends the portal DOs to SAP in parallel lanes (SAP connection setting "parallel", default 5).
    For now only SIMULATE (test) runs use lanes; a real POST uses lanes only when "parallel_post" is true.
    Two calls that share an article never run at the same time (no stock / bin / quant lock clash in SAP);
    a call that failed only because of a lock (nothing created) is sent once more at the end, one by one."""
    lanes = max(1, min(int(cfg.get("parallel") or 5), 10))
    if not j["test"] and not cfg.get("parallel_post"):
        lanes = 1                                    # real post stays one by one until "parallel_post" is switched on
    j["lanes"] = lanes
    pending = list(work)
    busy_arts, retry = set(), []
    cv = threading.Condition()

    def arts(payload):
        return {i["matnr"] for i in payload["items"]}

    def take():
        with cv:
            while True:
                if not pending:
                    return None
                for k, (key, payload) in enumerate(pending):
                    a = arts(payload)
                    if not (a & busy_arts):
                        busy_arts.update(a)
                        return pending.pop(k)
                cv.wait(1)

    def worker():
        while True:
            item = take()
            if item is None:
                return
            key, payload = item
            held = arts(payload)    # 20-11-2026: release what was taken - _one() may drop skipped articles from
            res = _one(j, cfg, key, payload)   # the payload, and those stayed "busy" forever (post hung at 538/550)
            with cv:
                busy_arts.difference_update(held)
                if not j["test"] and _lock_fail(res):
                    retry.append(item)
                else:
                    j["results"].extend(res)
                    j["done"] += 1
                cv.notify_all()
            try:
                _progress(j, folder_of)
            except Exception:
                traceback.print_exc()

    ts = [threading.Thread(target=worker, daemon=True) for _ in range(lanes)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    j["retried"] = len(retry)
    for key, payload in retry:                       # lock failures: once more, one by one
        j["results"].extend(_one(j, cfg, key, payload))
        j["done"] += 1
        _progress(j, folder_of)
    j["state"] = "done"
    j["_fin_t"] = time.time()
    j["finished"] = dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S")
    _save(j, folder_of, log_dir)
    if not j["test"] and (j.get("env") or "").lower() == "prod":
        _refresh_pulse()


def _refresh_pulse():
    """After a PRD post: reload the business-review tables (GOLD.ZSTODO5_*) so V2Pulse shows it within ~5 min.
    Runs detached; a failure never affects the post (log: reporting/load_stodo_report.log)."""
    try:
        import subprocess
        import sys
        here = os.path.dirname(os.path.abspath(__file__))
        script = os.path.join(here, "reporting", "load_stodo_report.py")
        py = sys.executable.replace("pythonw.exe", "python.exe")
        log = open(os.path.join(here, "reporting", "load_stodo_report.log"), "a", encoding="utf-8")
        log.write(f"--- {dt.datetime.now():%d-%m-%Y %H:%M:%S} after PRD post" + chr(10))
        log.flush()
        subprocess.Popen([py, script], cwd=here, stdout=log, stderr=subprocess.STDOUT,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        traceback.print_exc()


def summary(results):
    c = {}
    for x in results:
        c[x.get("status", "E")] = c.get(x.get("status", "E"), 0) + 1
    return c


def public(j):
    return {k: v for k, v in j.items() if not k.startswith("_")} | dict(counts=summary(j["results"]))


def _save(j, folder_of, log_dir):
    folder = _folder(j["run_id"], folder_of)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    if folder:
        name = j.get("out_file") or f"SAP_{'SIMULATE' if j['test'] else 'POST'}_{stamp}.json"
        with _PLOCK:
            with open(os.path.join(folder, name), "w", encoding="utf-8") as fh:
                json.dump(public(j), fh, indent=1)
    path = os.path.join(log_dir, "sap_push_log.csv")
    new = not os.path.exists(path)
    c = summary(j["results"])
    with open(path, "a", newline="", encoding="utf-8-sig" if new else "utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["started", "finished", "run_id", "user", "type", "mode", "env", "sto_calls",
                        "do_posted", "do_to_failed", "do_error", "do_simulated_ok", "do_already_posted", "errors"])
        w.writerow([j["started"], j["finished"], j["run_id"], j["user"], "SIMULATE" if j["test"] else "POST",
                    j["mode"], j["env"], j["total"], c.get("S", 0), c.get("W", 0), c.get("E", 0), c.get("T", 0),
                    c.get("D", 0), " | ".join(j["errors"])[:500]])


def last_status(run_id, folder_of):
    """Latest job for a run: running job in memory, else the newest saved SAP_*.json in the run folder."""
    j = JOBS.get(run_id)
    if j:
        return public(j)
    folder = _folder(run_id, folder_of)
    if not folder:
        return None
    files = sorted(f for f in os.listdir(folder) if f.startswith("SAP_") and f.endswith(".json"))
    if not files:
        return None
    # prefer the newest POST; fall back to newest SIMULATE
    posts = [f for f in files if f.startswith("SAP_POST_")]
    with open(os.path.join(folder, (posts or files)[-1]), encoding="utf-8") as fh:
        st = json.load(fh)
    if st.get("state") == "running":                  # portal stopped while the job ran
        st["state"] = "interrupted"
    return st


# ---------------------------------------------------------------- SAP DO log (portal DO -> live SAP STO / DO / TO)
DOLOG_TEXT = {"S": "DO created (STO + DO + TO)", "W": "DO created - TO failed", "D": "DO created earlier",
              "E": "Failed - not created"}
_RANK = {"S": 4, "W": 3, "D": 2, "E": 1}


_BIN_RE = re.compile(r"Bin short\s+(\S+)\s+0*(\w+)\s+need\s+([\d.,]+)\s+available\s+([\d.,]+)", re.I)
_PLANT_RE = re.compile(r"Material\s+0*(\w+)\s+not maintained in plant\s+(\w+)", re.I)
# user 20-11-2026: blocked article -> skip it, e.g. 'Status "Blocked for procment/whse" of material 1810015925 does not allow'
_BLOCK_RE = re.compile(r"Status\s+\"([^\"]+)\"\s+of material\s+0*(\w+)\s+does not allow", re.I)


def _num(v):
    try:
        f = float(str(v).replace(",", ""))
        return int(f) if f.is_integer() else f
    except ValueError:
        return v


def parse_msg(msg: str) -> list:
    """Split an SAP message into reviewable lines: type, bin, article, plant, need qty, available qty."""
    out = []
    for m in _BIN_RE.finditer(msg or ""):
        out.append(dict(err_type="Bin short", bin=m.group(1), article=m.group(2), plant="",
                        need=_num(m.group(3)), avail=_num(m.group(4))))
    for m in _PLANT_RE.finditer(msg or ""):
        out.append(dict(err_type="Not in plant", bin="", article=m.group(1), plant=m.group(2), need="", avail=""))
    for m in _BLOCK_RE.finditer(msg or ""):
        out.append(dict(err_type="Blocked", bin="", article=m.group(2), plant=m.group(1), need="", avail=""))
    return out


def split_fields(st: str, msg: str) -> dict:
    """Issue columns for one SAP result: first issue + all issues (for the DO log and the simulate / post result)."""
    iss = parse_msg(msg) if st in ("E", "W") else []
    f = iss[0] if iss else {}
    short = ""
    if f.get("err_type") == "Bin short" and isinstance(f.get("need"), (int, float)) and isinstance(f.get("avail"), (int, float)):
        short = f["need"] - f["avail"]
    return dict(err_type=f.get("err_type", "Other" if st in ("E", "W") else ""), bin=f.get("bin", ""),
                article=f.get("article", ""), plant=f.get("plant", ""), need=f.get("need", ""),
                avail=f.get("avail", ""), short=short, issues=iss, n_issues=len(iss))


_ALLOC_CACHE: dict = {}


def _alloc_of(folder):
    """portal DO -> allocation numbers (ALLOC NO of the upload) from the run's result.json.gz, cached by mtime."""
    import gzip
    f = os.path.join(folder, "result.json.gz")
    try:
        mt = os.path.getmtime(f)
    except OSError:
        return {}
    c = _ALLOC_CACHE.get(f)
    if c and c[0] == mt:
        return c[1]
    out = {}
    try:
        r = json.load(gzip.open(f, "rt", encoding="utf-8"))
        for pk in r.get("picks") or []:
            if pk.get("do_ref") and pk["do_ref"] != "-" and pk.get("alloc_n"):
                out.setdefault(pk["do_ref"], set()).add(pk["alloc_n"])
        out = {k: ", ".join(sorted(v)) for k, v in out.items()}
    except Exception:
        out = {}
    _ALLOC_CACHE[f] = (mt, out)
    return out


_PLAN_CACHE: dict = {}


def plan_art(folder):
    """portal DO -> article -> [portal qty, {bins}] from the run's result.json.gz (picks not dropped), cached by mtime."""
    import gzip
    f = os.path.join(folder, "result.json.gz")
    try:
        mt = os.path.getmtime(f)
    except OSError:
        return {}
    c = _PLAN_CACHE.get(f)
    if c and c[0] == mt:
        return c[1]
    out = {}
    try:
        r = json.load(gzip.open(f, "rt", encoding="utf-8"))
        for pk in r.get("picks") or []:
            if pk.get("dropped") or not pk.get("do_ref") or pk["do_ref"] == "-":
                continue
            a = out.setdefault(pk["do_ref"], {}).setdefault(str(pk["matnr"]).lstrip("0"), [0.0, set()])
            a[0] += float(pk.get("qty") or 0)
            if pk.get("lgpla"):
                a[1].add(f"{pk.get('lgtyp', '')}/{pk['lgpla']}")
    except Exception:
        out = {}
    _PLAN_CACHE[f] = (mt, out)
    return out


def do_log(log_rows, folder_of):
    """One row per portal DO that was POSTED (not simulated) to SAP, over all runs.
    Several posts of the same portal DO: the best / latest result wins (S > W > D > E), attempts are counted."""
    out = []
    day_no = {}
    dkey = lambda r: r.get("date", "")[6:10] + r.get("date", "")[3:5] + r.get("date", "")[0:2] + r.get("time", "")
    for run in sorted(log_rows, key=dkey):
        folder = folder_of(run["run_id"])
        if not folder or not os.path.isdir(folder):
            continue
        posts = sorted(f for f in os.listdir(folder) if f.startswith("SAP_POST_") and f.endswith(".json"))
        if not posts:
            continue
        day_no[run.get("date", "")] = n = day_no.get(run.get("date", ""), 0) + 1
        batch = f"Batch {n} · {run.get('date', '')[:5]} {run.get('time', '')[:5]} · {run.get('file', '')}"
        alloc = _alloc_of(folder)
        best, tries = {}, {}
        for fn in posts:
            try:
                j = json.load(open(os.path.join(folder, fn), encoding="utf-8"))
            except Exception:
                continue
            when = j.get("finished") or j.get("started") or ""
            for x in j.get("results") or []:
                pdo = x.get("pdo") or ""
                tries[pdo] = tries.get(pdo, 0) + 1
                cur = best.get(pdo)
                if cur is None or _RANK.get(x.get("status"), 0) >= _RANK.get(cur["status"], 0):
                    keep = dict(x, posted=when, env=j.get("env", ""), user=j.get("user", ""))
                    if cur and x.get("status") == "D" and cur["status"] in ("S", "W"):
                        keep = cur                      # a re-post answer never hides the original result
                    best[pdo] = keep
        for pdo, x in best.items():
            st = x.get("status") or "E"
            out.append(dict(posted=x["posted"], date=(x["posted"] or "")[:10], run_id=run["run_id"],
                            file=run.get("file", ""), dc=run.get("dc", ""), store=x.get("store", ""),
                            pdo=pdo, grp=x.get("grp", ""), status=st, result=DOLOG_TEXT.get(st, st),
                            created="Y" if st in ("S", "W", "D") else "N",
                            sto=x.get("ebeln", ""), do=x.get("vbeln", ""), to=str(x.get("tanum") or "").lstrip("0"),
                            msg=x.get("msg", ""), env=(x.get("env") or "").upper(), user=x.get("user", ""),
                            attempts=tries.get(pdo, 1), batch=batch, alloc=alloc.get(pdo, ""),
                            skipped=x.get("skipped") or []))
            out[-1].update(split_fields(st, out[-1]["msg"]))
    out.sort(key=lambda r: (r["posted"][6:10] + r["posted"][3:5] + r["posted"][0:2] + r["posted"][10:], r["pdo"]),
             reverse=True)
    return out
