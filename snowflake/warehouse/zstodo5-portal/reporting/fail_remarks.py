"""Actual remarks for portal DOs that SAP did not create (user 16-11: "add these actual remarks in gap report").

For every failed portal DO (best result E) of a PRD-posted run, one plain-language remark:
  Bin short   -> live bin stock the portal read + what this batch planned from the bin, then every TO that took
                 stock from that bin x article between the stock read and the end of the post (LTAP + LTAK, live SAP):
                 other portal batches, other DOs, manual TOs (user, movement type, destination bin).
  Not in plant / blocked / proxy timeout -> what SAP said and what to do.
Remarks are cached in fail_remarks_cache.json per (run, portal DO, SAP message), so SAP is read only for new failures.
"""
import datetime as dt
import json
import os
import re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "fail_remarks_cache.json")
VERSION = 3


def _ts(s, fmt="%d-%m-%Y %H:%M:%S"):
    try:
        return dt.datetime.strptime(s, fmt)
    except Exception:
        return None


def _q(x):
    x = float(x or 0)
    return str(int(x)) if x == int(x) else f"{x:g}"


def _bin_short(cfg, rfc, env, r, pdo, f, post, all_dos):
    """Remark for 'Bin short <bin> <article> need X available Y'."""
    binn, art = f["bin"], str(f["article"]).lstrip("0")
    info = r.get("live_info") or {}
    read_at = _ts(info.get("read_at") or "") or _ts((r.get("asof") or "")[-16:], "%d-%m-%Y %H:%M")
    if not read_at:                                       # closing snapshot of a day -> stock as of the next midnight
        mm = re.search(r"(\d{2}-\d{2}-\d{4})", r.get("asof") or "")
        read_at = (_ts(mm.group(1), "%d-%m-%Y") + dt.timedelta(days=1)) if mm else None
    end = _ts(post.get("finished") or "") or dt.datetime.now()
    src = "live SAP" if r.get("stock_source") == "live" else "closing snapshot"
    stock = sum(float(v) for _w, _t, b, m, v in (r.get("build_stock") or []) if b == binn and str(m).lstrip("0") == art)
    plan = defaultdict(float)
    for p in r.get("picks") or []:
        if not p.get("dropped") and p.get("lgpla") == binn and str(p.get("matnr")).lstrip("0") == art:
            plan[p["do_ref"]] += float(p["qty"])
    head = (f"Portal read {src} stock as of {read_at:%d-%m %H:%M} = {_q(stock)} pc of {art} in bin {binn}; "
            f"this batch planned {_q(sum(plan.values()))} pc from it for {len(plan)} portal DO(s).") if read_at else \
           f"This batch planned {_q(sum(plan.values()))} pc of {art} from bin {binn}."
    rows = rfc(cfg, env, "LTAP", ["TANUM", "VBELN", "VSOLM", "NLTYP", "NLPLA"],
               ["LGNUM = 'V2R' AND", f"VLPLA = '{binn}' AND", f"MATNR = '{art.zfill(18)}'"])
    tos = defaultdict(lambda: dict(q=0.0, vbeln="", nl=set()))
    for tanum, vbeln, q, nlt, nlp in rows:
        t = tos[tanum]
        t["q"] += float(q or 0)
        t["vbeln"] = t["vbeln"] or vbeln.strip()
        t["nl"].add(f"{nlt}/{nlp}".strip("/"))
    hdr = {}
    tl = sorted(tos)
    for i in range(0, len(tl), 60):
        part = tl[i:i + 60]
        lines = ["LGNUM = 'V2R' AND TANUM IN ("] + [f"'{t}'" + ("," if k < len(part) - 1 else ")") for k, t in enumerate(part)]
        for tanum, bw, bn, bd, bz in rfc(cfg, env, "LTAK", ["TANUM", "BWLVS", "BNAME", "BDATU", "BZEIT"], lines):
            hdr[tanum] = (bw, bn.strip(), _ts(f"{bd}{bz}", "%Y%m%d%H%M%S"))
    own_vbeln = {v for (rid, _p), v in all_dos.items() if rid == r["run_id"]}
    other_run = {v: rid for (rid, _p), v in all_dos.items() if rid != r["run_id"]}
    own_q, outside, users = 0.0, [], set()
    for tanum, t in sorted(tos.items(), key=lambda x: (hdr.get(x[0], ("", "", dt.datetime.min))[2] or dt.datetime.min)):
        bw, bn, when = hdr.get(tanum, ("", "", None))
        if not when or (read_at and when < read_at) or when > end:
            continue
        if t["vbeln"] and t["vbeln"] in own_vbeln:
            own_q += t["q"]
            continue
        if t["vbeln"] and t["vbeln"] in other_run:
            what = f"portal DO {t['vbeln']} of another batch (run {other_run[t['vbeln']]})"
        elif t["vbeln"]:
            what = f"DO {t['vbeln']} (not from this portal batch)"
        else:
            what = f"manual TO (mvt {bw}) to {', '.join(sorted(t['nl']))}"
        users.add(bn)
        outside.append(f"TO {tanum.lstrip('0')} by {bn} at {when:%d-%m %H:%M} took {_q(t['q'])} pc - {what}")
    taken = f" Own batch DOs created before it took {_q(own_q)} pc." if own_q else ""
    if outside:
        why = (" Between the stock read and this post, other picks emptied the bin: " + "; ".join(outside[:6]) +
               ("; ..." if len(outside) > 6 else "") + ".")
    else:
        why = (" No other TO from this bin after the stock read - stock was reduced by another movement "
               "(posting change / inventory / bin block) - check LQUA / LTAP.")
    res = f" SAP found {_q(f['avail'])} pc vs {_q(f['need'])} needed -> STO/DO/TO not created (whole portal DO rejected)."
    act = " Action: re-run this store's lines in a new batch so the portal picks another bin."
    return dict(category="BIN EMPTIED AFTER STOCK READ" if outside else "BIN STOCK CHANGED",
                remark=(head + taken + why + res + act)[:2000], taken_by=", ".join(sorted(users))[:200])


