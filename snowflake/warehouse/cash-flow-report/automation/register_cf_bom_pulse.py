"""Register CASH FLOW REPORT (Bank of Maharashtra) on V2Pulse (Reports > tree=dept:IT_ADMIN).
TD (yesterday) / MTD / FY receipts and payments with opening and closing balance, bank GL wise, counter-party group
(group GL) wise, counter-party wise, day wise, and line-level BOM detail.
Masters, BI dataset, dashboard (bulk download + last refreshed built in), folder + link reports. Data: PULSE views over
GOLD.CF_BOM_FACT (cf_bom_pulse_views.sql), rebuilt by Snowflake task GOLD.TASK_CF_BOM 06:30 / 10:30 IST.
Run with env PE (emp code) / PP (V2 Parivar password)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
from compact_last_refreshed import MEAS as REFRESHED_MEAS  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:IT_ADMIN"
FOLDER = "CASH FLOW REPORT"
DS = "fin_cf_bom"
NOTE = ("Bank of Maharashtra cash flow from SAP GL (ACDOCA, company 1100) for BOM a/c 60532657601 (GL 2330000171 Main / "
        "172 Outgoing / 173-174 Incoming) and 60530093868 (181/182/183). TD = yesterday, MTD = 1st of month to TD, FY = 1 Apr "
        "to TD. Receipt = debit to the bank GL, payment = credit. Opening / closing = GL balance (FY opening = SAP carry-"
        "forward). Group = the other side of the entry (vendor, customer, salary, statutory, loans, inter-bank...); 99 INTERNAL "
        "= Main <-> Outgoing <-> Incoming clearing of the same account (nets to 0 at account level; 'external' measures leave "
        "it out). Group map editable in GOLD.CF_BOM_GROUP_MAP. Refreshed daily 06:30 / 10:30 IST.")
TAGS = ["finance", "cash flow", "bank", "bank of maharashtra", "bom", "gl", "td", "mtd"]
MASTERS = [
    ("fin-cf-bom-gl", "BOM CASH FLOW - Bank GL wise", "V2RETAIL.PULSE.V_FIN_CF_BOM_GL", "GL_NO",
     "One row per BOM bank GL: TD / MTD / FY opening, receipts, payments, net and closing balance."),
    ("fin-cf-bom-group", "BOM CASH FLOW - Group GL wise", "V2RETAIL.PULSE.V_FIN_CF_BOM_GROUP", "CP_GROUP",
     "Bank account x counter-party group x sub group (vendor account group / counter GL): TD / MTD / FY receipts, payments, net; 00 row = opening / closing."),
    ("fin-cf-bom-counter", "BOM CASH FLOW - Counter-party wise", "V2RETAIL.PULSE.V_FIN_CF_BOM_COUNTER", "MTD_PAYMENTS",
     "Bank account x group x vendor / customer / counter GL: TD / MTD / FY receipts, payments, net, lines."),
    ("fin-cf-bom-day", "BOM CASH FLOW - Day wise", "V2RETAIL.PULSE.V_FIN_CF_BOM_DAY", "AS_ON_DATE",
     "BOM bank GL x day (1 Apr to TD): opening, receipts, payments, net, closing; external receipts / payments."),
    ("fin-cf-bom-detail", "BOM CASH FLOW - Detail (line level)", "V2RETAIL.PULSE.V_FIN_CF_BOM_DETAIL", "POSTING_DATE",
     "Every SAP line on the BOM bank GLs FY to TD: document, counter-party, group, receipt / payment, texts, reference, clearing, user."),
]
LINKS = [("dl_counter", "DL_COUNTER_URL", "Counter-party"), ("dl_day", "DL_DAY_URL", "Day wise"),
         ("dl_detail", "DL_DETAIL_URL", "Detail lines")]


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


def D(col, key, label, group, typ="text", grain=None):
    d = {"col": col, "key": key, "type": typ, "group": group, "label": label}
    if grain:
        d["grain"] = grain
    return d


def M(key, label, agg, col, fmt="inr", time_agg="sum"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": time_agg}


def dataset():
    dims = [D("BANK_ACCOUNT", "bank_account", "Bank account", "Bank"), D("GL_DISP", "gl", "Bank GL", "Bank"),
            D("GL_TYPE", "gl_type", "GL type (Main / Out / In)", "Bank"),
            D("CP_GROUP", "cp_group", "Group (counter-party)", "Counter-party"),
            D("CP_SUBGROUP", "cp_subgroup", "Sub group / counter GL", "Counter-party"),
            D("COUNTER_TYPE", "counter_type", "Counter type", "Counter-party"),
            D("COUNTER_DISP", "counter", "Counter-party", "Counter-party"),
            D("IS_INTERNAL", "is_internal", "Internal clearing (Y/N)", "Counter-party"),
            D("AS_ON_DATE", "as_on_date", "Date (as on)", "Date", "date"),
            D("AS_ON_DATE_TXT", "posting_date", "Posting date", "Date"),
            D("DW_DATE", "dw_date", "Day", "Date"),
            D("DOC_NO", "doc_no", "Document", "Document"), D("DOC_TYPE", "doc_type", "Doc type", "Document"),
            D("REFERENCE", "reference", "Reference", "Document"), D("ASSIGNMENT", "assignment", "Assignment", "Document"),
            D("LINE_TEXT", "line_text", "Line text", "Document"), D("POSTED_BY", "posted_by", "Posted by", "Document"),
            D("REVERSAL", "reversal", "Reversal (Y/N)", "Document")]
    meas = [M("td_open", "Opening (TD)", "sum", "TD_OPEN"), M("td_rcpt", "Receipts TD", "sum", "TD_RCPT"),
            M("td_pay", "Payments TD", "sum", "TD_PAY"), M("td_net", "Net TD", "sum", "TD_NET"),
            M("mtd_open", "Opening (MTD)", "sum", "MTD_OPEN"), M("mtd_rcpt", "Receipts MTD", "sum", "MTD_RCPT"),
            M("mtd_pay", "Payments MTD", "sum", "MTD_PAY"), M("mtd_net", "Net MTD", "sum", "MTD_NET"),
            M("fy_open", "Opening (FY 1 Apr)", "sum", "FY_OPEN"), M("fy_rcpt", "Receipts FY", "sum", "FY_RCPT"),
            M("fy_pay", "Payments FY", "sum", "FY_PAY"), M("fy_net", "Net FY", "sum", "FY_NET"),
            M("closing", "Closing", "sum", "CLOSING"),
            M("day_open", "Day opening", "sum", "DW_OPEN"), M("day_close", "Day closing", "sum", "DW_CLOSE"),
            M("dw_rcpt", "Receipts", "sum", "DW_R"), M("dw_pay", "Payments", "sum", "DW_P"),
            M("dw_ext_rcpt", "Receipts (external)", "sum", "DW_ER"), M("dw_ext_pay", "Payments (external)", "sum", "DW_EP"),
            M("dw_lines", "Lines", "sum", "DW_LINES", "num"),
            M("rcpt", "Receipt", "sum", "LN_R"), M("pay", "Payment", "sum", "LN_P"), M("net", "Net", "sum", "LN_AMT"),
            M("ext_td_rcpt", "Receipts TD (external)", "sum", "EXT_TD_RCPT"),
            M("ext_td_pay", "Payments TD (external)", "sum", "EXT_TD_PAY"),
            M("ext_mtd_rcpt", "Receipts MTD (external)", "sum", "EXT_MTD_RCPT"),
            M("ext_mtd_pay", "Payments MTD (external)", "sum", "EXT_MTD_PAY"),
            M("lines", "Lines FY", "sum", "FY_LINES", "num"), M("ln_lines", "Lines", "sum", "LN_LINES", "num"),
            M("counterparties", "Counter-parties", "count_distinct", "COUNTER_CODE", "num"),
            dict(REFRESHED_MEAS)]
    meas += [M(k, l, "max", c, "link", "last") for k, c, l in LINKS]
    ds = {"code": DS, "name": "CASH FLOW REPORT - Bank of Maharashtra (TD / MTD / FY)", "description": NOTE[:500],
          "source_object": "V2RETAIL.PULSE.V_FIN_CF_BOM", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


H = 3   # top row height (smallest where a 1-cell table shows its value)
TDM = ["td_open", "td_rcpt", "td_pay", "td_net", "mtd_open", "mtd_rcpt", "mtd_pay", "mtd_net", "closing"]
FLOW = ["td_rcpt", "td_pay", "td_net", "mtd_rcpt", "mtd_pay", "mtd_net", "fy_rcpt", "fy_pay", "fy_net"]


def top_row(p, ks):
    vs = [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0, "w": 2, "h": H}
          for i, (t, m) in enumerate(ks)]
    vs.append({"id": f"dl{p}", "type": "table", "title": "Bulk download", "dims": [], "measures": [k for k, _, _ in LINKS],
               "totals": False, "x": 8, "y": 0, "w": 2, "h": H})
    vs.append({"id": f"lastref{p}", "type": "table", "title": "Last refreshed", "dims": [], "measures": ["refreshed_at"],
               "totals": False, "x": 10, "y": 0, "w": 2, "h": H})
    return vs


TD_K = [("Opening (TD)", "td_open"), ("Receipts TD", "ext_td_rcpt"), ("Payments TD", "ext_td_pay"), ("Closing", "closing")]
MTD_K = [("Opening (MTD)", "mtd_open"), ("Receipts MTD", "ext_mtd_rcpt"), ("Payments MTD", "ext_mtd_pay"), ("Closing", "closing")]


def T(id, title, dims, meas, x, y, w, h, limit=500, sort=None, typ="table"):
    v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    return v


def dashboard():
    # date filter first, opens on yesterday; pick ONE date (from = to) for TD / MTD / opening / closing as on that day
    SL = [{"dim": "as_on_date", "mode": "range", "preset": "yesterday"}] + \
         [{"dim": d} for d in ("bank_account", "gl_type", "gl", "cp_group", "cp_subgroup", "counter_type", "is_internal")]
    SL_D = SL + [{"dim": "doc_type"}, {"dim": "reversal"}]
    y = H
    p1 = top_row("a", TD_K) + [
        T("a1", "Cash flow statement - group wise (00 = opening / closing; receipts & payments TD and MTD)",
          ["cp_group"], TDM, 0, y, 12, 8, 50, ("cp_group", "asc")),
        T("a2", "Bank GL wise - opening, receipts, payments, closing (TD / MTD / FY)", ["bank_account", "gl"],
          ["td_open", "td_rcpt", "td_pay", "closing", "mtd_open", "mtd_rcpt", "mtd_pay", "fy_open", "fy_rcpt", "fy_pay"],
          0, y + 8, 12, 6, 50, ("gl", "asc"))]
    p2 = top_row("b", MTD_K) + [
        T("b1", "Payments MTD by group (external)", ["cp_group"], ["ext_mtd_pay"], 0, y, 4, 7, 20, None, "donut"),
        T("b2", "Receipts MTD by group (external)", ["cp_group"], ["ext_mtd_rcpt"], 4, y, 4, 7, 20, None, "donut"),
        T("b3", "Group wise TD / MTD", ["cp_group"], TDM, 8, y, 4, 7, 50, ("cp_group", "asc")),
        T("b4", "Group GL wise - group > sub group / counter GL (TD / MTD / FY)", ["cp_group", "cp_subgroup"], FLOW,
          0, y + 7, 12, 12, 1000, ("mtd_pay", "desc"))]
    p3 = top_row("c", MTD_K) + [
        T("c1", "Counter-party wise (vendor / customer / GL) - TD / MTD / FY", ["cp_group", "counter", "counter_type"],
          FLOW + ["lines"], 0, y, 12, 16, 5000, ("mtd_pay", "desc"))]
    p4 = top_row("d", MTD_K) + [
        T("d1", "Day wise - each day of the month up to the selected date: opening, receipts, payments, closing", ["dw_date"],
          ["day_open", "dw_ext_rcpt", "dw_ext_pay", "dw_rcpt", "dw_pay", "day_close", "dw_lines"], 0, y, 12, 9, 400,
          ("dw_date", "desc")),
        T("d2", "Day x bank GL", ["dw_date", "gl"], ["day_open", "dw_rcpt", "dw_pay", "day_close", "dw_lines"],
          0, y + 9, 12, 10, 3000, ("dw_date", "desc"))]
    p5 = top_row("e", TD_K) + [
        T("e1", "BOM detail - every SAP line posted on the selected date(s) (top 5000; full FY list via Bulk download > Detail lines)",
          ["posting_date", "gl", "doc_no", "doc_type", "cp_group", "counter", "line_text", "reference",
           "assignment", "posted_by"], ["rcpt", "pay", "ln_lines"], 0, y, 12, 16, 5000, ("pay", "desc"))]
    pages = [{"id": "p1", "name": "Cash flow summary", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "Group GL wise", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "Counter-party wise", "slicers": SL, "visuals": p3},
             {"id": "p4", "name": "Day wise", "slicers": SL, "visuals": p4},
             {"id": "p5", "name": "BOM detail", "slicers": SL_D, "visuals": p5}]
    rep = {"name": "BOM cash flow report", "category": "Finance", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": "Bank of Maharashtra cash flow: TD / MTD / FY opening, receipts, payments, closing - GL wise, group GL wise, counter-party, day wise, line detail.",
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_cf_bom_dash.json")
    if os.path.exists(f):   # re-run: update the existing dashboard
        did = json.load(open(f))["id"]
        print(pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep))
        return did
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    print(str(r)[:500])
    did = (r.get("data") or r)["id"]
    json.dump({"id": did}, open(f, "w"))
    return did


def folder(dash_id):
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    fid = next((f["id"] for f in tree["folders"] if f["name"] == FOLDER), None)
    if not fid:
        r = pulse.call("POST", "/api/v1/reports/folders",
                       {"tree": TREE, "parent_id": None, "name": FOLDER, "sort_order": 900, "audience_roles": [],
                        "description": "Bank of Maharashtra cash flow - TD / MTD, GL wise, group GL wise, opening / closing, detail."})
        print(r)
        fid = (r.get("data") or r)["id"]
    links = [("FIN_CF_BOM_DASHBOARD", "BOM cash flow report - Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir={'asc' if s in ('GL_NO', 'CP_GROUP') else 'desc'}")
              for c, n, _, s, _ in MASTERS]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE[:500], "layer": "central", "owner_dept": None,
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))
    return fid


def test(dash_id):
    rep = pulse.call("GET", f"/api/v1/bi/reports/{dash_id}")
    ok = bad = 0
    for p in (rep.get("data") or rep)["definition"]["pages"]:
        for v in p["visuals"]:
            body = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100)}
            if v.get("sort"):
                body["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
            ok += r.status_code == 200; bad += r.status_code != 200
            if r.status_code != 200:
                print("FAIL", p["name"], v["id"], r.text[:300])
    for day in ("2026-10-15", "2026-10-29"):   # statement as on one date (what the date filter sends)
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={
            "dataset": DS, "dims": [], "measures": ["td_open", "ext_td_rcpt", "ext_td_pay", "mtd_open", "ext_mtd_rcpt", "ext_mtd_pay", "closing"],
            "filters": [{"dim": "as_on_date", "op": "between", "values": [day, day]}], "limit": 5})
        print("as on", day, r.status_code, r.text[-400:])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=2")
        print("master", c, r.status_code, r.text[:120])


if __name__ == "__main__":
    masters()
    dataset()
    d = dashboard()
    print("dashboard", d)
    print("folder", folder(d))
    test(d)
