"""10-Dec-2026 (user: "create all other gap reports" for AUTO vs BGT SALE GAP): copy of gen_pln_gap_1liners.py with AUTO
SALE (PULSE.V_PLN_SALE_AUTO_GAP) in place of LYSP.

Writes add_pln_sale_auto_gap_1liners.sql: the AUTO vs BGT SALE GAP one-liner dashboards (10-Dec-2026, user: "this still shows whole
of the report ... see how mdm does it" + the MDM MARGIN GAP - HIGH (>45%) 1_LINER link). Same build as MDM's one-liners: one BI
dataset on the live Snowflake view (PULSE.V_PLN_SALE_AUTO_GAP) and one library dashboard per 1_LINER, fixed to its gap condition
by the report's own filter (definition.filters). Page 1 "1_LINER" = KPI tiles + SEG / DIV / SUB-DIV tables; then MAJ CAT, STORE
and STATE pages, like MDM's VDR WISE / MJ WISE. The menu's 1_LINER entries (rpt.report *-1l) are pointed at them.
Run: venv\\Scripts\\python.exe deploy\\gen_pln_auto_gap_1liners.py, then run add_pln_sale_auto_gap_1liners.sql on the Pulse database."""
import json
import os
import uuid

DS = "pln_sale_auto_gap"
dims = [
    {"key": "year", "label": "YEAR", "col": "YEAR", "type": "text", "group": "Time"},
    {"key": "month", "label": "MONTH", "col": "MONTH", "type": "text", "group": "Time"},
    {"key": "seg", "label": "SEG", "col": "SEG", "type": "text", "group": "Hierarchy"},
    {"key": "div", "label": "DIV", "col": "DIV", "type": "text", "group": "Hierarchy"},
    {"key": "sub_div", "label": "SUB-DIV", "col": "SUB_DIV", "type": "text", "group": "Hierarchy"},
    {"key": "mj_cat", "label": "MAJ CAT", "col": "MAJ_CAT", "type": "text", "group": "Hierarchy"},
    {"key": "ssn", "label": "SEASON", "col": "SSN", "type": "text", "group": "Hierarchy"},
    {"key": "state", "label": "STATE", "col": "STATE", "type": "text", "group": "Store"},
    {"key": "st_status", "label": "STATUS (OLD / NEW)", "col": "STATUS", "type": "text", "group": "Store"},
    {"key": "st_cd", "label": "ST-CD", "col": "ST_CD", "type": "text", "group": "Store"},
    {"key": "st_nm", "label": "ST-NM", "col": "STORE_NAME", "type": "text", "group": "Store"},
    {"key": "gap_v", "label": "AUTO VS BGT DIFF GAP V", "col": "GAP_V", "type": "text", "group": "Gap"},
    {"key": "gap_q", "label": "AUTO VS BGT DIFF GAP Q", "col": "GAP_Q", "type": "text", "group": "Gap"},
]
meas = [
    {"key": "rows", "label": "GAP ROWS (ST x MAJ-CAT)", "col": "MAJ_CAT", "agg": "count", "format": "count", "time_agg": "sum"},
    {"key": "st_cnt", "label": "NO OF STORES", "col": "ST_CD", "agg": "count_distinct", "format": "count", "time_agg": "sum"},
    {"key": "mj_cnt", "label": "NO OF MAJ-CAT", "col": "MAJ_CAT", "agg": "count_distinct", "format": "count", "time_agg": "sum"},
    {"key": "bgt_v", "label": "BGT SALE V", "col": "BGT_SALE_V", "agg": "sum", "format": "inr", "time_agg": "sum"},
    {"key": "auto_v", "label": "AUTO SALE V", "col": "AUTO_SALE_V", "agg": "sum", "format": "inr", "time_agg": "sum"},
    {"key": "bgt_q", "label": "BGT SALE Q", "col": "BGT_SALE_Q", "agg": "sum", "format": "num", "time_agg": "sum"},
    {"key": "auto_q", "label": "AUTO SALE Q", "col": "AUTO_SALE_Q", "agg": "sum", "format": "num", "time_agg": "sum"},
]
SL = [{"dim": "year"}, {"dim": "month"}, {"dim": "seg"}, {"dim": "div"}, {"dim": "sub_div"}, {"dim": "mj_cat"}, {"dim": "state"}]
V, Q = ["rows", "auto_v", "bgt_v"], ["rows", "auto_q", "bgt_q"]


