"""Register AUDIT COCKPIT on V2Pulse (Reports > tree=dept:AUDIT, folder cd284f3d-3179-49f0-ab9a-de98f72562f5).
Layout of Desktop INV-REP INVENOTRY-COCKPIT.xlsb: one line per audit parameter with gap counts TD / L-7D / MTD / YTD
(+ OPEN NOW for snapshot parameters such as in-transit, V01, C article, PRD 0005).
Data: PULSE.V_AUD_COCKPIT_* over GOLD.AUDIT_COCKPIT_GAP (Snowflake task GOLD.TASK_AUDIT_COCKPIT 08:00 / 12:00 / 16:00 IST).
Also adds links to the existing Pulse source reports (CO-Intransit, V01, negative inventory, STORE PRD-0005 ...).
Run with env PE (emp code) / PP (V2 Parivar password)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:AUDIT"
FOLDER_ID = "cd284f3d-3179-49f0-ab9a-de98f72562f5"
DS = "aud_cockpit"
NOTE = ("AUDIT COCKPIT: one line per audit parameter (in-transit up / down journey legs, V01, C article 0006+0017, negative, "
        "banking, cashier short, 0003 short, PRD 0005, scrap sale ...) with gap count TD / L-7D / MTD / YTD and OPEN NOW for "
        "stock-type parameters. TD = latest data date of the source, YTD = from 1 April. LOCATIONS parameters count each "
        "location once per window, HU / CASES parameters count items. Thresholds in GOLD.AUDIT_COCKPIT_PARAM. "
        "Refreshed 08:00 / 12:00 / 16:00 IST.")
TAGS = ["audit", "cockpit", "inventory", "intransit", "v01", "negative", "banking", "cashier", "prd"]
MASTERS = [
    ("aud-cockpit-summary", "AUDIT COCKPIT - Parameter summary", "V2RETAIL.PULSE.V_AUD_COCKPIT_SUMMARY", "YTD",
     "One line per audit parameter: OPEN NOW, TD, L-7D, MTD, YTD gap count and value, data date, status, source."),
    ("aud-cockpit-location", "AUDIT COCKPIT - Location wise", "V2RETAIL.PULSE.V_AUD_COCKPIT_LOCATION", "YTD_ITEMS",
     "Parameter x location (zone / region / cluster): open, TD, L-7D, MTD, YTD gap items, YTD gap days, value, last gap date."),
    ("aud-cockpit-detail", "AUDIT COCKPIT - Gap detail", "V2RETAIL.PULSE.V_AUD_COCKPIT_DETAIL", "GAP_DATE",
     "Every gap item: parameter, location, reference (HU / cashier / GR date), base date, gap date, aging, qty, value, window flags."),
]
# Existing Pulse dashboards that are the source of a cockpit line (other departments)
SOURCE_LINKS = [
    ("AUD_SRC_CO_INTRANSIT", "Source - CO-Intransit Report (lines 1-6)", "/reports/dynamic/42b4a254-a6d3-4795-8470-bf7fda87cebf"),
    ("AUD_SRC_V01_PENDING", "Source - V01 pending (line 7)", "/reports/dynamic/503dd411-e366-4c33-8190-5b4502eb216b"),
    ("AUD_SRC_C_ARTICLE", "Source - C-ARTICLE REPORT master (line 8)", "/masters/view/co-c-article-plant"),
    ("AUD_SRC_NEG_INV", "Source - Negative inventory report (line 9)", "/reports/dynamic/cd82b16b-deb5-4ebf-bd46-e3937bd07baf"),
    ("AUD_SRC_STORE_PRD_0005", "Source - STORE PRD-0005 (line 15)", "/reports/dynamic/746b5d32-45a9-4f47-814b-cefd1d633fd7"),
]
# Source views of other teams' dashboards (banking, cashier, 0003) - found by dataset source_object
SOURCE_VIEWS = {"V2RETAIL.PULSE.V_BI_BANKSHORT_STORE_WISE": "Banking (line 11)",
                "V2RETAIL.PULSE.V_MIS_CASHIER_CASH": "Cashier report (line 12)",
                "V2RETAIL.PULSE.V_BI_ST_SYS_STK_0003_PIVOT": "0003 short report (line 13)",
                "V2RETAIL.PULSE.V_BI_ST_SYS_STK_0003": "0003 short report (line 13)",
                "V2RETAIL.PULSE.V_MIS_HEAD_CASHIER": "Head cashier / scrap sale (line 17)",
                "V2RETAIL.PULSE.V_BI_SIS_DETAILS": "SIS income (line 23)"}


def masters():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort, desc in MASTERS:
        body = {"code": code, "name": name, "description": desc + " " + NOTE, "source_object": src,
                "layer": "central", "owner_dept": None, "steward_name": "Anupam Singh",
                "sensitivity": "internal", "status": "live", "tags": TAGS,
                "refresh_note": NOTE, "scope_column": None, "audience_roles": [], "cache_seconds": 900,
                "default_sort": None}
        if code not in existing:
            print(pulse.call("POST", "/api/v1/admin/masters", body))
        print(pulse.call("POST", f"/api/v1/admin/masters/{code}/profile"))
        full = pulse.call("GET", f"/api/v1/masters/{code}")
        body["columns"] = full["data"]["columns"]
        body["default_sort"] = sort
        print(pulse.call("PUT", f"/api/v1/admin/masters/{code}", body))


def D(col, key, label, group, typ="text"):
    return {"col": col, "key": key, "type": typ, "group": group, "label": label}


def M(key, label, agg, col, fmt="num"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}


def dataset():
    dims = [D("PARAMETER_LINE", "param_line", "Parameter", "Parameter"), D("PARAMETER", "parameter", "Parameter group", "Parameter"),
            D("JOURNEY", "journey", "Journey", "Parameter"), D("SUB_PARAMETER", "sub_param", "Sub parameter", "Parameter"),
            D("GAP_DEFINITION", "gap_def", "Gap", "Parameter"), D("METRIC", "metric", "Counted as", "Parameter"),
            D("STATUS", "status", "Status", "Parameter"), D("SOURCE_REPORT", "source", "Source", "Parameter"),
            D("DATA_DATE_TXT", "data_date", "Data date", "Parameter"),
            D("ZONE", "zone", "Zone", "Location"), D("REGION", "region", "Region", "Location"),
            D("CLUSTER", "cluster", "Cluster", "Location"), D("LOCATION", "loc_code", "Location code", "Location"),
            D("LOCATION_DISP", "location", "Location", "Location"),
            D("REF_NO", "ref_no", "Reference", "Gap"), D("REF_INFO", "ref_info", "Reference info", "Gap"),
            D("GAP_DATE_TXT", "gap_date_txt", "Gap date", "Gap"), D("GAP_DATE", "gap_month", "Gap month", "Gap", "date"),
            D("AGING_DAYS", "aging", "Aging days", "Gap")]
    dims[-2]["grain"] = "month"
    meas = [M("open_u", "OPEN NOW", "sum", "OPEN_U"), M("td_u", "TD", "sum", "TD_U"), M("l7d_u", "L-7D", "sum", "L7D_U"),
            M("mtd_u", "MTD", "sum", "MTD_U"), M("ytd_u", "YTD", "sum", "YTD_U"),
            M("open_v", "OPEN value", "sum", "OPEN_VALUE", "inr"), M("td_v", "TD value", "sum", "TD_VALUE", "inr"),
            M("l7d_v", "L-7D value", "sum", "L7D_VALUE", "inr"), M("mtd_v", "MTD value", "sum", "MTD_VALUE", "inr"),
            M("ytd_v", "YTD value", "sum", "YTD_VALUE", "inr"),
            M("items", "Gap items", "sum", "GAP_CNT"), M("qty", "Qty", "sum", "QTY"), M("value", "Value", "sum", "VALUE", "inr"),
            M("locs", "Locations", "count_distinct", "LOCATION"), M("gap_days", "Gap days", "count_distinct", "GAP_DATE"),
            M("max_age", "Max aging days", "max", "AGING_DAYS"),
            M("k_it", "In-transit overaged HU (open)", "sum", "K_IT_OPEN_HU"), M("k_cash", "Cashier short cases MTD", "sum", "K_CASH_SHORT_MTD"),
            M("k_bank", "Banking short stores TD", "sum", "K_BANK_SHORT_TD"), M("k_prd", "PRD 0005 overaged HU (open)", "sum", "K_PRD_OPEN_HU"),
            dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": "AUDIT COCKPIT", "description": NOTE[:500],
          "source_object": "V2RETAIL.PULSE.V_AUD_COCKPIT_DETAIL", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


WIN = ["open_u", "td_u", "l7d_u", "mtd_u", "ytd_u"]
VAL = ["open_v", "td_v", "l7d_v", "mtd_v", "ytd_v"]
BY_PARAM = ("param_line", "asc")


def dashboard():
    SL = [{"dim": d} for d in ("zone", "region", "cluster", "loc_code", "parameter", "sub_param", "status")]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=BY_PARAM, typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    def kpis(p):
        ks = [("In-transit overaged HU (open)", "k_it"), ("Cashier short cases MTD", "k_cash"),
              ("Banking short stores TD", "k_bank"), ("PRD 0005 overaged HU (open)", "k_prd")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
                for i, (t, m) in enumerate(ks)]

    p1 = kpis("c") + [
        T("c1", "AUDIT COCKPIT - gap count (TD = latest data date, YTD from 1 April)",
          ["param_line", "gap_def", "metric", "data_date", "status"], WIN, 0, 2, 12, 12, 100),
        T("c2", "AUDIT COCKPIT - gap value (Rs)", ["param_line", "gap_def"], VAL, 0, 14, 12, 10, 100)]
    p2 = [
        T("z1", "Zone wise", ["param_line", "zone"], WIN, 0, 0, 12, 12, 1000),
        T("z2", "Region wise", ["param_line", "zone", "region"], WIN, 0, 12, 12, 12, 2000),
        T("z3", "Month wise trend (gap date)", ["param_line", "gap_month"], ["items", "locs", "value"], 0, 24, 12, 10, 2000)]
    p3 = [
        T("l1", "Location wise (top 5000, full list in master export)",
          ["param_line", "zone", "region", "cluster", "location"], WIN + ["gap_days", "value"], 0, 0, 12, 16, 5000,
          ("ytd_u", "desc"))]
    p4 = [
        T("d1", "Gap detail (top 5000, full list in master aud-cockpit-detail export)",
          ["param_line", "location", "zone", "ref_no", "ref_info", "gap_date_txt", "aging"], ["items", "qty", "value"],
          0, 0, 12, 16, 5000, ("aging", "desc"))]
    pages = [{"id": "p1", "name": "Cockpit", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "Zone / Region", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "Location wise", "slicers": SL, "visuals": p3},
             {"id": "p4", "name": "Gap detail", "slicers": SL, "visuals": p4}]
    for p in pages:
        compact_page(p)
    rep = {"name": "AUDIT COCKPIT", "category": "Audit", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": "Audit cockpit: one line per audit parameter (in-transit, V01, C article, negative, banking, cashier, 0003, PRD 0005, scrap ...) with TD / L-7D / MTD / YTD gap count and value.",
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_audit_cockpit_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep)
        return did, rep
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    did = (r.get("data") or r)["id"]
    json.dump({"id": did}, open(f, "w"))
    return did, rep


def other_team_links():
    """Dashboards in Pulse built on the banking / cashier / 0003 / SIS views (other departments)."""
    out = []
    try:
        dss = pulse.call("GET", "/api/v1/admin/bi/datasets")
        dss = dss.get("data", dss) if isinstance(dss, dict) else dss
        for d in dss:
            lbl = SOURCE_VIEWS.get((d.get("source_object") or "").upper())
            if not lbl:
                continue
            for r in d.get("reports") or []:
                rid = r.get("id") if isinstance(r, dict) else r
                if rid:
                    out.append((f"AUD_SRC_{d['code'].upper()}"[:60], f"Source - {lbl}: {r.get('name', d['name']) if isinstance(r, dict) else d['name']}",
                                f"/reports/dynamic/{rid}"))
    except Exception as e:  # discovery is best effort
        print("other-team discovery skipped:", e)
    return out


def folder(dash_id):
    links = [("AUD_COCKPIT_DASHBOARD", "AUDIT COCKPIT - Dashboard", f"/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"/masters/view/{c}?sort={s}&dir=desc") for c, n, _, s, _ in MASTERS]
    links += SOURCE_LINKS + other_team_links()
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == FOLDER_ID}
    for code, name, path in links:
        body = {"code": code, "name": name, "description": NOTE[:500], "layer": "central", "owner_dept": None,
                "kind": "link", "url": pulse.B + path, "status": "live", "audience_roles": [], "tags": TAGS}
        r = pulse.s.post(pulse.B + "/api/v1/admin/reports", json=body)
        if r.status_code == 409:
            r = pulse.s.put(pulse.B + f"/api/v1/admin/reports/{code}", json=body)
        print("report", code, r.status_code)
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{FOLDER_ID}/items", {"kind": "report", "report_code": code}))


def test(dash_id, rep):
    ok = bad = 0
    fixed = False
    for p in rep["definition"]["pages"]:
        for v in p["visuals"]:
            body = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100)}
            if v.get("sort"):
                body["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
            if r.status_code != 200 and v.get("sort", {}).get("by") in v["dims"]:
                v.pop("sort"); body.pop("sort"); fixed = True   # dim sort not supported -> default order
                r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
            ok += r.status_code == 200; bad += r.status_code != 200
            if r.status_code != 200:
                print("FAIL", p["name"], v["id"], r.text[:300])
    if fixed:
        print("dim sort removed, re-saving dashboard", pulse.s.put(pulse.B + f"/api/v1/bi/reports/{dash_id}", json=rep).status_code)
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["param_line"], "measures": WIN, "limit": 40})
    print("cockpit:", r.text[:3000])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=3")
        print("master", c, r.status_code, r.text[:150])
    print("DASHBOARD", f"{pulse.B}/reports/dynamic/{dash_id}")


if __name__ == "__main__":
    masters()
    dataset()
    d, rep = dashboard()
    folder(d)
    test(d, rep)
