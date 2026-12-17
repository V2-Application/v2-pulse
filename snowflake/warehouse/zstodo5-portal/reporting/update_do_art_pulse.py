"""User 12-11: DO dashboard 35618bfb - DO date/time (LIKP ERDAT/ERZET) on DO list + new tab 'DO list (article wise)'.
Dataset wm_zstodo5_do -> PULSE.V_WM_ZSTODO5_DO_BI (DO rows + article rows, column ROW_TYPE); every existing page gets
filter ROW_TYPE = DO, the new tab ROW_TYPE = ARTICLE. Edits the LIVE dataset / dashboard in place (keeps lastref tiles).
New master wm-zstodo5-do-art (full Excel export) + folder link. Run with env PE / PP. Re-runnable."""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import register_stodo_pulse as R   # noqa: E402  (logs in to Pulse on import of pulse)
pulse = R.pulse

DS, DID = R.DS_DO, json.load(open(os.path.join(HERE, "pulse_dash_ids.json")))["do"]
SRC_BI = "V2RETAIL.PULSE.V_WM_ZSTODO5_DO_BI"
MST_ART, SRC_ART = "wm-zstodo5-do-art", "V2RETAIL.PULSE.V_WM_ZSTODO5_DO_ART"
NOTE_ART = ("ZSTODO5 portal DO list article-wise: per portal DO x article, picklist qty (portal) vs SAP DO qty (live LIPS), "
            "SAP DO created date / time (LIKP), PGI status, hierarchy. Refreshes after every PRD post.")

NEW_DIMS = [R.D("ROW_TYPE", "row_type", "Row type"), R.D("DO_DAY", "do_day", "DO created date"),
            R.D("DO_TIME", "do_time", "DO created time"),
            R.D("ARTICLE", "article", "Article", "Article"), R.D("ARTICLE_DESC", "article_desc", "Article desc", "Article"),
            R.D("GEN_ART", "gen_art", "Gen article", "Article"), R.D("COLOR", "color", "Colour", "Article"),
            R.D("SIZE", "size", "Size", "Article"), R.D("SEG", "seg", "Segment", "Article"), R.D("DIV", "div", "Division", "Article"),
            R.D("SUB_DIV", "sub_div", "Sub division", "Article"), R.D("MAJ_CAT", "maj_cat", "Major category", "Article"),
            R.D("PICK_BINS", "pick_bins", "Pick bins", "Article"), R.D("ART_STATUS", "art_status", "Article status", "Article"),
            R.D("REDUCTION_REASON", "reduction_reason", "Reduction reason", "Article")]
NEW_MEAS = [R.M("art_n", "Article lines", "count", "ARTICLE"), R.M("art_plan", "Picklist qty (article)", "sum", "ART_PLAN_QTY"),
            R.M("art_do", "SAP DO qty (article)", "sum", "ART_DO_QTY"), R.M("art_diff", "Diff qty (DO - picklist)", "sum", "ART_DIFF_QTY"),
            R.M("art_dos", "DOs", "count_distinct", "PORTAL_DO"), R.M("art_cnt", "Articles", "count_distinct", "ARTICLE"),
            R.M("alloc_qty", "Allocation qty (Excel)", "sum", "ALLOC_QTY"),
            R.M("alloc_gap", "Allocation - SAP DO qty", "sum", "ALLOC_GAP_QTY"),
            R.M("rsn_ns", "Less: no stock in pick bins", "sum", "RSN_NO_STOCK"),
            R.M("rsn_np", "Less: below min DO size / pack", "sum", "RSN_BELOW_MIN"),
            R.M("rsn_sf", "Less: SAP failed (bin short)", "sum", "RSN_SAP_FAILED"),
            R.M("rsn_dl", "Less: DO deleted in SAP", "sum", "RSN_DO_DELETED")]
DO_FILTER = {"dim": "row_type", "op": "in", "values": ["DO"]}
ART_FILTER = {"dim": "row_type", "op": "in", "values": ["ARTICLE"]}


