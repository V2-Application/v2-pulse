"""Store SDC V01 picklist: HU-wise, article-wise, with where every piece goes - 0001 (display) or the store's MSA bin.
VIEW ONLY (nothing is posted in SAP).

Store GR is HU-wise into warehouse SDC, storage type V01 (ST Goods Receipt Area, SLoc 0002, bin = GR document).
From V01 the stock goes either to SLoc 0001 (display) or into the store's own MSA storage type = last 3 characters of
the store code (HD22 -> D22, HY05 -> Y05).

Live from SAP (V2 RFC proxy, RFC_READ_TABLE, system = SAP connection setting "live_env", default prod):
  V01 stock   LQUA LGNUM SDC, LGTYP V01, WERKS = store: GR document (LGPLA), article, qty, delivery (VBELN), GR date
  HUs         VEKP (VPOBJKEY = delivery) + VEPO = HU x article x packed qty; V01 qty of delivery x article is spread
              over its HUs in HU order (V01 left over without an HU = line "NO HU")
  MSA bins    LAGP of the store's MSA type (all bins, empty flag, blocks) + LQUA of that type (what sits where)
  barcodes    MEAN EAN11 of the articles (scan an EAN or the article code)
Snowflake: article -> major category (SILVER.DIM_ARTICLE_V2 + DIM_MERCH_HIERARCHY), trading filter.
0001 qty (user 19-11-2026): ZWM_PICKMRP logic with its masters (pickmrp.py, port of ZVAR_ART_RATIO_TEST1) - the pick
qty per article the t-code would send to 0001, only V01 stock counted (MSA stock ignored). Replaces the IST MBQ display gap
(backup v01pick_bak_nopickmrp.py).

Rule (user 13-11-2026):
  store without MSA bins -> everything to 0001
  store with MSA bins    -> ZWM_PICKMRP pick qty per article; lines oldest GR first fill it
                            (to 0001), the rest goes to MSA: the article's own bin -> a bin of the same generic article
                            -> the bin holding most of the same major category -> an empty unblocked bin (one per generic
                            article, then reused)
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import threading
import time
import traceback
from collections import Counter, OrderedDict, defaultdict

import xlsxwriter

import data
import live_stock
import pickmrp
import sap_push

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "RUN_LOG", "V01PICK")
JOBS: dict[str, dict] = {}
_LOCK = threading.Lock()

# ---- picklist register (16-11-2026): number per run, date / time filter ----
INDEX = os.path.join(OUT, "_register.json")
_IDX_LOCK = threading.Lock()
_IDX: list | None = None


def _when(j):
    return dt.datetime.strptime(j.get("finished") or j["started"], "%d-%m-%Y %H:%M:%S")


def _reg_row(j):
    w = _when(j)
    return dict(id=j["id"], pick_no=j.get("pick_no", ""), run_of_day=j.get("run_of_day"), store=j["store"],
                date=w.strftime("%Y-%m-%d"), time=w.strftime("%H:%M:%S"), started=j.get("started", ""),
                finished=j.get("finished", ""), user=j.get("user", ""), has_msa=j.get("has_msa"), state="done",
                error=j.get("error", ""), summary=j.get("summary", {}), file=j.get("file", ""), sap=j.get("sap", {}))


def _reg_save():
    tmp = INDEX + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(_IDX, fh, default=str)
    os.replace(tmp, INDEX)


def _register():
    """Register rows (oldest first). Built once from the saved runs; old runs get their number here."""
    global _IDX
    if _IDX is None:
        try:
            _IDX = json.load(open(INDEX, encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            paths = []
            for root, _, fs in os.walk(OUT):
                paths += [os.path.join(root, f) for f in fs if f.startswith("V01PICK_") and f.endswith(".json")]
            _IDX = []
            for p in sorted(paths, key=lambda p: os.path.basename(p)[8:-5].split("_", 1)[-1]):
                j = json.load(open(p, encoding="utf-8"))
                if not j.get("pick_no"):
                    _number(j)
                    with open(p, "w", encoding="utf-8") as fh:
                        json.dump(j, fh, default=str)
                _IDX.append(_reg_row(j))
            _reg_save()
    return _IDX


def _number(j):
    """Picklist no (user 17-11-2026): one universal 10-digit running series starting 4000000001, all stores, never
    resets. run_of_day = run 1, 2 ... of that store on that day."""
    w = _when(j)
    day = w.strftime("%Y-%m-%d")
    j["run_of_day"] = 1 + sum(1 for r in (_IDX or []) if r["store"] == j["store"] and r["date"] == day)
    seq = [int(r["pick_no"]) for r in (_IDX or [])
           if len(r.get("pick_no") or "") == 10 and r["pick_no"].isdigit() and r["pick_no"].startswith("4")]
    j["pick_no"] = str(max(seq, default=4000000000) + 1)

LGNUM = "SDC"
SEGS = ("APP", "GM", "MKT")   # user 13-11-2026: trading articles of these segments only
NON_TRADING = {"1510", "1511", "1512", "1513", "1516", "1517", "1518", "1519", "1710", "1720", "1721", "VERP",
               "1810", "1811", "1820", "1821", "1233"}   # + every 2xxx (raw material / production)


def _trading(mtart, seg):
    t = (mtart or "").strip().upper()
    return (seg or "").strip().upper() in SEGS and t not in NON_TRADING and not t.startswith("2")


def _read(cfg, env, table, fields, lines):
    return live_stock._rfc_read(cfg, env, table, fields, lines)


def _in(cfg, env, table, fields, head, col, values, size=60):
    """RFC_READ_TABLE with  head AND col IN (...)  in chunks; one value per option line (72-char line limit)."""
    out = []
    values = list(values)
    for i in range(0, len(values), size):
        part = values[i:i + size]
        lines = [f"{head} AND {col} IN (" if head else f"{col} IN ("]
        lines += [f"'{v}'" + ("," if k < len(part) - 1 else ")") for k, v in enumerate(part)]
        out += _read(cfg, env, table, fields, lines)
    return out


def _f(v):
    try:
        return float(str(v).replace(",", "").strip() or 0)
    except ValueError:
        return 0.0


def start(store, user) -> dict:
    store = re.sub(r"[^A-Z0-9]", "", str(store or "").upper())
    if len(store) != 4:
        return dict(ok=False, message="Enter the 4-character store code, e.g. HD22")
    with _LOCK:
        if any(j["state"] == "running" and j["store"] == store for j in JOBS.values()):
            return dict(ok=False, message=f"A picklist for {store} is already running")
        cfg = sap_push.load_config(with_secrets=True)
        env = cfg.get("live_env") or "prod"
        jid = f"{store}_{dt.datetime.now():%Y%m%d_%H%M%S}"
        j = dict(id=jid, store=store, msa=store[-3:], has_msa=False, env=env, user=user, state="running",
                 step="starting", started=dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S"), finished="",
                 summary={}, rows=[], file="", error="", mbq_asof="")
        JOBS[jid] = j
    threading.Thread(target=_run, args=(j, cfg, env), daemon=True).start()
    return dict(ok=True, job=j)


def _run(j, cfg, env):
    t0 = time.time()
    st, msa = j["store"], j["msa"]
    try:
        # 1 V01 stock of the store
        j["step"] = "reading V01 stock"
        v01 = OrderedDict()            # (vbeln, matnr) -> dict(qty, gr docs, first GR date)
        for lgpla, m, q, vb, wd, bq, sk in _read(cfg, env, "LQUA", ["LGPLA", "MATNR", "VERME", "VBELN", "WDATU", "BESTQ", "SOBKZ"],
                                                 [f"LGNUM = '{LGNUM}' AND WERKS = '{st}' AND LGTYP = 'V01'"]):
            q = _f(q)
            if q <= 0:
                continue
            k = (vb.lstrip("0") and vb, m.lstrip("0"))
            x = v01.setdefault(k, dict(qty=0.0, gr=set(), wdatu="99999999", flag=set()))
            x["qty"] += q
            x["gr"].add(lgpla)
            x["wdatu"] = min(x["wdatu"], wd or "99999999")
            if bq.strip() or sk.strip():
                x["flag"].add(f"{'stock cat ' + bq if bq.strip() else ''}{' special ' + sk if sk.strip() else ''}".strip())
        if not v01:
            raise RuntimeError(f"No V01 stock for store {st} in warehouse {LGNUM}")
        # 2 HUs of the deliveries
        j["step"] = f"reading HUs of {len({k[0] for k in v01 if k[0]}):,} deliveries"
        dlv = sorted({k[0] for k in v01 if k[0]})
        hus = {}                        # venum -> (exidv, delivery)
        for venum, exidv, key in _in(cfg, env, "VEKP", ["VENUM", "EXIDV", "VPOBJKEY"], "", "VPOBJKEY", dlv, 50):
            hus[venum] = (exidv.lstrip("0") or exidv, key)
        j["step"] = f"reading contents of {len(hus):,} HUs"
        packed = defaultdict(list)     # (vbeln, matnr) -> [(exidv, qty)]
        for venum, m, q, w in _in(cfg, env, "VEPO", ["VENUM", "MATNR", "VEMNG", "WERKS"], "", "VENUM", sorted(hus), 80):
            if w and w != st:
                continue
            ex, key = hus[venum]
            packed[(key, m.lstrip("0"))].append((ex, _f(q)))
        # 3 spread V01 qty over HUs
        lines = []
        hu_total = Counter()
        for (vb, m), x in v01.items():
            left = x["qty"]
            for ex, q in sorted(packed.get((vb, m), [])):
                hu_total[ex] += q
                if left <= 0:
                    continue
                take = min(q, left)
                left -= take
                lines.append(dict(hu=ex, dlv=vb, art=m, qty=take, hu_qty=q, gr=",".join(sorted(x["gr"])), wdatu=x["wdatu"],
                                  flag=", ".join(sorted(x["flag"]))))
            if left > 1e-9:
                lines.append(dict(hu="NO HU", dlv=vb, art=m, qty=left, hu_qty=0, gr=",".join(sorted(x["gr"])), wdatu=x["wdatu"],
                                  flag=", ".join(sorted(x["flag"]))))
        # 4 store MSA bins
        j["step"] = f"reading MSA storage type {msa}"
        bins = {}
        try:
            for b, kz, sa, se in _read(cfg, env, "LAGP", ["LGPLA", "KZLER", "SKZUA", "SKZUE"],
                                       [f"LGNUM = '{LGNUM}' AND LGTYP = '{msa}'"]):
                bins[b] = dict(empty=kz == "X", blocked=bool(sa.strip() or se.strip()))
        except Exception:
            bins = {}
        j["has_msa"] = has_msa = bool(bins)
        msa_q = defaultdict(Counter)   # matnr -> bin -> qty
        if has_msa:
            for b, m, q in _read(cfg, env, "LQUA", ["LGPLA", "MATNR", "VERME"],
                                 [f"LGNUM = '{LGNUM}' AND WERKS = '{st}' AND LGTYP = '{msa}'"]):
                if _f(q) > 0:
                    msa_q[m.lstrip("0")][b] += _f(q)
        # 5 barcodes
        j["step"] = "reading barcodes"
        arts = sorted({l["art"] for l in lines} | set(msa_q))
        ean = defaultdict(list)
        for m, e in _in(cfg, env, "MEAN", ["MATNR", "EAN11"], "", "MATNR", [a.zfill(18) for a in sorted({l["art"] for l in lines})], 80):
            if e.strip():
                ean[m.lstrip("0")].append(e.strip())
        # 6 Snowflake: major category + MBQ / 0001 stock
        j["step"] = "major category"
        info, trading = {}, set()
        conn = data.connect()
        try:
            cur = conn.cursor()
            for i in range(0, len(arts), 5000):
                part = arts[i:i + 5000]
                cur.execute("SELECT a.ARTICLE_CODE, a.ARTICLE_DESC, h.MAJ_CATEGORY, a.ARTICLE_TYPE, h.SEGMENT "
                            "FROM V2RETAIL.SILVER.DIM_ARTICLE_V2 a "
                            "LEFT JOIN V2RETAIL.SILVER.DIM_MERCH_HIERARCHY h ON h.MATKL = a.MATERIAL_GROUP "
                            "WHERE a.ARTICLE_CODE IN (" + ",".join(["%s"] * len(part)) + ")", part)
                for a, d, mc, mt, sg in cur.fetchall():
                    info[a] = (d or "", mc or "")
                    if _trading(mt, sg) and "CARRY" not in (mc or "").upper():   # carry bags out (user 13-11-2026)
                        trading.add(a)
        finally:
            conn.close()
        # trading articles of APP / GM / MKT only (user 13-11-2026); the rest is counted, not listed
        dropped = [l for l in lines if l["art"] not in trading]
        lines = [l for l in lines if l["art"] in trading]
        j["excluded"] = dict(lines=len(dropped), pcs=sum(l["qty"] for l in dropped), articles=len({l["art"] for l in dropped}))
        if not lines:
            raise RuntimeError(f"Store {st}: V01 has no trading APP / GM / MKT articles "
                               f"({j['excluded']['pcs']:,.0f} pcs of other articles left out)")
        # 6b ZWM_PICKMRP pick qty per article (live SAP, t-code masters)
        pm = pickmrp.run(cfg, env, st, step=lambda x: j.__setitem__("step", x))
        need = {a: float(int(q)) for a, q in pm["need"].items()}
        eng = {r["matnr"]: r for r in pm["rows"]}
        v01_arts = {l["art"] for l in lines}
        j["mbq_asof"] = f"ZWM_PICKMRP live {dt.datetime.now():%d-%m-%Y %H:%M}"
        j["pickmrp"] = dict(rol=pm["rol"], days=pm["days"], sale_from=pm["sale_from"], sale_to=pm["sale_to"],
                            zero_div=pm["zero_div"], secs=pm["secs"], load_secs=pm["load_secs"],
                            arts_need=sum(1 for a in v01_arts if need.get(a, 0) > 0),
                            need_v01_arts=sum(need.get(a, 0) for a in v01_arts),
                            need_all=sum(need.values()), arts_all=len(need))
        j["pm_rows"] = [{k: (float(r.get(k)) if isinstance(r.get(k), pickmrp.Decimal) else r.get(k, ""))
                         for k, _ in pickmrp.DETAIL_COLS} for r in pm["rows"] if r["matnr"] in v01_arts]
        j["pmn_rows"] = pickmrp.build_sap_report(cfg, env, pm.pop("data"))  # ZWM_PICKMRPN = ZVAR_ART_RATIO4 logic          # ZWM_PICKMRPN report, whole store (23-11-2026)
        # 7 route: oldest GR first fills the ZWM_PICKMRP pick qty of the article, rest to MSA
        j["step"] = "routing to 0001 / MSA"
        left = dict(need)
        mc_bin = defaultdict(Counter)
        for m, bc in msa_q.items():
            for b, q in bc.items():
                mc_bin[info.get(m, ("", ""))[1]][b] += q
        gen_bin = defaultdict(Counter)
        for m, bc in msa_q.items():
            for b, q in bc.items():
                gen_bin[m[:10]][b] += q
        used_bins = {b for bc in msa_q.values() for b in bc}
        free = sorted(b for b, x in bins.items() if x["empty"] and not x["blocked"] and b not in used_bins)
        new_bin = {}
        lines.sort(key=lambda l: (l["wdatu"], l["hu"] == "NO HU", l["hu"], l["art"]))
        today = dt.date.today()
        for l in lines:
            d, mc = info.get(l["art"], ("", ""))
            e = eng.get(l["art"], {})
            l.update(desc=d, mc=mc, ean=" ".join(ean.get(l["art"], [])[:3]),
                     mbq=need.get(l["art"], 0.0), st0001=float(e.get("labst1", 0) or 0), gap_before=left.get(l["art"], 0.0),
                     pm_status=e.get("status", ""), pm_flist4=float(e.get("flist4", 0) or 0))
            try:
                l["age"] = (today - dt.datetime.strptime(l["wdatu"], "%Y%m%d").date()).days
            except ValueError:
                l["age"] = None
            if not has_msa:
                l.update(to_0001=l["qty"], to_msa=0, bin="", why="Store has no MSA bins - all to 0001")
                continue
            t1 = float(min(l["qty"], int(left.get(l["art"], 0.0))))      # whole pieces only
            left[l["art"]] = left.get(l["art"], 0.0) - t1
            l["to_0001"], l["to_msa"] = t1, l["qty"] - t1
            if l["to_msa"] <= 0:
                l.update(bin="", why=f"PICKMRP pick {l['mbq']:,.0f} -> 0001")
                continue
            if t1 > 0:
                why = f"PICKMRP pick {t1:,.0f} pc -> 0001, rest MSA"
            elif l["mbq"] > 0:
                why = "PICKMRP pick already met by older GR -> MSA"
            elif l["art"] not in eng:
                why = "Not in PICKMRP (excluded major cat / no master) -> MSA"
            else:
                why = "PICKMRP: no pick (display / ROL met) -> MSA"
            if msa_q.get(l["art"]):
                b, r = msa_q[l["art"]].most_common(1)[0][0], "article's own bin"
            elif gen_bin.get(l["art"][:10]):
                b, r = gen_bin[l["art"][:10]].most_common(1)[0][0], "bin of the same generic article"
            else:
                b, r = None, ""          # new article for the MSA -> empty bin in pass 2
            l.update(bin=b, why=why, why2=r)
        # pass 2: new generic articles get empty bins, grouped by major category so a category sits on consecutive bins;
        # no empty bin left -> the bin holding most of the same major category
        need = sorted({(l["mc"], l["art"][:10]) for l in lines if l.get("bin") is None})
        for mc, g in need:
            if free:
                new_bin[g] = (free.pop(0), "empty bin (new article, kept next to its major category)")
            elif mc and mc_bin.get(mc):
                new_bin[g] = (mc_bin[mc].most_common(1)[0][0], f"no empty bin - bin holding most {mc}")
            else:
                new_bin[g] = ("", "NO FREE BIN - put in any MSA bin")
        for l in lines:
            if l.get("bin") is None:
                l["bin"], l["why2"] = new_bin[l["art"][:10]]
            if l.get("why2"):
                l["why"] = f"{l['why']} · {l['why2']}"
            l.pop("why2", None)
        # 8 summary + output
        hu_set = {l["hu"] for l in lines if l["hu"] != "NO HU"}
        s = dict(lines=len(lines), hus=len(hu_set), articles=len({l["art"] for l in lines}),
                 pcs=sum(l["qty"] for l in lines), to_0001=sum(l["to_0001"] for l in lines),
                 to_msa=sum(l["to_msa"] for l in lines), no_hu=sum(l["qty"] for l in lines if l["hu"] == "NO HU"),
                 deliveries=len(dlv), msa_bins=len(bins), msa_free=len(free),
                 new_bins=len({b for b, r in new_bin.values() if r.startswith("empty")}),
                 no_bin=sum(1 for l in lines if l["to_msa"] > 0 and not l["bin"]),
                 aged30=sum(l["qty"] for l in lines if (l["age"] or 0) > 30), secs=round(time.time() - t0, 1),
                 excl_pcs=j["excluded"]["pcs"], excl_lines=j["excluded"]["lines"],
                 pm_need=j["pickmrp"]["need_v01_arts"], pm_arts=j["pickmrp"]["arts_need"])
        for l in lines:
            for k in ("qty", "to_0001", "to_msa", "hu_qty", "mbq", "st0001", "gap_before", "pm_flist4"):
                l[k] = round(l[k], 3)
        j["summary"], j["rows"] = s, lines
        with _IDX_LOCK:   # number + file + register together: two runs of one store never get the same number
            _register()
            stamp = dt.datetime.now()
            j["finished"] = stamp.strftime("%d-%m-%Y %H:%M:%S")
            _number(j)
            folder = os.path.join(OUT, stamp.strftime("%Y-%m-%d"))
            os.makedirs(folder, exist_ok=True)
            j["file"] = os.path.relpath(os.path.join(folder, f"V01_PICKLIST_{j['store']}_{j['pick_no']}.xlsx"), OUT)
            _write(os.path.join(OUT, j["file"]), j, lines, s, stamp)
            j["state"] = "done"
            j["step"] = "done"
            with open(os.path.join(folder, f"V01PICK_{j['id']}.json"), "w", encoding="utf-8") as fh:
                json.dump(j, fh, default=str)
            _IDX.append(_reg_row(j))
            _reg_save()
        return
    except Exception as e:
        traceback.print_exc()
        j["error"] = f"{type(e).__name__}: {e}"[:300]
    j["state"] = "done"
    j["step"] = "done"
    j["finished"] = dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S")


def _write(path, j, rows, s, stamp):
    wb = xlsxwriter.Workbook(path)
    h = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#1F3A5F", "text_wrap": True, "valign": "top"})
    t = wb.add_format({"num_format": "@"})
    num = wb.add_format({"num_format": "#,##0"})
    bold = wb.add_format({"bold": True, "font_size": 13})
    it = wb.add_format({"italic": True, "font_color": "#5A6676"})

    def sheet(name, cols, data_rows, widths):
        ws = wb.add_worksheet(name)
        ws.write_row(0, 0, cols, h)
        for i, r in enumerate(data_rows, 1):
            for k, v in enumerate(r):
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    ws.write_number(i, k, v, num)
                else:
                    ws.write_string(i, k, "" if v is None else str(v), t)
        for k, w in enumerate(widths):
            ws.set_column(k, k, w)
        ws.freeze_panes(1, 1)
        ws.autofilter(0, 0, max(len(data_rows), 1), len(cols) - 1)

    sheet("PICKLIST HU-WISE",
          ["Picklist no", "HU", "Article", "EAN", "Description", "Major category", "V01 qty", "To 0001 (display)", "To MSA", "MSA bin",
           "Why", "HU packed qty", "Delivery", "GR document(s)", "GR date", "Age (days)", "PICKMRP pick qty (article)",
           "0001 stock (live)", "PICKMRP qty left before line", "Flag"],
          [[j.get("pick_no", ""), r["hu"], r["art"], r["ean"], r["desc"], r["mc"], r["qty"], r["to_0001"], r["to_msa"], r["bin"], r["why"],
            r["hu_qty"], r["dlv"], r["gr"], r["wdatu"], r["age"] if r["age"] is not None else "", r["mbq"], r["st0001"],
            r["gap_before"], r["flag"]] for r in rows],
          [22, 14, 15, 12, 40, 18, 9, 10, 9, 13, 48, 9, 12, 14, 10, 8, 8, 10, 10, 14])
    a = OrderedDict()
    for r in rows:
        if r["to_0001"] > 0:
            x = a.setdefault(r["art"], [r["art"], r["ean"], r["desc"], r["mc"], 0, set()])
            x[4] += r["to_0001"]
            x[5].add(r["hu"])
    sheet("TO 0001 ARTICLE-WISE", ["Article", "EAN", "Description", "Major category", "Qty to 0001", "From HUs"],
          [x[:5] + [", ".join(sorted(x[5]))] for x in sorted(a.values(), key=lambda x: (x[3], x[0]))], [15, 12, 40, 18, 10, 60])
    m = [r for r in rows if r["to_msa"] > 0]
    m.sort(key=lambda r: (r["bin"] or "ZZZ", r["art"]))
    sheet("TO MSA BIN-WISE", ["MSA bin", "Article", "EAN", "Description", "Major category", "Qty to MSA", "HU", "Why"],
          [[r["bin"], r["art"], r["ean"], r["desc"], r["mc"], r["to_msa"], r["hu"], r["why"]] for r in m],
          [13, 15, 12, 40, 18, 10, 14, 48])
    g, seen = OrderedDict(), set()
    for r in rows:
        x = g.setdefault(r["mc"] or "(none)", [r["mc"] or "(none)", 0, 0, 0, 0])
        if r["art"] not in seen:
            seen.add(r["art"])
            x[1] += r["mbq"]
        x[2] += r["qty"]
        x[3] += r["to_0001"]
        x[4] += r["to_msa"]
    sheet("MAJ CAT SUMMARY", ["Major category", "PICKMRP pick qty (V01 articles)", "V01 qty", "To 0001", "To MSA"],
          sorted(g.values(), key=lambda x: -x[2]), [22, 14, 10, 10, 10])
    sheet("PICKMRP CALC", [h for _, h in pickmrp.DETAIL_COLS],
          [[r.get(k, "") for k, _ in pickmrp.DETAIL_COLS]
           for r in sorted(j.get("pm_rows", []), key=lambda r: (str(r["maj_cat"]), str(r["pmata"]), str(r["matnr"])))],
          [15, 18, 13, 10, 6] + [10] * (len(pickmrp.DETAIL_COLS) - 5))
    if j.get("pmn_rows"):
        pickmrp.add_sap_report_sheet(wb, j["pmn_rows"])
    sm = wb.add_worksheet("NOTES")
    notes = [(f"V01 picklist {j.get('pick_no', '')} - store {j['store']} - {stamp:%d-%m-%Y %H:%M} - run {j.get('run_of_day', '')} of the day "
              f"(warehouse {LGNUM}) - view only, nothing posted", bold),
             (f"SAP {j['env'].upper()} read {stamp:%d-%m-%Y %H:%M} · 0001 qty = ZWM_PICKMRP logic, live SAP masters · "
              f"ROL {j.get('pickmrp', {}).get('rol', '-')} · days cover {j.get('pickmrp', {}).get('days', '-')} · sales "
              f"{j.get('pickmrp', {}).get('sale_from', '')}-{j.get('pickmrp', {}).get('sale_to', '')}", it), ("", None),
             (f"HUs {s['hus']:,} · lines {s['lines']:,} · articles {s['articles']:,} · V01 pcs {s['pcs']:,.0f} · "
              f"to 0001 {s['to_0001']:,.0f} · to MSA {s['to_msa']:,.0f} · V01 without HU {s['no_hu']:,.0f}", bold),
             (f"Trading articles of segment APP / GM / MKT only, no carry bags. Left out (carry bags, consumables, stationery, FA, scrap, packaging, "
              f"raw material, other segments): {s.get('excl_lines', 0):,} lines, {s.get('excl_pcs', 0):,.0f} pcs", None),
             (f"MSA storage type {j['msa']}: " + (f"{s['msa_bins']:,} bins, {s['new_bins']:,} empty bins given to new articles"
                                                 if j["has_msa"] else "no bins -> everything goes to 0001"), None), ("", None),
             ("Rule: pick qty to 0001 per article = ZWM_PICKMRP (ZVAR_ART_RATIO_TEST1) with its masters ZWM_MAJ_DISP, ZWM_MAJ_ACC_DEN, "
              "ZWM_GEN_ACC_DEN, ZWM_MAJ_SIZE_CON, ZWM_LMASTER / ZWM_CMASTER, ZWM_FOCUS, ZWM_IROD, ZWM_STOCK, ZWM_DAYS, ZWM_ROL, "
              "ZPP_STPO_MAST + 7-day FP/ZFP sales + live 0001 stock; only V01 stock counts as stock, MSA stock is ignored (in the t-code only the MSA type "
              "is picked). Sheet PICKMRP CALC shows every step. Lines are taken oldest GR first; each fills the pick qty of its "
              "article (to 0001, whole pieces), the rest goes to the MSA bin: the article's own bin, else a bin of the "
              "same generic article, else an empty unblocked bin (one per new generic article, new articles of one major category "
              "on consecutive bins), and only when no empty bin is left the bin holding most of the same major category.", it),
             ("V01 qty of a delivery x article is spread over its HUs in HU number order; V01 left over without an HU = 'NO HU'.", it),
             ("ZWM_PICKMRP leaves out MKT_ major categories, carry bag / packing / cash roll categories and MTART 1510 / 1512 - "
              "those V01 lines get no 0001 qty and go to MSA. Prepack (ZPP_STPO_MAST) packs are picked from MSA by the t-code, not from V01.", it)]
    for i, (x, f) in enumerate(notes):
        sm.write(i, 0, x, f) if f else sm.write(i, 0, x)
    sm.set_column(0, 0, 140)
    wb.close()


# ---- send to SAP custom table (16-11-2026): Z_V01_PICKLIST_SAVE -> ZWM_V01_PICK_H / ZWM_V01_PICK_I ----
SAP_CFG = os.path.normpath(os.path.join(HERE, "config", "v01_sap.json"))
SAP_TEXT = {"S": "Saved in SAP", "D": "Already in SAP", "T": "Check OK (test)", "E": "Error"}
_SAP_BUSY: set = set()


def sap_cfg() -> dict:
    c = dict(env="dev", fm="Z_V01_PICKLIST_SAVE")
    try:
        c.update(json.load(open(SAP_CFG, encoding="utf-8")))
    except FileNotFoundError:
        pass
    return c


def _num(v):
    try:
        return round(float(v or 0), 3)
    except (TypeError, ValueError):
        return 0


def sap_payload(j, by):
    s, w = j.get("summary", {}), _when(j)
    items = [dict(exidv=str(r.get("hu") or "")[:20], matnr=str(r.get("art") or ""), maj_cat=str(r.get("mc") or "")[:20],
                  vbeln=str(r.get("dlv") or "")[:10], gr_docs=str(r.get("gr") or "")[:40],
                  gr_date=str(r.get("wdatu") or "")[:8] if str(r.get("wdatu") or "").isdigit() else "",
                  age_days=int(r["age"]) if r.get("age") is not None else 0, v01_qty=_num(r.get("qty")),
                  hu_qty=_num(r.get("hu_qty")), to_0001=_num(r.get("to_0001")), to_msa=_num(r.get("to_msa")),
                  msa_lgpla=str(r.get("bin") or "")[:10], mbq=_num(r.get("mbq")), st_0001=_num(r.get("st0001")),
                  gap_before=_num(r.get("gap_before")), reason=str(r.get("why") or "")[:120])
             for r in j.get("rows", [])]
    return dict(pick_no=j["pick_no"], werks=j["store"], pick_date=w.strftime("%Y%m%d"), pick_time=w.strftime("%H%M%S"),
                run_of_day=f"{int(j.get('run_of_day') or 0):02d}", msa_lgtyp=j["msa"] if j.get("has_msa") else "",
                hu_cnt=int(s.get("hus") or 0), line_cnt=len(items), art_cnt=int(s.get("articles") or 0),
                v01_qty=_num(s.get("pcs")), to_0001=_num(s.get("to_0001")), to_msa=_num(s.get("to_msa")),
                portal_user=str(j.get("user") or "")[:40], portal_id=j["id"][:40], sent_by=str(by)[:40], items=items)


def send_sap(jid, by, test=False) -> dict:
    """Send one saved picklist to SAP (button). Result kept per SAP system on the run + register."""
    j = get(jid)
    if not j or j.get("state") != "done" or j.get("error") or not j.get("pick_no"):
        return dict(ok=False, message="Only a finished picklist with a picklist number can be sent")
    c = sap_cfg()
    env = c["env"]
    prev = (j.get("sap") or {}).get(env) or {}
    if prev.get("status") in ("S", "D") and not test:
        return dict(ok=True, already=True, sap=prev, message=f"{j['pick_no']} is already in SAP {env.upper()}")
    if jid in _SAP_BUSY:
        return dict(ok=False, message="Already sending this picklist - wait a moment")
    _SAP_BUSY.add(jid)
    try:
        cfg = sap_push.load_config(with_secrets=True)
        cfg.update(env=env, fm=c["fm"], mode="rfc_proxy")
        t0 = time.time()
        try:
            out = sap_push._call(cfg, sap_payload(j, by), test)
        except Exception as e:
            traceback.print_exc()
            out = dict(ok="", status="E", msg=f"{type(e).__name__}: {e}"[:300])
        res = dict(status=out.get("status") or "E", msg=str(out.get("msg") or "")[:300], lines=out.get("lines"),
                   env=env, test=bool(test), by=by, at=dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S"),
                   secs=round(time.time() - t0, 1))
        res["text"] = SAP_TEXT.get(res["status"], res["status"])
        if not test:
            with _IDX_LOCK:
                j.setdefault("sap", {})[env] = res
                p = os.path.join(OUT, os.path.dirname(j["file"]), f"V01PICK_{jid}.json")
                with open(p, "w", encoding="utf-8") as fh:
                    json.dump(j, fh, default=str)
                for r in _register():
                    if r["id"] == jid:
                        r.setdefault("sap", {})[env] = {k: res[k] for k in ("status", "text", "msg", "env", "by", "at")}
                _reg_save()
            if jid in JOBS:
                JOBS[jid]["sap"] = j["sap"]
        return dict(ok=res["status"] in ("S", "D", "T"), sap=res, message=f"{res['text']}: {res['msg']}")
    finally:
        _SAP_BUSY.discard(jid)


def get(jid):
    j = JOBS.get(jid)
    if j:
        return j
    for root, _, files in os.walk(OUT):
        if f"V01PICK_{jid}.json" in files:
            return json.load(open(os.path.join(root, f"V01PICK_{jid}.json"), encoding="utf-8"))
    return None


def recent(store="", dfrom="", dto="", tfrom="", tto="", q="", limit=500):
    """Picklist register, newest first: running / failed runs of this session + every saved run, filtered."""
    store, q = (store or "").strip().upper(), (q or "").strip().upper()
    with _IDX_LOCK:
        rows = list(_register())
    seen = {r["id"] for r in rows}
    for j in list(JOBS.values()):
        if j["id"] not in seen:
            w = dt.datetime.strptime(j["started"], "%d-%m-%Y %H:%M:%S")
            rows.append(dict(id=j["id"], pick_no="", run_of_day=None, store=j["store"], date=w.strftime("%Y-%m-%d"),
                             time=w.strftime("%H:%M:%S"), started=j["started"], finished=j.get("finished", ""),
                             user=j.get("user", ""), has_msa=j.get("has_msa"), state=j["state"], error=j.get("error", ""),
                             summary=j.get("summary", {})))
    out = [r for r in rows
           if (not store or r["store"] == store) and (not dfrom or r["date"] >= dfrom) and (not dto or r["date"] <= dto)
           and (not tfrom or r["time"][:5] >= tfrom) and (not tto or r["time"][:5] <= tto)
           and (not q or q in (r.get("pick_no") or "").upper() or q in (r.get("user") or "").upper())]
    out.sort(key=lambda r: (r["date"], r["time"]), reverse=True)
    return out[:limit]