def tbl(i, dims_, title, ms, y, h):
    return {"id": i, "type": "table", "title": title, "dims": dims_, "measures": ms, "sort": {"by": "rows", "dir": "desc"},
            "limit": 1000, "x": 0, "y": y, "w": 12, "h": h}


def defn(ms, filt, top=False):
    k = [{"id": "k0", "type": "kpi", "title": "TTL ROWS" if top else "TTL GAP ROWS", "dims": [], "measures": ["rows"], "x": 0, "y": 0, "w": 3, "h": 2},
         {"id": "k1", "type": "kpi", "title": "NO OF STORES", "dims": [], "measures": ["st_cnt"], "x": 3, "y": 0, "w": 3, "h": 2},
         {"id": "k2", "type": "kpi", "title": "NO OF MAJ-CAT", "dims": [], "measures": ["mj_cnt"], "x": 6, "y": 0, "w": 3, "h": 2},
         {"id": "k3", "type": "kpi", "title": "TTL " + ("AUTO SALE V" if ms is V else "AUTO SALE Q"), "dims": [], "measures": [ms[1]],
          "x": 9, "y": 0, "w": 3, "h": 2}]
    return {"version": 1, "filters": filt, "pages": [
        {"id": "p1", "name": "1_LINER", "slicers": SL,
         # the folder's own 1_LINER (no condition): first how the rows split by the gap labels, V and Q
         "visuals": k + ([{**tbl("tgv", ["gap_v"], "AUTO VS BGT DIFF GAP V WISE", V, 2, 3), "w": 6},
                          {**tbl("tgq", ["gap_q"], "AUTO VS BGT DIFF GAP Q WISE", Q, 2, 3), "x": 6, "w": 6}] if top else [])
                   + [tbl("tseg", ["seg"], "SEG WISE", ms, 5 if top else 2, 3), tbl("tdiv", ["div"], "DIV WISE", ms, 8 if top else 5, 5),
                      tbl("tsub", ["sub_div"], "SUB-DIV WISE", ms, 13 if top else 10, 8)]},
        {"id": "p2", "name": "MJ WISE", "slicers": SL, "visuals": [tbl("tm", ["mj_cat"], "MJ WISE", ms, 0, 16)]},
        {"id": "p3", "name": "STORE WISE", "slicers": SL, "visuals": [tbl("ts", ["st_cd", "st_nm"], "STORE WISE", ms, 0, 16)]},
        {"id": "p4", "name": "STATE WISE", "slicers": SL, "visuals": [tbl("tst", ["state"], "STATE WISE", ms, 0, 16)]}]}