def upd_dataset():
    ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
    for k in ("reports", "updated_at"):
        ds.pop(k, None)
    ds["source_object"] = SRC_BI
    have = {d["key"] for d in ds["dimensions"]}
    ds["dimensions"] += [d for d in NEW_DIMS if d["key"] not in have]
    have = {m["key"] for m in ds["measures"]}
    ds["measures"] += [m for m in NEW_MEAS if m["key"] not in have]
    for m in ds["measures"]:                       # user 12-11: picklist qty = PORTAL DO QTY, shown after Portal DOs
        if m["key"] == "plan_qty":
            m["label"] = "Portal DO qty"
        if m["key"] == "art_plan":
            m["label"] = "Portal DO qty (article)"
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def upd_dash():
    rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")
    rep = rep.get("data") or rep
    json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID}_noart.json"), "w"), indent=1)
    pages = [p for p in rep["definition"]["pages"] if p["id"] not in ("p8", "p9")]
    for p in pages:
        p["filters"] = [f for f in p.get("filters", []) if f["dim"] != "row_type"] + [DO_FILTER]
        for v in p["visuals"]:
            if v["id"] in ("det", "gl") and "do_day" not in v["dims"]:
                i = v["dims"].index("sap_do") + 1
                v["dims"][i:i] = ["do_day", "do_time"]
    # Portal DO qty right after Portal DOs in every visual that shows Portal DOs
    for p in pages:
        for v in p["visuals"]:
            ms = v["measures"]
            if "dos" in ms and v["type"] != "kpi":
                had_do = "do_qty" in ms
                for m_ in ("alloc_qty", "plan_qty", "do_qty", "alloc_gap"):
                    if m_ in ms:
                        ms.remove(m_)
                add = ["alloc_qty", "plan_qty"] + (["do_qty"] if had_do or v["id"] in ("one", "st", "det") else [])
                i = ms.index("dos") + 1
                ms[i:i] = add[:20 - len(ms)]
                if "alloc_gap" not in ms and len(ms) < 20 and v["id"] in ("day", "bat", "st", "det"):
                    ms.insert(i + len(add), "alloc_gap")
    # Summary KPI rows: [Portal DOs, Portal DO qty, DOs created, DOs failed, Last refreshed] / [SAP DO qty, PGI done, PGI pending]
    p1 = next(p for p in pages if p["id"] == "p1")
    kp = {v["id"]: v for v in p1["visuals"] if v["type"] == "kpi" or v["id"].startswith("lastref")}
    if "ka" not in kp:
        top = max(v["y"] + v["h"] for v in kp.values())
        rest = [v for v in p1["visuals"] if v["id"] not in kp]
        h = kp["k1"]["h"]
        for vid, title, m_ in (("ka", "Allocation qty (Excel)", "alloc_qty"), ("kq", "Portal DO qty", "plan_qty")):
            kp[vid] = R.K(vid, 0, 2, title, m_)
            kp[vid]["h"] = h
        kp["k4"]["title"] = "SAP DO qty"
        lay = [("k1", 0, 0, 2), ("ka", 0, 2, 2), ("kq", 0, 4, 2), ("k4", 0, 6, 2),
               ("k2", h, 0, 3), ("k3", h, 3, 3), ("k5", h, 6, 3), ("k6", h, 9, 3)]
        for vid, y, x, w in lay:
            kp[vid].update(x=x, y=y, w=w)
        for v in kp.values():
            if v["id"].startswith("lastref"):
                v.update(x=10, y=0, w=2)
        shift = 2 * h - top
        for v in rest:
            v["y"] += shift
        order = ["k1", "ka", "kq", "k4"] + [k_ for k_ in kp if k_.startswith("lastref")] + ["k2", "k3", "k5", "k6"]
        p1["visuals"] = [kp[k_] for k_ in order if k_ in kp] + rest
    p3 = next(p for p in pages if p["id"] == "p3")
    sl = [s for s in p3["slicers"] if s["dim"] != "status"] + [{"dim": "art_status"}, {"dim": "maj_cat"}, {"dim": "article"}]
    lastref = [copy.deepcopy(v) for v in p3["visuals"] if v["id"].startswith("lastref")]
    for v in lastref:
        v["id"] = "lastref_p8"
    y0, kh = 0, 3                                       # KPI row with the Last refreshed tile at its right end
    k = [R.K("a1", 0, 2, "DOs", "art_dos", y0), R.K("a2", 2, 2, "Articles", "art_cnt", y0),
         R.K("a3", 4, 2, "Allocation qty (Excel)", "alloc_qty", y0), R.K("a4", 6, 2, "Portal DO qty", "art_plan", y0),
         R.K("a5", 8, 2 if lastref else 4, "SAP DO qty", "art_do", y0)]
    for x in k:
        x["h"] = kh
    for v in lastref:
        v.update(x=10, y=y0, w=2, h=kh)
    vis = k + lastref + [
        R.T("as", "Article status", ["art_status"], ["art_n", "alloc_qty", "art_plan", "art_do", "art_diff", "alloc_gap"], y0 + kh, 4, "art_n"),
        R.T("al", "DO list - article wise", ["post_day", "batch", "dc", "hub", "store", "portal_do", "sap_do", "do_day",
                                              "do_time", "pgi_status", "article", "article_desc", "maj_cat", "pick_bins",
                                              "art_status"], ["alloc_qty", "art_plan", "art_do", "art_diff", "alloc_gap"], y0 + kh + 4, 14,
            "art_plan", 5000)]
    page = {"id": "p8", "name": "DO list (article wise)", "slicers": sl, "visuals": vis, "filters": [ART_FILTER]}
    i = [p["id"] for p in pages].index("p3") + 1
    pages.insert(i, page)
    # user 12-11: reasons Excel allocation -> portal DO -> SAP DO (article rows: alloc - reasons = SAP DO qty exactly)
    rm = ["alloc_qty", "rsn_ns", "rsn_np", "rsn_sf", "rsn_dl", "art_do"]
    lr9 = [copy.deepcopy(v) for v in lastref]
    for v in lr9:
        v.update(id="lastref_p9", x=0, y=kh, w=2, h=kh)
    k9 = [R.K("r1", 0, 2, "Allocation qty (Excel)", "alloc_qty"), R.K("r2", 2, 2, "Less: no stock in pick bins", "rsn_ns"),
          R.K("r3", 4, 2, "Less: below min DO / pack", "rsn_np"), R.K("r4", 6, 2, "Less: SAP failed (bin short)", "rsn_sf"),
          R.K("r5", 8, 2, "Less: DO deleted in SAP", "rsn_dl"), R.K("r6", 10, 2, "SAP DO qty", "art_do")]
    vis9 = k9 + lr9 + [
        R.T("rr", "Reduction reason (allocation -> SAP DO)", ["reduction_reason"], ["art_n", "alloc_qty", "alloc_gap"],
            kh, 5, "alloc_gap", 100, x=2 if lr9 else 0, w=10 if lr9 else 12),
        R.T("rd", "Day / batch-wise: Excel allocation -> SAP DO", ["post_day", "batch", "dc"], rm, kh + 5, 6, "post_day"),
        R.T("rs", "Store-wise: Excel allocation -> SAP DO", ["dc", "hub", "store"], rm, kh + 11, 8, "alloc_qty"),
        R.T("rl", "Article lines - allocation vs portal DO vs SAP DO with reason", ["post_day", "batch", "dc", "store",
            "portal_do", "status", "article", "article_desc", "maj_cat", "reduction_reason"],
            ["alloc_qty", "art_plan", "art_do", "rsn_ns", "rsn_np", "rsn_sf", "rsn_dl"], kh + 19, 14, "rsn_np", 5000)]
    pages.insert(i + 1, {"id": "p9", "name": "Qty reasons (Excel > Portal DO > SAP DO)",
                         "slicers": sl[:-3] + [{"dim": "reduction_reason"}, {"dim": "status"}], "visuals": vis9,
                         "filters": [ART_FILTER]})
    rep["definition"]["pages"] = pages
    body = {k_: rep[k_] for k_ in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description",
                                   "definition") if k_ in rep}
    print(str(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))[:300])


if __name__ == "__main__":
    upd_dataset()
    upd_dash()
    R.master(R.MST_DO, "ZSTODO5 - STO / DO / TO list (Excel export)", R.SRC_DO, R.NOTE_DO, "POST_DAY")   # re-profile: DO_DAY/DO_TIME
    R.master(MST_ART, "ZSTODO5 - DO list article wise (Excel export)", SRC_ART, NOTE_ART, "POST_DAY")
    R.folder([("WM_ZSTODO5_DO_ART_LIST", "ZSTODO5 - DO list article wise (Excel export)",
               f"{pulse.B}/masters/view/{MST_ART}?sort=POST_DAY&dir=desc", NOTE_ART)])
    R.test(DID, DS)
    print("DASHBOARD", f"{pulse.B}/reports/dynamic/{DID}")
