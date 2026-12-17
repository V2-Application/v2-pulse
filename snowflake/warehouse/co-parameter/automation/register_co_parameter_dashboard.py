"""CO PARAMETER REPORT dashboard on V2Pulse (tree=central, folder CO PARAMETER REPORT): BI dataset co_parameter on
PULSE.V_BI_CO_PARAMETER and a 4-tab dashboard in the style of the MR-ST-TTL-SCM dashboard (KPI tiles on top, charts,
tables; product hierarchy slicers on every tab). Ratio measures (STR, PSF, GM %) are sum(num) / sum(den), so they
are exact for any filter. c_* measures are the CO (whole company) line only, used for KPI tiles and hierarchy tables
(every other visual has the report line as a dimension, so lines are never added together).
Run with env PE (emp code) / PP (V2 Parivar password, never stored)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\RDC INVENTORY VERTICAL\automation")
import pulse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DS = "co_parameter"
TREE = "central"
FOLDER = "CO PARAMETER REPORT"
NAME = "CO PARAMETER REPORT - Dashboard"
NOTE = ("CO major parameter summary from Snowflake: STR, GP / sale PSF, sale, GM and stock per report line (CO, APP, GM, "
        "division, season, H-V band, TY/LY, range segment, aging slab) for any segment, division, sub division or major "
        "category. Values rupees lakh, quantities thousands, PSF rupees per sqft per day. Latest closed day.")

# additive measures: (key, label, column, format)
# short column headings (Pulse table headers do not wrap, so the label length sets the column width)
SUMS = [("td_sale", "TD SALE", "TD_SALE", "inr"), ("mtd_sale", "MTD SALE", "MTD_SALE", "inr"),
        ("pd_mtd_sale", "PD SALE", "MTD_SALE_PD", "inr"),
        ("l7d_sale_pd", "L7D AVG", "L7D_SALE_PD", "inr"), ("l30d_sale_pd", "L30D AVG", "L30D_SALE_PD", "inr"),
        ("td_gm", "TD GM", "TD_GM", "inr"), ("mtd_gm", "MTD GM", "MTD_GM", "inr"),
        ("mtd_gm_pd", "PD GM", "MTD_GM_PD", "inr"), ("td_cogs", "TD COGS", "TD_COGS", "inr"),
        ("mtd_cogs_pd", "PD COGS", "MTD_COGS_PD", "inr"),
        ("td_sale_q", "TD QTY", "TD_SALE_Q", "num"), ("mtd_sale_q", "MTD QTY", "MTD_SALE_Q", "num"),
        ("stk1_v", "0001 V", "STK1_V", "inr"), ("stk1_q", "0001 Q", "STK1_Q", "num"),
        ("stk6_v", "0006 V", "STK6_V", "inr"), ("stk6_q", "0006 Q", "STK6_Q", "num"),
        ("stk16_v", "0001+6 V", "STK16_V", "inr"),
        ("co_stk_v", "CO STK V", "CO_STK_V", "inr"), ("co_stk_q", "CO STK Q", "CO_STK_Q", "num"),
        ("area", "AREA SFT", "AREA", "num"),
        ("ly_td_sale", "LY TD SALE", "LY_TD_SALE", "inr"), ("ly_mtd_sale", "LY MTD SALE", "LY_MTD_SALE", "inr")]
# ratio measures: (key, label, numerator key, denominator key, format)
RATIOS = [("str_td", "STR TD", "stk16_v", "td_cogs", "num"), ("str_mtd", "STR MTD", "stk16_v", "mtd_cogs_pd", "num"),
          ("gp_psf_td", "GP TD", "td_gm", "area", "num"), ("gp_psf_mtd", "GP MTD", "mtd_gm_pd", "area", "num"),
          ("sale_psf_td", "PSF TD", "td_sale", "area", "num"),
          ("sale_psf_mtd", "PSF MTD", "pd_mtd_sale", "area", "num"),
          ("sale_psf_l7d", "PSF L7D", "l7d_sale_pd", "area", "num"),
          ("sale_psf_l30d", "PSF L30D", "l30d_sale_pd", "area", "num"),
          ("gm_pct_td", "GM% TD", "td_gm", "td_sale", "pct"), ("gm_pct_mtd", "GM% MTD", "mtd_gm", "mtd_sale", "pct")]
# growth vs last year (Pulse agg "growth" = num / den - 1)
GROWTH = [("td_growth", "GR% TD", "td_sale", "ly_td_sale"), ("mtd_growth", "GR% MTD", "mtd_sale", "ly_mtd_sale")]


def M(key, label, agg, col, fmt="num", **kw):
    m = {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}
    m.update(kw)
    return m


def measures():
    out = []
    for pre, cpre, lab in (("", "", ""), ("c_", "C_", "CO ")):
        out += [M(pre + k, lab + l, "sum", cpre + c, f) for k, l, c, f in SUMS]
        out += [M(pre + k, lab + l, "ratio", None, f, num=pre + n, den=pre + d) for k, l, n, d, f in RATIOS]
        out += [M(pre + k, lab + l, "growth", None, "pct", num=pre + n, den=pre + d) for k, l, n, d in GROWTH]
    out.append({"key": "refreshed_at", "label": "Last refreshed", "agg": "max", "col": "LAST_REFRESHED",
                "format": "num", "time_agg": "last"})
    return out


def D(col, key, label, group):
    return {"col": col, "key": key, "type": "text", "group": group, "label": label}


def dataset():
    dims = [D("SN_TXT", "sn", "SN.", "Line"), D("PARTICULAR", "particular", "PARTICULAR", "Line"),
            D("LINE", "line", "SN. PARTICULAR", "Line"),
            D("SEG", "seg", "SEG", "Hierarchy"), D("DIV", "div", "DIV", "Hierarchy"),
            D("SUB_DIV", "sub_div", "SUB DIV", "Hierarchy"), D("MAJ_CAT", "maj_cat", "MAJ CAT", "Hierarchy"),
            D("REPORT_DATE", "report_date", "Report date", "Time")]
    ds = {"code": DS, "name": "CO PARAMETER REPORT", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_BI_CO_PARAMETER", "dimensions": dims, "measures": measures(),
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    r = pulse.s.put(f"{pulse.B}/api/v1/admin/bi/datasets/{DS}", json=ds)
    print("PUT dataset", r.status_code, r.text[:300])
    r.raise_for_status()


def V(id, typ, title, dims, meas, x, y, w, h, limit=100, sort=None):
    v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
         "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    return v


def kpis(p, line=False):
    # figures on top of every tab, like the SCM dashboard; last tile = refresh time. CO line by default; line=True
    # (tab with a single, required PARTICULAR filter) shows the picked PARTICULAR instead
    pre, lab = ("", "") if line else ("c_", "CO ")
    # user 17-10: LY columns / tiles removed from the dashboard (LY stays in the dataset and the report master)
    ks = [(lab + "TD sale", pre + "td_sale"), (lab + "MTD sale", pre + "mtd_sale"),
          (lab + "GM % MTD", pre + "gm_pct_mtd"), (lab + "STR TD", pre + "str_td"),
          (lab + "Sale PSF TD", pre + "sale_psf_td")]
    return ([V(f"{p}_k{i}", "kpi", t, [], [m], i * 2, 0, 2, 2) for i, (t, m) in enumerate(ks)] +
            [V(f"lastref_{p}", "table", "Last refreshed", [], ["refreshed_at"], 10, 0, 2, 2, 1)])


# Pulse tables take at most 20 measures (L30D PSF / qty columns stay in the CO PARAMETER REPORT master)
LINE_COLS = ["str_td", "str_mtd", "gp_psf_td", "gp_psf_mtd", "sale_psf_td", "sale_psf_mtd", "sale_psf_l7d",
             "pd_mtd_sale", "td_sale", "mtd_sale", "l7d_sale_pd", "td_sale_q", "stk1_v", "stk1_q", "stk6_v",
             "co_stk_v", "td_gm", "mtd_gm", "gm_pct_td", "gm_pct_mtd"]
CO_COLS = ["c_" + c for c in LINE_COLS]
HIER = [{"dim": d} for d in ("particular", "seg", "div", "sub_div", "maj_cat")]   # PARTICULAR filter first


# cell colours (Pulse definition.colors, good "down": value <= at[0] green, <= at[1] yellow, above red).
# user 17-10: STR TD 0-59 green, 60-89 yellow, 90 and above red
STR_BAND = {"good": "down", "at": [59.999, 89.999]}
COLORS = {"str_td": STR_BAND, "c_str_td": STR_BAND, "str_mtd": STR_BAND, "c_str_mtd": STR_BAND}


def dashboard():
    # Summary: every PARTICULAR line, CO figures on top. The other tabs open with every line and narrow to the
    # PARTICULAR(s) picked in the filter; every visual there keeps PARTICULAR as a row / dimension, so lines are never
    # added together (a required filter would leave the tab empty - Pulse has no default for text filters).
    sel = [{"dim": "particular"}] + HIER[1:]
    top = ["td_sale", "mtd_sale", "pd_mtd_sale", "gm_pct_mtd", "str_td", "str_mtd", "sale_psf_td", "gp_psf_td",
           "stk1_v", "co_stk_v"]
    p1 = kpis("s") + [
        V("s_c1", "column", "TD sale by PARTICULAR", ["line"], ["td_sale"], 0, 2, 6, 6, 60, ("line", "asc")),
        V("s_c2", "bar", "Sale PSF TD by PARTICULAR", ["line"], ["sale_psf_td"], 6, 2, 6, 6, 60, ("line", "asc")),
        V("s_t1", "table", "CO PARAMETER SUMMARY", ["sn", "particular"], LINE_COLS, 0, 8, 12, 12, 100,
          ("sn", "asc"))]
    # user 17-10: key-figures table only on this tab; PARTICULAR x major category is its own tab (p3)
    p2 = [
        V("h_t0", "table", "Selected PARTICULAR - key figures", ["sn", "particular"], top, 0, 0, 12, 12, 100,
          ("sn", "asc"))]
    p3 = [
        V("c_t1", "table", "Selected PARTICULAR - major category", ["sn", "particular", "maj_cat"], LINE_COLS,
          0, 0, 12, 16, 5000, ("sn", "asc"))]
    p4 = [
        V("m_t0", "table", "Selected PARTICULAR - key figures", ["sn", "particular"], top, 0, 0, 12, 4, 100,
          ("sn", "asc")),
        V("m_t1", "table", "Lowest sale PSF TD - major category", ["particular", "div", "maj_cat"],
          ["sale_psf_td", "td_sale", "stk1_v", "str_td"], 0, 4, 6, 10, 2000, ("sale_psf_td", "asc")),
        V("m_t2", "table", "Highest STR TD - major category", ["particular", "div", "maj_cat"],
          ["str_td", "td_sale", "stk1_v", "sale_psf_td"], 6, 4, 6, 10, 2000, ("str_td", "desc")),
        V("m_t3", "table", "Major category ranking (full)", ["particular", "div", "sub_div", "maj_cat"], LINE_COLS,
          0, 14, 12, 12, 5000, ("sale_psf_td", "asc"))]
    pages = [{"id": "p1", "name": "Summary (all PARTICULAR)", "slicers": HIER[1:], "visuals": p1},
             {"id": "p2", "name": "PARTICULAR x hierarchy", "slicers": sel, "visuals": p2},
             {"id": "p3", "name": "PARTICULAR x major category", "slicers": sel, "visuals": p3},
             {"id": "p4", "name": "Major category ranking", "slicers": sel, "visuals": p4}]
    rep = {"name": NAME, "category": "Central", "visibility": "library", "status": "published", "dataset": DS,
           "audience_roles": [], "description": "", "definition": {"pages": pages, "filters": [], "colors": COLORS}}
    f = os.path.join(HERE, "pulse_co_parameter_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        r = pulse.s.put(f"{pulse.B}/api/v1/bi/reports/{did}", json=rep)
        print("PUT dashboard", r.status_code, r.text[:300])
        r.raise_for_status()
        return did
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    did = (r.get("data") or r)["id"]
    json.dump({"id": did}, open(f, "w"))
    return did


def folder_link(did):
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    fid = next(f["id"] for f in tree["folders"] if f["name"] == FOLDER)
    code = "CO_PARAMETER_DASHBOARD"
    body = {"code": code, "name": NAME, "description": NOTE, "layer": "central", "owner_dept": None, "kind": "link",
            "url": f"{pulse.B}/reports/dynamic/{did}", "status": "live", "audience_roles": [],
            "tags": ["central", "co", "parameter", "dashboard"]}
    print(pulse.call("POST", "/api/v1/admin/reports", body))
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    if code not in have:
        print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))


def test(did):
    rep = pulse.call("GET", f"/api/v1/bi/reports/{did}")
    ok = bad = 0
    for p in (rep.get("data") or rep)["definition"]["pages"]:
        for v in p["visuals"]:
            body = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100)}
            if v.get("sort"):
                body["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
            ok += r.status_code == 200
            bad += r.status_code != 200
            if r.status_code != 200:
                print("FAIL", p["name"], v["id"], r.text[:300])
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": [], "measures": [
        "c_td_sale", "c_mtd_sale", "c_str_td", "c_sale_psf_td", "c_gm_pct_mtd", "refreshed_at"], "limit": 5})
    print("CO KPIs:", r.text[:600])
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["sn", "particular"], "measures": [
        "td_sale", "str_td", "sale_psf_td"], "limit": 60, "sort": {"by": "sn", "dir": "asc"}})
    print("lines:", r.text[:600])
    print("visuals ok", ok, "fail", bad)


if __name__ == "__main__":
    dataset()
    d = dashboard()
    folder_link(d)
    print("dashboard", f"{pulse.B}/reports/dynamic/{d}")
    test(d)