ONE = [  # (menu code, name, measures, filters, description)
    ("pln-sale-auto-gap-1l", "AUTO VS BGT SALE GAP 1_LINER", V, [],
     "All store x maj-cat rows of AUTO vs BGT SALE GAP, split by AUTO VS BGT DIFF GAP V / Q (<70% / 70-130% / >130%), then by SEG / DIV / SUB-DIV / MAJ CAT / store / state."),
    ("pln-sale-auto-gap-v-gt130-1l", "DIFF GAP V (>130%) 1_LINER", V, [{"dim": "gap_v", "op": "in", "values": [">130%"]}],
     "Store x maj-cat rows whose AUTO vs BGT % - V (AUTO SALE V / BGT SALE V x 100) is above 130%: count by SEG / DIV / SUB-DIV / MAJ CAT / store / state."),
    ("pln-sale-auto-gap-v-lt70-1l", "DIFF GAP V (<70%) 1_LINER", V, [{"dim": "gap_v", "op": "in", "values": ["<70%"]}],
     "Store x maj-cat rows whose AUTO vs BGT % - V is below 70% (BGT 0 reads 0%, so it is here): count by SEG / DIV / SUB-DIV / MAJ CAT / store / state."),
    ("pln-sale-auto-gap-q-gt130-1l", "DIFF GAP Q (>130%) 1_LINER", Q, [{"dim": "gap_q", "op": "in", "values": [">130%"]}],
     "Store x maj-cat rows whose AUTO vs BGT % - Q (AUTO SALE Q / BGT SALE Q x 100) is above 130%: count by SEG / DIV / SUB-DIV / MAJ CAT / store / state."),
    ("pln-sale-auto-gap-q-lt70-1l", "DIFF GAP Q (<70%) 1_LINER", Q, [{"dim": "gap_q", "op": "in", "values": ["<70%"]}],
     "Store x maj-cat rows whose AUTO vs BGT % - Q is below 70% (BGT 0 reads 0%, so it is here): count by SEG / DIV / SUB-DIV / MAJ CAT / store / state."),
]


def lit(s):
    return "'" + str(s).replace("'", "''") + "'"


def rid(code):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "v2pulse:bi:" + code))


def main():
    out = ["set client_encoding = 'UTF8';",
           "-- GENERATED by deploy/gen_pln_auto_gap_1liners.py (edit that and run it again): AUTO vs BGT SALE GAP 1_LINER dashboards,\n"
           "-- built like MDM's (BI dataset on the live view + one library dashboard per condition). Idempotent."]
    out.append(
        "insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column, refresh_note,"
        " status, audience_roles, cache_seconds)\n"
        f"values ({lit(DS)}, 'AUTO vs BGT SALE GAP', "
        f"{lit('Monthly store x maj-cat: AUTO SALE (Auto Sale Live (Ajay), SALE Q / V RXL CAP) vs BGT sale (Month Plan Live), with the gap labels AUTO VS BGT DIFF GAP V / Q (<70% / 70-130% / >130%).')},\n"
        f"        'V2RETAIL.PULSE.V_PLN_SALE_AUTO_GAP', {lit(json.dumps(dims))}::jsonb, {lit(json.dumps(meas))}::jsonb, null, null,\n"
        "        'Live Snowflake view V2RETAIL.PULSE.V_PLN_SALE_AUTO_GAP.', 'live', '{}', 900)\n"
        "on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,\n"
        "  dimensions = excluded.dimensions, measures = excluded.measures, refresh_note = excluded.refresh_note, status = 'live', updated_at = now();")
    for code, name, ms, filt, desc in ONE:
        out.append(
            "insert into bi.report (id, visibility, owner_id, name, description, category, dataset_code, definition, status, audience_roles)\n"
            f"values ('{rid(code)}', 'library', null, {lit(name)}, {lit(desc)}, 'Planning gap reports', {lit(DS)}, "
            f"{lit(json.dumps(defn(ms, filt, top=not filt)))}::jsonb, 'published', '{{}}')\n"
            "on conflict (id) do update set name = excluded.name, description = excluded.description, dataset_code = excluded.dataset_code,\n"
            "  definition = excluded.definition, status = 'published', updated_at = now();\n"
            f"update rpt.report set url = 'https://v2pulse.v2retail.com/reports/dynamic/{rid(code)}', description = {lit(desc)} where code = {lit(code)};")
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "add_pln_sale_auto_gap_1liners.sql")
    open(p, "w", encoding="utf-8").write("\n\n".join(out) + "\n")
    print("written", p, "-", len(ONE), "dashboards")


if __name__ == "__main__":
    main()
