"""MSA putaway bin suggestion per material document (MBLNR): every crate of one GR -> an empty MSA bin.
VIEW ONLY (nothing is posted in SAP).

Live from SAP (V2 RFC proxy, RFC_READ_TABLE, system = SAP connection setting "live_env", default prod):
  crates    ZWM_ITEM_PUTWAY of the material document (crate-wise GR scanning table): crate x article x GR qty;
            a crate with a bin (LGPLA) or putaway TO already = done, the rest gets a suggestion
  reserved  ZWM_BIN_GRC bins LOCKED for any GR - never suggested
  free bins LAGP of the DC's pick storage type: LPTYP F1, empty (KZLER = X), not blocked (SKZUA / SKZUE blank)
  homes     LQUA of the pick storage type for the crates' articles = where they are picked today
Bin sequence: Snowflake copy of ZWM_BIN_SORTING. MSA section: bin prefix -> msa_section.json.
Rule: one crate per empty bin; the crate goes to the MSA section where most of its pieces already live, into the
free bin nearest (by bin sequence) to those existing bins. Crates whose articles have no pick bin yet get the
lowest-sequence free bin of the section with the most free bins and are flagged.
GR / PO info per crate from ZWM_ITEM_PUTWAY (crate-wise GR scanning table, Snowflake copy).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import statistics
import threading
import time
import traceback
from collections import Counter, OrderedDict, defaultdict

import xlsxwriter

import data
import live_stock
import sap_push

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "RUN_LOG", "PUTAWAY")
PICK_TYPE = {"DW01": "E03", "DH24": "E01"}
CRATE_RE = re.compile(r"^[A-Z0-9]{1,4}-\d{3,}$")          # KL-0956188, D1-2889675, YLW-1982, BBLU-02720
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
JOBS: dict[str, dict] = {}
_LOCK = threading.Lock()
MSA = json.load(open(os.path.join(HERE, "msa_section.json"), encoding="utf-8"))


def _read(cfg, env, table, fields, lines):
    return live_stock._rfc_read(cfg, env, table, fields, lines)


def start(mblnr, mjahr, user) -> dict:
    mblnr = re.sub(r"\D", "", str(mblnr or ""))
    mjahr = re.sub(r"\D", "", str(mjahr or ""))
    if not mblnr:
        return dict(ok=False, message="Enter the material document (MBLNR)")
    mblnr = mblnr.zfill(10)
    with _LOCK:
        if any(j["state"] == "running" and j["mblnr"] == mblnr for j in JOBS.values()):
            return dict(ok=False, message=f"A suggestion for {mblnr} is already running")
        cfg = sap_push.load_config(with_secrets=True)
        env = cfg.get("live_env") or "prod"
        jid = f"{mblnr}_{dt.datetime.now():%Y%m%d_%H%M%S}"
        j = dict(id=jid, mblnr=mblnr, mjahr=mjahr, dc="", types=[], env=env, user=user, state="running",
                 step="starting", started=dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S"), finished="",
                 summary={}, rows=[], file="", error="")
        JOBS[jid] = j
    threading.Thread(target=_run, args=(j, cfg, env), daemon=True).start()
    return dict(ok=True, job=j)


def _run(j, cfg, env):
    t0 = time.time()
    try:
        # 1 crates of the material document (crate-wise GR scan table)
        j["step"] = "reading crates of the material document"
        where = [f"MBLNR = '{j['mblnr']}'"] + ([f"AND MJAHR = '{j['mjahr']}'"] if j["mjahr"] else [])
        recs = _read(cfg, env, "ZWM_ITEM_PUTWAY",
                     ["CRATE", "MATNR", "GR_MENGE", "MENGE", "WERKS", "LGPLA", "TANUM", "TO_PROC", "GR_PROC",
                      "EDOCNO", "EBELN", "MJAHR", "SCDAT"], where)
        if not recs:
            raise RuntimeError(f"No crates found in ZWM_ITEM_PUTWAY for material document {j['mblnr']}"
                               + (f" / {j['mjahr']}" if j["mjahr"] else ""))
        plants = Counter(x[4] for x in recs)
        dc = plants.most_common(1)[0][0]
        if dc not in PICK_TYPE:
            raise RuntimeError(f"Plant {dc} has no MSA pick storage type set up (known: {', '.join(PICK_TYPE)})")
        ptype = PICK_TYPE[dc]
        j["dc"] = dc
        crates, done = OrderedDict(), OrderedDict()
        grinfo = {}
        for cr, m, grq, q, w, bin0, tanum, top, grp, edoc, ebeln, mj, scdat in recs:
            qty = float(grq or 0) or float(q or 0)
            put = bool((bin0 or "").strip()) or (tanum or "").strip("0 ") != "" or (top or "").strip() == "X"
            tgt = done if put else crates
            c = tgt.setdefault(cr, dict(crate=cr, lgtyp="GR", arts=Counter(), bin=(bin0 or "").strip(),
                                        tanum=(tanum or "").lstrip("0"), gr_done=(grp or "").strip() == "X"))
            c["arts"][m.lstrip("0")] += qty
            grinfo[cr] = (edoc or "", ebeln or "", scdat or "")
            j["mjahr"] = j["mjahr"] or mj
        # 2 free (empty, unblocked F1) bins of the pick storage type
        j["step"] = "reading empty MSA bins"
        reserved = {b for (b,) in _read(cfg, env, "ZWM_BIN_GRC", ["LGPLA"],
                                         [f"LGNUM = 'V2R' AND LOCKED = 'X'"])}
        free = []
        for ch in LETTERS:
            for b, ber in _read(cfg, env, "LAGP", ["LGPLA", "LGBER"],
                                [f"LGNUM = 'V2R' AND LGTYP = '{ptype}' AND LPTYP = 'F1' AND KZLER = 'X'",
                                 f"AND SKZUA = ' ' AND SKZUE = ' ' AND LGPLA LIKE '{ch}%'"]):
                if b not in reserved:
                    free.append(b)
        # 3 where the crates' articles are picked today
        j["step"] = "reading current pick locations"
        arts = sorted({m for c in crates.values() for m in c["arts"]})
        homes = defaultdict(list)
        for i in range(0, len(arts), 100):
            part = arts[i:i + 100]
            lines = [f"LGNUM = 'V2R' AND WERKS = '{dc}' AND LGTYP = '{ptype}' AND MATNR IN ("]
            lines += [f"'{m.zfill(18)}'" + ("," if k < len(part) - 1 else ")") for k, m in enumerate(part)]
            for b, m, v in _read(cfg, env, "LQUA", ["LGPLA", "MATNR", "VERME"], lines):
                homes[m.lstrip("0")].append(b)
        # 4 bin sequence + crate GR info (Snowflake copies)
        j["step"] = "bin sequence + GR info"
        seq, grinfo = {}, {}
        conn = data.connect()
        try:
            cur = conn.cursor()
            cur.execute("""select lgpla, min(sort) from V2RETAIL.BRONZE.ZWM_BIN_SORTING
                           where lgnum = 'V2R' and lgtyp = %(t)s group by 1""", {"t": ptype})
            for b, s_ in cur.fetchall():
                if s_ and s_.isdigit() and s_ not in ("00000", "77777", "99999"):
                    seq[b] = int(s_)
        finally:
            conn.close()
        # 5 assign: one crate per free bin
        j["step"] = "assigning bins"
        smap = MSA.get(dc, {})
        sec_of = lambda b: smap.get(b[:2], b[:2])
        BIG = 10 ** 9
        pool = defaultdict(list)
        for b in free:
            if smap and b[:2] not in smap:          # wall / cleaning / IT / special areas are not MSA pick bins
                continue
            pool[sec_of(b)].append(b)
        for s_ in pool:
            pool[s_].sort(key=lambda b: (seq.get(b, BIG), b))
        free_start = {s_: len(v) for s_, v in pool.items()}

        std = re.compile(r"^([A-Z][0-9])-([0-9]{2})([0-9]{2})-")

        def code_dist(b, homes_):
            """distance by bin code when no sequence: same aisle-level, rows x10 + bays"""
            mb = std.match(b)
            best = BIG
            for h in homes_:
                mh = std.match(h)
                if mb and mh and mb.group(1) == mh.group(1):
                    best = min(best, abs(int(mb.group(2)) - int(mh.group(2))) * 10 + abs(int(mb.group(3)) - int(mh.group(3))))
            return best

        def take(section, anchor, homes_=()):
            lst = pool.get(section) or []
            if not lst:
                return None
            if anchor is None:
                if homes_:
                    k = min(range(len(lst)), key=lambda i: (code_dist(lst[i], homes_), seq.get(lst[i], BIG), lst[i]))
                    return lst.pop(k)
                return lst.pop(0)
            k = min(range(len(lst)), key=lambda i: (abs(seq.get(lst[i], BIG) - anchor), lst[i]))
            return lst.pop(k)

        def choose(c):
            sec_pcs, sec_bins = Counter(), defaultdict(list)
            for m, q in c["arts"].items():
                for hb in homes.get(m, []):
                    sec_pcs[sec_of(hb)] += q
                    sec_bins[sec_of(hb)].append(hb)
            bin_, reason, home_sec, near = None, "", "", ""
            if sec_pcs:
                ranked = [s_ for s_, _ in sec_pcs.most_common()]
                home_sec = ranked[0]
                for s_ in ranked:
                    seqs = [seq[b] for b in sec_bins[s_] if b in seq]
                    anchor = int(statistics.median(seqs)) if seqs else None
                    bin_ = take(s_, anchor, sec_bins[s_])
                    if bin_:
                        near = min(sec_bins[s_], key=lambda b: (abs(seq.get(b, BIG) - seq.get(bin_, BIG)) if anchor is not None
                                                                else code_dist(bin_, [b]), b))
                        reason = ("Next to the articles' pick bins" if s_ == home_sec
                                  else f"Home section {home_sec} full - next section where the articles live")
                        break
                if not bin_:
                    reason = "No free bin in the articles' sections"
            if not bin_:
                best = max(pool, key=lambda s_: len(pool[s_]), default=None)
                if best:
                    bin_ = take(best, None)
                    reason = (reason + " - placed in section with most free bins") if reason else \
                        "New article(s) - no pick bin yet; section with most free bins"
                else:
                    reason = reason or "No free MSA bin left"
            return dict(bin=bin_ or "", reason=reason, home=home_sec, near=near)

        def stocked(bins):
            """bins (codes) holding ANY quant in ANY storage type of the SAME plant (DC) - live LQUA.
            The same bin code in the other DC (other plant / storage type) is a different physical bin."""
            hit = set()
            bins = sorted(bins)
            for k in range(0, len(bins), 100):
                part = bins[k:k + 100]
                lines = [f"LGNUM = 'V2R' AND WERKS = '{dc}' AND LGPLA IN ("]
                lines += [f"'{b}'" + ("," if n < len(part) - 1 else ")") for n, b in enumerate(part)]
                for b, t_ in _read(cfg, env, "LQUA", ["LGPLA", "LGTYP"], lines):
                    hit.add(b)
            return hit

        order = sorted(crates.values(), key=lambda c: (not any(homes.get(m) for m in c["arts"]), -sum(c["arts"].values()), c["crate"]))
        picks = [(c, choose(c)) for c in order]
        # every proposed bin must hold NO stock in any storage type - check live, replace, check again
        j["step"] = "checking proposed bins have no stock in any storage type of this DC"
        checked, rejected, replaced = set(), set(), 0
        for _round in range(8):
            new = {p["bin"] for _, p in picks if p["bin"] and p["bin"] not in checked}
            if not new:
                break
            bad = stocked(new)
            checked |= new
            rejected |= bad
            for n, (c, p) in enumerate(picks):
                if p["bin"] in bad:
                    p2 = choose(c)
                    p2["reason"] += " (first choice had stock in another storage type of this DC - replaced)"
                    picks[n] = (c, p2)
                    replaced += 1
        rows = []
        for c, p in picks:
            bin_ = p["bin"]
            gi = grinfo.get(c["crate"], ("", "", ""))
            rows.append(dict(crate=c["crate"], lgtyp=c["lgtyp"], articles=len(c["arts"]), pcs=sum(c["arts"].values()),
                             main=c["arts"].most_common(1)[0][0] if c["arts"] else "",
                             bin=bin_, section=sec_of(bin_) if bin_ else "", seq=seq.get(bin_, "") if bin_ else "",
                             home=p["home"], near=p["near"], reason=p["reason"], gr=gi[0], po=gi[1], scan=gi[2],
                             art_list=", ".join(f"{m} x{int(q)}" for m, q in c["arts"].most_common(8))))
        for c in done.values():
            gi = grinfo.get(c["crate"], ("", "", ""))
            rows.append(dict(crate=c["crate"], lgtyp="done", articles=len(c["arts"]), pcs=sum(c["arts"].values()),
                             main=c["arts"].most_common(1)[0][0] if c["arts"] else "", bin=c["bin"],
                             section=sec_of(c["bin"]) if c["bin"] else "", seq=seq.get(c["bin"], "") if c["bin"] else "",
                             home="", near="", reason=f"Already put away" + (f" (TO {c['tanum']})" if c["tanum"] else ""),
                             gr=gi[0], po=gi[1], scan=gi[2],
                             art_list=", ".join(f"{m} x{int(q)}" for m, q in c["arts"].most_common(8))))
        rows.sort(key=lambda r: (r["lgtyp"] == "done", r["bin"] == "", r["section"],
                                 r["seq"] if r["seq"] != "" else BIG, r["crate"]))
        stamp = dt.datetime.now()
        folder = os.path.join(OUT, stamp.strftime("%Y-%m-%d"))
        os.makedirs(folder, exist_ok=True)
        name = f"PUTAWAY_{j['id']}.xlsx"
        todo = [r for r in rows if r["lgtyp"] != "done"]
        summ = dict(mblnr=j["mblnr"], mjahr=j["mjahr"], dc=dc, crates=len(todo), already=len(done),
                    assigned=sum(1 for r in todo if r["bin"]),
                    unassigned=sum(1 for r in todo if not r["bin"]),
                    next_to_home=sum(1 for r in rows if r["reason"].startswith("Next to")),
                    new_articles=sum(1 for r in rows if r["reason"].startswith("New article")),
                    pcs=sum(r["pcs"] for r in todo), free_bins=len(free), free_left=sum(len(v) for v in pool.values()),
                    reserved=len(reserved), rejected_stock=len(rejected), replaced=replaced,
                    seconds=round(time.time() - t0, 1),
                    by_section=sorted([[s_, free_start.get(s_, 0), free_start.get(s_, 0) - len(pool.get(s_, []))]
                                       for s_ in set(free_start) | {r["section"] for r in rows if r["section"]}]))
        _write(os.path.join(folder, name), j, rows, summ, stamp, ptype)
        j.update(summary=summ, rows=rows[:3000], file=os.path.join(stamp.strftime("%Y-%m-%d"), name))
        with open(os.path.join(folder, name.replace(".xlsx", ".json")), "w", encoding="utf-8") as fh:
            json.dump(dict(j, state="done", step="done", finished=stamp.strftime("%d-%m-%Y %H:%M:%S")), fh, indent=1)
    except Exception as e:
        traceback.print_exc()
        j["error"] = f"{type(e).__name__}: {e}"[:300]
    j["state"] = "done"
    j["step"] = "done"
    j["finished"] = dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S")


def _write(path, j, rows, s, stamp, ptype):
    wb = xlsxwriter.Workbook(path)
    h = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#1F3A5F", "text_wrap": True, "valign": "top"})
    t = wb.add_format({"num_format": "@"})
    num = wb.add_format({"num_format": "#,##0"})
    bold = wb.add_format({"bold": True, "font_size": 13})
    it = wb.add_format({"italic": True, "font_color": "#5A6676"})
    warn = wb.add_format({"num_format": "@", "font_color": "#8A5A00"})
    ws = wb.add_worksheet("PUTAWAY LIST")
    cols = ["Crate", "Status", "Suggested bin", "MSA section", "Bin sequence", "Articles", "Pieces",
            "Main article", "Articles (top 8)", "Reason", "Articles' home section", "Nearest existing bin",
            "GR document", "PO", "Scan date"]
    ws.write_row(0, 0, cols, h)
    for i, r in enumerate(rows, 1):
        vals = [r["crate"], "Already put away" if r["lgtyp"] == "done" else "To put away", r["bin"], r["section"], str(r["seq"])]
        for k, v in enumerate(vals):
            ws.write_string(i, k, str(v), t)
        ws.write_number(i, 5, r["articles"], num)
        ws.write_number(i, 6, r["pcs"], num)
        ws.write_string(i, 7, r["main"], t)
        ws.write_string(i, 8, r["art_list"], t)
        ws.write_string(i, 9, r["reason"], t if r["reason"].startswith("Next to") else warn)
        for k, v in enumerate([r["home"], r["near"], r["gr"], r["po"], r["scan"]], 10):
            ws.write_string(i, k, str(v), t)
    ws.set_column(0, 4, 13)
    ws.set_column(5, 6, 9)
    ws.set_column(7, 7, 15)
    ws.set_column(8, 8, 46)
    ws.set_column(9, 9, 44)
    ws.set_column(10, 14, 14)
    ws.freeze_panes(1, 1)
    ws.autofilter(0, 0, max(len(rows), 1), len(cols) - 1)
    sm = wb.add_worksheet("SUMMARY")
    lines = [(f"MSA putaway bin suggestion - material document {j['mblnr']} {j['mjahr']} (view only, nothing posted)", bold),
             (f"DC {j['dc']} · pick storage type {ptype} · SAP {j['env'].upper()} read {stamp:%d-%m-%Y %H:%M}", it), ("", None),
             (f"Crates to put away: {s['crates']:,} ({s['pcs']:,.0f} pcs) · bin suggested: {s['assigned']:,} · no free bin: "
              f"{s['unassigned']:,} · already put away: {s['already']:,}", bold),
             (f"Next to the articles' pick bins: {s['next_to_home']:,} · new articles (no pick bin yet): {s['new_articles']:,}", None),
             (f"Empty F1 bins found: {s['free_bins']:,} (bins reserved for other GRs in ZWM_BIN_GRC excluded: "
              f"{s['reserved']:,}) · still free after this list: {s['free_left']:,}", None),
             (f"Every proposed bin was checked live in SAP: no stock in ANY storage type of {j['dc']} (the same bin code in "
              f"the other DC does not count). Bins dropped because they held stock: {s['rejected_stock']:,}", None),
             ("", None),
             ("Rule: the crate goes to the MSA section where most of its pieces are picked today, into the empty F1 bin "
              "nearest (bin sequence) to those bins. Empty = LAGP empty flag, not blocked for putaway / removal.", it),
             ("Do the putaway on the HHT (crate to MSA bin). Bins can be taken by someone else meanwhile - re-run before a new wave.", it)]
    for i, (x, f) in enumerate(lines):
        sm.write(i, 0, x, f) if f else sm.write(i, 0, x)
    sm.write_row(len(lines) + 1, 0, ["MSA section", "Empty F1 bins", "Used by this list"], h)
    for i, (sec, n, u) in enumerate(s["by_section"], len(lines) + 2):
        sm.write_string(i, 0, sec)
        sm.write_number(i, 1, n, num)
        sm.write_number(i, 2, u, num)
    sm.set_column(0, 0, 120)
    sm.set_column(1, 2, 16)
    wb.close()


def get(jid):
    j = JOBS.get(jid)
    if j:
        return j
    for root, _, files in os.walk(OUT):
        if f"PUTAWAY_{jid}.json" in files:
            return json.load(open(os.path.join(root, f"PUTAWAY_{jid}.json"), encoding="utf-8"))
    return None


def recent(limit=30):
    """Latest suggestions (one per material document) for the page."""
    seen, out = set(), []
    items = [(j["id"], j) for j in JOBS.values()]
    for root, _, fs in os.walk(OUT):
        for f_ in fs:
            if f_.startswith("PUTAWAY_") and f_.endswith(".json"):
                items.append((f_[8:-5], os.path.join(root, f_)))
    for jid, x in sorted(items, key=lambda kv: kv[0].split("_", 1)[-1], reverse=True):
        mb = jid.split("_")[0]
        if mb in seen:
            continue
        seen.add(mb)
        j = x if isinstance(x, dict) else json.load(open(x, encoding="utf-8"))
        out.append(dict(id=j["id"], mblnr=j.get("mblnr", mb), dc=j.get("dc", ""), state=j["state"],
                        finished=j.get("finished", ""), summary=j.get("summary", {}), user=j.get("user", "")))
        if len(out) >= limit:
            break
    return out
