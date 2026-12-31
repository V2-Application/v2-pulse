r"""LED LIGHT - store x article stock (30-Dec-2026, V64150). Marketing > DASHBOARDS > PLANNING > LED LIGHT.

The 17 columns of the Excel "LED LIGHT.xlsx" (LADI LIGHT FORMAT), 5 LED light articles, + 6 marketing asked for on 30-Dec-2026
(0014 SEST, CAPITALISED, 0016: qty and value) after STORE STOCK VALUE.
Source: V2RETAIL.PULSE.V_MKT_LED_LIGHT_STORE_STOCK (V_MKT_LED_LIGHT_STORE_STOCK.sql, column rules in its header).

env.bat's DB is the LIVE one:
  --stage    Snowflake view + master page as DRAFT (admins only, /masters/view/mkt-led-light-store-stock), no folder entry
  --publish  master live + link in the LED LIGHT folder 
             and the 2 other dashboards' links taken out of that folder (V64150, 30-Dec-2026: "keep my one only"); the dashboards
             themselves (bi.report) stay; links backed up to backup_removed_links_20261230.json
    call env.bat
    venv\Scripts\python.exe snowflake\mkt-led-light\led_light.py --stage | --publish
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))

VIEW = "V2RETAIL.PULSE.V_MKT_LED_LIGHT_STORE_STOCK"
CODE = "mkt-led-light-store-stock"
NAME = "LED LIGHT - STORE x ARTICLE STOCK"
FOLDER = "475661aa-1453-46d8-b35e-fd524869b4a5"   # dept:MARKETING, DASHBOARDS > PLANNING > LED LIGHT
OWNER_EMP = "V64150"
DESC = ("LED LIGHT articles 1510040321, 1510040862, 1510041196, 1510041362, 1510044283: one row per store x article, latest closing "
        "day, all active stores (0 = none) + upcoming / closed stores that have a figure. TOTAL STOCK = STORE STOCK + 0014 SEST + CAPITALISED + 0016 + IN-TRANSIT. STORE STOCK = SLOC 0001, 0002, 0004, 0005, 0006, "
        "0008, 0009, 0017. 0014 SEST and 0016 = closing stock of that SLOC. CAPITALISED = issued to asset "
        "(movement 241 less 242), all dates. IN-TRANSIT = SLOC 0099 at the store + stock packed for it at DC / hub. STO PEN QTY = STO picking pending. "
        "V04 LOCATION QTY = in the RDC's V04 bins for the store. DO QTY = DOs from DH24 / DW01 / DK04 in the last 120 days; "
        "DO PENDING QTY = the part of it not yet dispatched (no goods issue).")
# (view column, Excel heading, type)
COLS = [("STORE_CODE", "STORE CODE", "text"), ("ST_NM", "ST-NM", "text"), ("ARTICLE", "ARTICLE", "text"), ("MAJ_CAT", "MAJ CAT", "text"),
        ("TOTAL_STOCK_QTY", "TOTAL STOCK QTY", "number"), ("TOTAL_STOCK_VALUE", "TOTAL STOCK VALUE", "number"),
        ("STORE_STOCK_QTY", "STORE STOCK QTY", "number"), ("STORE_STOCK_VALUE", "STORE STOCK VALUE", "number"),
        ("SLOC_0014_QTY", "0014 SEST QTY", "number"), ("SLOC_0014_VALUE", "0014 SEST VALUE", "number"),
        ("CAPITALISED_QTY", "CAPITALISED QTY", "number"), ("CAPITALISED_VALUE", "CAPITALISED VALUE", "number"),
        ("SLOC_0016_QTY", "0016 QTY", "number"), ("SLOC_0016_VALUE", "0016 VALUE", "number"),
        ("IN_TRANSIT_QTY", "IN-TRANSIT QTY", "number"), ("IN_TRANSIT_VALUE", "IN-TRANSIT VALUE", "number"),
        ("STO_PEN_QTY", "STO PEN QTY", "number"), ("STORE_OPENING_DATE", "STORE OPENING DATE", "date"),
        ("STORE_LINKED_RDC", "STORE LINKED RDC", "text"), ("STORE_STATE", "STORE STATE", "text"),
        ("V04_LOCATION_QTY", "V04 LOCATION QTY", "number"), ("DO_QTY", "DO QTY", "number"), ("DO_PENDING_QTY", "DO PENDING QTY", "number")]
COLUMNS = [{"key": False, "name": n, "type": t, "label": lab, "hidden": False, "filterable": True, "searchable": t == "text"}
           for n, lab, t in COLS]


def view():
    from pulse.data.snowflake import connect
    con = connect(profile="mis", warehouse="read", tag={"module": "mkt-led-light"})
    cur = con.cursor()
    sql = "\n".join(l for l in open(os.path.join(HERE, "V_MKT_LED_LIGHT_STORE_STOCK.sql"), encoding="utf-8").read().splitlines()
                    if not l.startswith("--"))
    cur.execute(sql.strip().rstrip(";"))
    cur.execute(f"grant select on view {VIEW} to role PULSE_SVC_ROLE")
    cur.execute(f"select count(*), count(distinct STORE_CODE), sum(TOTAL_STOCK_QTY), sum(STO_PEN_QTY), sum(V04_LOCATION_QTY),"
                f" sum(DO_QTY), sum(DO_PENDING_QTY) from {VIEW}")
    print("view: rows, stores, stock, STO pen, V04, DO, DO pending =", *cur.fetchone())
    con.close()


def stage(cur):
    """Insert as draft; on a re-run refresh the definition but keep the status."""
    cur.execute("insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns, default_sort,"
                " refresh_note, status, tags, cache_seconds, updated_by)"
                " values (%s,%s,%s,'department','MARKETING','Marketing / Data Platform',%s,%s,'STORE_CODE',%s,'draft',%s,300,"
                " (select id from iam.users where emp_code = %s and status = 'active'))"
                " on conflict (code) do update set name = excluded.name, description = excluded.description,"
                " source_object = excluded.source_object, columns = excluded.columns, updated_at = now() returning status",
                (CODE, NAME, DESC, VIEW, json.dumps(COLUMNS), "Live view on Snowflake; stock = latest daily closing.",
                 ["MARKETING", "LED LIGHT", "snowflake"], OWNER_EMP))
    print("master", CODE, "status:", cur.fetchone()["status"])


def publish(cur):
    cur.execute("select 1 from nav.folder where id = %s and name = 'LED LIGHT' and not is_archived", (FOLDER,))
    if not cur.fetchone():
        raise SystemExit("LED LIGHT folder not found - check by hand")
    cur.execute("update mst.master set status = 'live', updated_at = now() where code = %s", (CODE,))
    if cur.rowcount != 1:
        raise SystemExit("run --stage first")
    url = f"/masters/view/{CODE}"
    cur.execute("select 1 from nav.item where folder_id = %s and url = %s", (FOLDER, url))
    if not cur.fetchone():
        cur.execute("insert into nav.item (folder_id, kind, url, title, sort_order, updated_by) values (%s, 'link', %s, %s, 30,"
                    " (select id from iam.users where emp_code = %s and status = 'active'))", (FOLDER, url, NAME, OWNER_EMP))
    print("published:", url)


# ---------------------------------------------------------------- ONE LINER dashboard (30-Dec-2026, V64150)
DS = "mkt_led_light_store_stock"
DASH_NAME = "LED LIGHT - ONE LINER"
DASH_DESC = "One-liner of " + NAME + " (same view, same figures): totals, then article, RDC, state and store wise. " + DESC


def _dim(key, col, label, group):
    return {"key": key, "col": col, "label": label, "type": "text", "group": group}


def _sum(key, col, label, fmt="num"):
    return {"key": key, "col": col, "label": label, "agg": "sum", "format": fmt, "time_agg": "last"}


DIMS = [_dim("article", "ARTICLE", "ARTICLE", "Article"), _dim("article_desc", "ARTICLE_DESC", "ARTICLE DESC", "Article"),
        _dim("maj_cat", "MAJ_CAT", "MAJ CAT", "Article"), _dim("store_code", "STORE_CODE", "STORE CODE", "Store"),
        _dim("st_nm", "ST_NM", "ST-NM", "Store"), _dim("rdc", "STORE_LINKED_RDC", "STORE LINKED RDC", "Store"),
        _dim("state", "STORE_STATE", "STORE STATE", "Store"), _dim("store_status", "STORE_STATUS", "STORE STATUS", "Store")]
MEAS = [{"key": k, "col": c, "label": lab, "agg": "count_distinct", "format": "num", "time_agg": "last"} for k, c, lab in (
            ("stores", "STORE_CODE", "STORES"), ("stock_stores", "STOCK_STORE", "STORES WITH STOCK"),
            ("pend_stores", "DO_PEND_STORE", "STORES WITH DO PENDING"))] + [
        _sum("total_q", "TOTAL_STOCK_QTY", "TOTAL STOCK QTY"), _sum("total_v", "TOTAL_STOCK_VALUE", "TOTAL STOCK VALUE", "inr"),
        _sum("store_q", "STORE_STOCK_QTY", "STORE STOCK QTY"), _sum("store_v", "STORE_STOCK_VALUE", "STORE STOCK VALUE", "inr"),
        _sum("s14_q", "SLOC_0014_QTY", "0014 SEST QTY"), _sum("s14_v", "SLOC_0014_VALUE", "0014 SEST VALUE", "inr"),
        _sum("cap_q", "CAPITALISED_QTY", "CAPITALISED QTY"), _sum("cap_v", "CAPITALISED_VALUE", "CAPITALISED VALUE", "inr"),
        _sum("s16_q", "SLOC_0016_QTY", "0016 QTY"), _sum("s16_v", "SLOC_0016_VALUE", "0016 VALUE", "inr"),
        _sum("transit_q", "IN_TRANSIT_QTY", "IN-TRANSIT QTY"), _sum("transit_v", "IN_TRANSIT_VALUE", "IN-TRANSIT VALUE", "inr"),
        _sum("sto_q", "STO_PEN_QTY", "STO PEN QTY"), _sum("v04_q", "V04_LOCATION_QTY", "V04 LOCATION QTY"),
        _sum("do_q", "DO_QTY", "DO QTY"), _sum("do_pen_q", "DO_PENDING_QTY", "DO PENDING QTY")]
QTY = ["total_q", "total_v", "store_q", "store_v", "s14_q", "s14_v", "cap_q", "cap_v", "s16_q", "s16_v",
       "transit_q", "transit_v", "sto_q", "v04_q", "do_q", "do_pen_q"]


def definition():
    tiles = [("stores", "STORES"), ("stock_stores", "STORES WITH STOCK"), ("total_q", "TOTAL STOCK QTY"), ("total_v", "TOTAL STOCK VALUE"),
             ("transit_q", "IN-TRANSIT QTY"), ("sto_q", "STO PEN QTY"), ("do_pen_q", "DO PENDING QTY"),
             ("pend_stores", "STORES WITH DO PENDING")]
    vis = [{"id": f"k{i + 1}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i % 4 * 3, "y": i // 4 * 2, "w": 3, "h": 2}
           for i, (m, t) in enumerate(tiles)]

    def table(vid, title, dims, y, h, x=0, w=12, counts=("stores", "stock_stores"), limit=500, sort="total_q"):
        return {"id": vid, "type": "table", "title": title, "dims": dims, "measures": [*counts, *QTY], "sort": {"by": sort, "dir": "desc"},
                "x": x, "y": y, "w": w, "h": h, "limit": limit, "totals": True}
    vis += [table("t1", "ARTICLE WISE - ONE LINER", ["article", "article_desc"], 4, 5),
            table("t2", "RDC WISE - ONE LINER", ["rdc"], 9, 4),
            table("t3", "STATE WISE - ONE LINER", ["state"], 13, 8),
            table("t4", "STORE WISE - ONE LINER", ["store_code", "st_nm", "state", "rdc", "store_status"], 21, 10, counts=(), limit=5000)]
    return {"version": 1, "filters": [], "pages": [{"id": "p1", "name": "ONE LINER", "visuals": vis, "slicers": [
        {"dim": d} for d in ("article", "rdc", "state", "store_code", "store_status")]}]}


def stage_dash(cur):
    from pulse.modules import bi
    d = definition()
    bi.validate_definition(d, {"dimensions": DIMS, "measures": MEAS})
    cur.execute("select id from iam.users where emp_code = %s and status = 'active'", (OWNER_EMP,))
    me = cur.fetchone()["id"]
    cur.execute("insert into bi.dataset (code, name, description, source_object, dimensions, measures, refresh_note, status, updated_by)"
                " values (%s,%s,%s,%s,%s,%s,%s,'draft',%s) on conflict (code) do update set description = excluded.description,"
                " dimensions = excluded.dimensions, measures = excluded.measures, updated_at = now()",
                (DS, NAME, DESC, VIEW, json.dumps(DIMS), json.dumps(MEAS), "Stock = latest daily closing.", me))
    cur.execute("select id, status from bi.report where dataset_code = %s and name = %s", (DS, DASH_NAME))
    r = cur.fetchone()
    if r:
        cur.execute("update bi.report set definition = %s, description = %s, updated_at = now() where id = %s",
                    (json.dumps(d), DASH_DESC, r["id"]))
    else:
        cur.execute("insert into bi.report (visibility, owner_id, updated_by, name, description, category, dataset_code, definition, status)"
                    " values ('library', null, %s,%s,%s,'MARKETING',%s,%s,'draft') returning id, status",
                    (me, DASH_NAME, DASH_DESC, DS, json.dumps(d)))
        r = cur.fetchone()
    print("dashboard", r["status"], "/reports/dynamic/%s" % r["id"])


def publish_dash(cur):
    cur.execute("select id from bi.report where dataset_code = %s and name = %s", (DS, DASH_NAME))
    r = cur.fetchone()
    if not r:
        raise SystemExit("run --stage-dash first")
    cur.execute("update bi.dataset set status = 'live', updated_at = now() where code = %s", (DS,))
    cur.execute("update bi.report set status = 'published', updated_at = now() where id = %s", (r["id"],))
    url = "/reports/dynamic/%s" % r["id"]
    cur.execute("select 1 from nav.item where folder_id = %s and url = %s", (FOLDER, url))
    if not cur.fetchone():
        cur.execute("insert into nav.item (folder_id, kind, url, title, sort_order, updated_by) values (%s, 'link', %s, %s, 20,"
                    " (select id from iam.users where emp_code = %s and status = 'active'))", (FOLDER, url, DASH_NAME, OWNER_EMP))
    print("published:", url)


# V55619's dashboards "LED LIGHT" and "LED LIGHT - DO PENDING": (nav.item id, dashboard id)
REMOVE = [("df8b4fe6-3175-4394-af8e-fec3291cc271", "615e335c-9159-4cc3-a93e-06e56d1348e8"),
          ("f6e5f550-751a-47f1-91bd-eac0893211f4", "56b266a2-b218-48cc-87b9-d1b8a728066c")]


def remove_links(cur):
    rows = []
    for item, dash in REMOVE:
        cur.execute("select * from nav.item where id = %s and folder_id = %s and url like %s", (item, FOLDER, "%" + dash))
        rows += cur.fetchall()
    if not rows:
        print("links already removed")
        return
    with open(os.path.join(HERE, "backup_removed_links_20261230.json"), "x", encoding="utf-8") as f:
        json.dump(rows, f, indent=1, default=str)
    cur.execute("select id, emp_code from iam.users where emp_code = %s and status = 'active'", (OWNER_EMP,))
    me = cur.fetchone()
    for x in rows:
        cur.execute("delete from nav.item where id = %s", (x["id"],))
        cur.execute("insert into audit.event (actor_id, actor_emp_code, action, object_type, object_id, details)"
                    " values (%s,%s,'nav.item.delete','nav.item',%s,%s)",
                    (me["id"], me["emp_code"], str(x["id"]), json.dumps({"title": x["title"], "url": x["url"], "folder": FOLDER,
                     "reason": "V64150: keep only " + CODE + " in the LED LIGHT folder; dashboard itself not deleted"})))
        print("removed from folder:", x["title"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--stage", action="store_true")
    g.add_argument("--publish", action="store_true")
    g.add_argument("--stage-dash", action="store_true", help="view + ONE LINER dashboard as draft")
    g.add_argument("--publish-dash", action="store_true", help="ONE LINER live + link in the folder")
    a = ap.parse_args()
    import psycopg
    from psycopg.rows import dict_row
    if a.stage or a.stage_dash:
        view()
    with psycopg.connect(os.environ["PULSE_DATABASE_URL"], row_factory=dict_row) as con, con.cursor() as cur:
        if a.stage_dash:
            stage_dash(cur)
        elif a.publish_dash:
            publish_dash(cur)
        elif a.stage:
            stage(cur)
        else:
            publish(cur)
            remove_links(cur)
            cur.execute("select title, url from nav.item where folder_id = %s order by sort_order", (FOLDER,))
            print("LED LIGHT folder now:", [(x["title"], x["url"]) for x in cur.fetchall()])
            cur.execute("select name, status from bi.report where id = any(%s::uuid[])", ([d for _, d in REMOVE],))
            print("dashboards kept:", [(x["name"], x["status"]) for x in cur.fetchall()])