def _other(msg, logrow):
    m = msg or ""
    if "524" in m or "Call to SAP failed" in m:
        if logrow and logrow[0] in ("S", "W", "D"):
            return dict(category="PROXY TIMEOUT - CREATED IN SAP",
                        remark=(f"SAP proxy timed out (HTTP 524) on the portal side, but SAP log ZPORTAL_DO_LOG shows status "
                                f"{logrow[0]} STO {logrow[1]} DO {logrow[2]} - it WAS created; portal log not updated."), taken_by="",
                        created=list(logrow))
        if "524" in m:
            return dict(category="PROXY TIMEOUT",
                        remark=("SAP proxy (sap-api) timed out (HTTP 524) - no answer from SAP and no entry in ZPORTAL_DO_LOG, "
                                "so nothing was created. Action: re-post this portal DO (duplicate guard prevents double STO)."), taken_by="")
        kind = "SSL error" if "SSLError" in m else "connection aborted / dropped"
        return dict(category="NETWORK DROP",
                    remark=(f"Network {kind} between portal and SAP proxy (sap-api) - the call never got an answer from SAP; "
                            "no entry in ZPORTAL_DO_LOG, so nothing was created (stock/data was NOT the problem). "
                            "Action: re-post this portal DO (duplicate guard prevents double STO)."), taken_by="")
    nip = re.findall(r"Material (\d+) not maintained in plant (\w+)", m)
    if nip:
        plants = sorted({p for _a, p in nip})
        arts = sorted({a for a, _p in nip})
        return dict(category="ARTICLE NOT EXTENDED TO PLANT",
                    remark=(f"STO not created: {len(arts)} article(s) not extended (MARC) to receiving plant {', '.join(plants)}: "
                            f"{', '.join(arts[:8])}{' ...' if len(arts) > 8 else ''}. One unlisted article rejects the whole portal DO. "
                            "Action: extend article to plant (listing) and re-post, or drop the article."), taken_by="")
    if "Blocked for procment" in m or "does not allow external procurement" in m:
        a = re.search(r"of material (\d+)", m)
        return dict(category="ARTICLE BLOCKED FOR PROCUREMENT",
                    remark=(f"STO not created: article {a.group(1) if a else ''} has material status 'Blocked for procurement/"
                            "warehouse' - SAP does not allow an STO. Action: change status (MM42) or drop the article and re-post."),
                    taken_by="")
    return dict(category="OTHER SAP ERROR", remark=("SAP message: " + m)[:2000], taken_by="")


def build(cfg, rfc, env, runs, best_by_run):
    """runs = [(folder, result, posts)], best_by_run = {run_id: {pdo: best result}} -> {(run_id, pdo): remark dict}."""
    import sap_push
    try:
        cache = json.load(open(CACHE, encoding="utf-8"))
    except Exception:
        cache = {}
    all_dos = {(rid, p): x.get("vbeln") for rid, b in best_by_run.items() for p, x in b.items() if x.get("vbeln")}
    fails = []
    for fo, r, posts in runs:
        for pdo, x in best_by_run[r["run_id"]].items():
            if x["status"] == "E":
                fails.append((r, pdo, x, posts))
    need_log = [pdo for r, pdo, x, _ in fails if "Call to SAP failed" in (x.get("msg") or "")]
    zlog = {}
    if need_log:
        lines = ["PDO IN ("] + [f"'{p}'" + ("," if k < len(need_log) - 1 else ")") for k, p in enumerate(need_log)]
        for pdo, st, eb, vb in rfc(cfg, env, "ZPORTAL_DO_LOG", ["PDO", "STATUS", "EBELN", "VBELN"], lines):
            zlog[pdo.strip()] = (st.strip(), eb.strip(), vb.strip())
    out, new = {}, 0
    for r, pdo, x, posts in fails:
        key = f"{VERSION}|{r['run_id']}|{pdo}|{x.get('msg', '')}"
        if key in cache and "Call to SAP failed" not in key:
            out[(r["run_id"], pdo)] = cache[key]
            continue
        f = sap_push.split_fields("E", x.get("msg", ""))
        try:
            if f["err_type"] == "Bin short" and f["bin"]:
                post = next((j for j in posts if any(y["pdo"] == pdo for y in j.get("results") or [])), posts[-1])
                rem = _bin_short(cfg, rfc, env, r, pdo, f, post, all_dos)
            else:
                rem = _other(x.get("msg", ""), zlog.get(pdo))
        except Exception as e:                                   # never break the load for a remark
            rem = dict(category="REMARK NOT BUILT", remark=f"SAP message: {x.get('msg', '')} (remark lookup failed: {e})"[:2000], taken_by="")
        cache[key] = rem
        out[(r["run_id"], pdo)] = rem
        new += 1
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), indent=1)
    print(f"fail remarks: {len(out)} failed DOs ({new} looked up)", flush=True)
    return out
