r"""GRC vs Putaway Pending Dashboard - MBLNR not blank (24-Dec-2026, V64150: "make my own version with MBLNR not blank").

The source dashboard 2d5dcb88 (Anupam's, not changed) reads PULSE.V_WM_GRC_VS_PUTAWAY_LINES_SSN
  = PULSE.WM_GRC_VS_PUTAWAY_LINES_SNAP (snapshot of PULSE.V_WM_GRC_VS_PUTAWAY_LINES) + SEASON / SEGMENT,
whose vendor lines come from GOLD.V_RDC_PUTAWAY_CRATE_LINES (SAP ZWM_ITEM_PUTWAY; a blank MBLNR is filled from EKBE).

This version, all in PULSE:
  V_RDC_PUTAWAY_CRATE_LINES_MBLNR        the crate lines with MBLNR not blank (V_RDC_PUTAWAY_CRATE_LINES_MBLNR.sql)
  V_WM_GRC_VS_PUTAWAY_LINES_MBLNR_BASE   the V_WM_GRC_VS_PUTAWAY_LINES_LIVE definition (GET_DDL at stage time) with its
                                         GOLD.V_RDC_PUTAWAY_CRATE_LINES swapped for the view above; STORE GRT lines unchanged
  V_WM_GRC_VS_PUTAWAY_LINES_MBLNR        the live V_WM_GRC_VS_PUTAWAY_LINES_SSN definition over the _BASE view (dataset source)
  BI dataset wm_grc_vs_putaway_mblnr     copy of wm_grc_vs_putaway on V_WM_GRC_VS_PUTAWAY_LINES_MBLNR
  dashboard                              copy of 2d5dcb88 (all pages), library report (no owner), updated_by V64150
Not a snapshot: computed on each query (the source dashboard reads a snapshot table).

Steps (env.bat's DB is the LIVE one):
  --stage    Snowflake views + dataset / dashboard as DRAFT (only report designers can open the draft, no library entry)
  --publish  dataset live, dashboard published, link in the GRC vs Putaway folder after the source dashboard
    call env.bat
    venv\Scripts\python.exe snowflake\grc-vs-putaway-mblnr\grc_putaway_mblnr.py --stage | --publish
"""
import argparse
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
HERE = os.path.dirname(__file__)

P = "V2RETAIL.PULSE."
SRC_DASH = "2d5dcb88-68b7-4289-9d78-394909d54944"
SRC_DS, DS = "wm_grc_vs_putaway", "wm_grc_vs_putaway_mblnr"
OWNER_EMP = "V64150"
NOTE = "MBLNR not blank: only ZWM_ITEM_PUTWAY lines with a GRC no (MBLNR) of their own; a blank MBLNR is not filled from EKBE."
# 24-Dec-2026 (V64150): "remove the MBLNR from the name, keep the original name" (Anupam's 2d5dcb88 stays as it is, not hidden)
DASH_NAME = "GRC vs Putaway Pending Dashboard"
DS_SUFFIX = " - MBLNR not blank"


def _swap(ddl, old_view, new_view, old_ref, new_ref, comment):
    """A live view's DDL as a new view: new name, new comment, its one reference to old_ref swapped for new_ref."""
    hits = re.findall(re.escape(old_ref) + r"(?![A-Za-z0-9_])", ddl, flags=re.I)
    if len(hits) != 1:
        raise SystemExit(f"{old_view}: expected 1 reference to {old_ref}, found {len(hits)} - definition changed, check by hand")
    ddl = re.sub(re.escape(old_ref) + r"(?![A-Za-z0-9_])", new_ref, ddl, flags=re.I)
    ddl, n = re.subn(r"^create or replace view\s+" + re.escape(old_view) + r"\s*\(", f"create or replace view {new_view}(", ddl.strip(),
                     flags=re.I)
    if n != 1:
        raise SystemExit(f"{old_view}: unexpected DDL header")
    ddl, n = re.subn(r"COMMENT='(?:[^']|'')*'", "COMMENT='" + comment.replace("'", "''") + "'", ddl, count=1)
    if n != 1:
        raise SystemExit(f"{old_view}: no COMMENT found")
    return ddl.rstrip(";")


# 24-Dec-2026 (V64150: "switch the detailed reports to my view too"): _MBLNR copies of the detailed reports' view chain, in
# dependency order. Each copy is the source's live DDL (GET_DDL) with every reference in MAP swapped for its _MBLNR copy.
# (source, copy); the masters then point at the last layer of their report.
DETAIL_CHAIN = [
    ("V2RETAIL.GOLD.V_RDC_GRC_VS_PUTAWAY_DATE", P + "V_RDC_GRC_VS_PUTAWAY_DATE_MBLNR"),
    ("V2RETAIL.GOLD.V_RDC_GRC_VS_PUTAWAY_PO", P + "V_RDC_GRC_VS_PUTAWAY_PO_MBLNR"),
    ("V2RETAIL.GOLD.V_RDC_PUTAWAY_PENDING_CRATES", P + "V_RDC_PUTAWAY_PENDING_CRATES_MBLNR"),
    (P + "V_WM_GRC_VS_PUTAWAY_DATE", P + "V_WM_GRC_VS_PUTAWAY_DATE_MBLNR"),
    (P + "V_WM_GRC_VS_PUTAWAY_PO", P + "V_WM_GRC_VS_PUTAWAY_PO_MBLNR"),
    (P + "V_WM_PUTAWAY_PENDING_CRATES", P + "V_WM_PUTAWAY_PENDING_CRATES_MBLNR"),
    (P + "V_WM_GRC_VS_PUTAWAY_PO_SEG", P + "V_WM_GRC_VS_PUTAWAY_PO_SEG_MBLNR"),
    (P + "V_WM_PUTAWAY_PENDING_CRATES_SEG", P + "V_WM_PUTAWAY_PENDING_CRATES_SEG_MBLNR"),
    (P + "V_WM_GRC_PUTAWAY_GRC_CRATES", P + "V_WM_GRC_PUTAWAY_GRC_CRATES_MBLNR"),
]
MAP = dict(DETAIL_CHAIN, **{"V2RETAIL.GOLD.V_RDC_PUTAWAY_CRATE_LINES": P + "V_RDC_PUTAWAY_CRATE_LINES_MBLNR",
                            P + "V_WM_GRC_VS_PUTAWAY_LINES_SSN": P + "V_WM_GRC_VS_PUTAWAY_LINES_MBLNR"})


def _copy(cur, src, dst):
    """Create dst as src's live DDL with every MAP reference swapped; returns the number of references swapped."""
    cur.execute(f"select get_ddl('view', '{src}')")
    ddl = cur.fetchone()[0].strip().rstrip(";")
    n_ref = 0
    for a, b in MAP.items():
        ddl, n = re.subn(re.escape(a) + r"(?![A-Za-z0-9_])", b, ddl, flags=re.I)
        n_ref += n
    if not n_ref:
        raise SystemExit(f"{src}: no reference to swap")
    ddl, n = re.subn(r"^create or replace view\s+[\w.\"]+\s*\(", f"create or replace view {dst}(", ddl, flags=re.I)
    if n != 1:
        raise SystemExit(f"{src}: unexpected DDL header")
    ddl = re.sub(r"COMMENT='(?:[^']|'')*'", "", ddl, count=1)
    cur.execute(ddl)
    cur.execute(f"comment on view {dst} is '" + (f"MBLNR not blank copy of {src} (references swapped to the _MBLNR views: only SAP "
                "ZWM_ITEM_PUTWAY lines with their own GRC no, no EKBE fill). Built by snowflake/grc-vs-putaway-mblnr/grc_putaway_mblnr.py "
                "--details, 24-Dec-2026, V64150.").replace("'", "''") + "'")
    return n_ref


def details():
    from pulse.data.snowflake import connect
    con = connect(profile="mis", warehouse="read", tag={"module": "grc-putaway-mblnr"})
    cur = con.cursor()
    for src, dst in DETAIL_CHAIN:
        print(f"snowflake: {dst.split('.')[-1]} ({_copy(cur, src, dst)} refs swapped)")
    for src, dst in DETAIL_CHAIN[3:]:
        row = {}
        for v in (src, dst):
            t = time.time()
            cur.execute(f"select count(*) from {v}")
            row[v] = (cur.fetchone()[0], round(time.time() - t, 1))
        print(f"   {src.split('.')[-1]}: {row[src][0]} rows | _MBLNR: {row[dst][0]} rows ({row[dst][1]}s)")
    con.close()


def views():
    from pulse.data.snowflake import connect
    con = connect(profile="mis", warehouse="read", tag={"module": "grc-putaway-mblnr"})
    cur = con.cursor()
    body = "\n".join(l for l in open(os.path.join(HERE, "V_RDC_PUTAWAY_CRATE_LINES_MBLNR.sql"), encoding="utf-8").read().splitlines()
                     if not l.strip().startswith("--")).strip().rstrip(";")
    cur.execute(body)
    print("snowflake: V_RDC_PUTAWAY_CRATE_LINES_MBLNR")

    # The snapshot's source V_WM_GRC_VS_PUTAWAY_LINES is not readable by this role; V_WM_GRC_VS_PUTAWAY_LINES_LIVE is (24-Dec-2026:
    # same SQL as the 26-Nov backup, and the same 49 columns and the same counts / qty / value / crates as today's snapshot table)
    cur.execute(f"select get_ddl('view', '{P}V_WM_GRC_VS_PUTAWAY_LINES_LIVE')")
    cur.execute(_swap(cur.fetchone()[0], "V_WM_GRC_VS_PUTAWAY_LINES_LIVE", P + "V_WM_GRC_VS_PUTAWAY_LINES_MBLNR_BASE",
                      "V2RETAIL.GOLD.V_RDC_PUTAWAY_CRATE_LINES", P + "V_RDC_PUTAWAY_CRATE_LINES_MBLNR",
                      "GRC vs Putaway (MBLNR not blank): live V_WM_GRC_VS_PUTAWAY_LINES with vendor lines from "
                      "V_RDC_PUTAWAY_CRATE_LINES_MBLNR (MBLNR not blank, no EKBE fill). STORE GRT lines as in the source."))
    print("snowflake: V_WM_GRC_VS_PUTAWAY_LINES_MBLNR_BASE")

    cur.execute(f"select get_ddl('view', '{P}V_WM_GRC_VS_PUTAWAY_LINES_SSN')")
    cur.execute(_swap(cur.fetchone()[0], "V_WM_GRC_VS_PUTAWAY_LINES_SSN", P + "V_WM_GRC_VS_PUTAWAY_LINES_MBLNR",
                      P + "WM_GRC_VS_PUTAWAY_LINES_SNAP", P + "V_WM_GRC_VS_PUTAWAY_LINES_MBLNR_BASE",
                      "GRC vs Putaway Pending Dashboard (MBLNR not blank), BI dataset wm_grc_vs_putaway_mblnr: "
                      "V_WM_GRC_VS_PUTAWAY_LINES_MBLNR_BASE + SEASON / SEGMENT (as V_WM_GRC_VS_PUTAWAY_LINES_SSN). Computed live, no snapshot."))
    print("snowflake: V_WM_GRC_VS_PUTAWAY_LINES_MBLNR")

    q = ("select PUTAWAY_TYPE, count(*), count(distinct PENDING_CRATE_KEY), sum(PENDING_QTY) from {} group by 1 order by 1")
    for v in ("V_WM_GRC_VS_PUTAWAY_LINES_SSN", "V_WM_GRC_VS_PUTAWAY_LINES_MBLNR"):
        t = time.time()
        cur.execute(q.format(P + v))
        print(f"{v} ({time.time() - t:.1f}s): lines / pending crates / pending qty")
        for r in cur.fetchall():
            print("   ", *r)
    con.close()


def stage(cur):
    cur.execute("select id from iam.users where emp_code = %s and status = 'active'", (OWNER_EMP,))
    owner = cur.fetchone()["id"]
    cur.execute("insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,"
                " refresh_note, status, audience_roles, cache_seconds)"
                " select %s, name || %s, %s || ' ' || coalesce(description, ''), %s, dimensions, measures, snapshot_dim,"
                " scope_column, refresh_note, 'draft', audience_roles, cache_seconds from bi.dataset where code = %s"
                " on conflict (code) do nothing",
                (DS, DS_SUFFIX, NOTE, P + "V_WM_GRC_VS_PUTAWAY_LINES_MBLNR", SRC_DS))
    cur.execute("select id from bi.report where name = %s and dataset_code = %s", (DASH_NAME, DS))
    row = cur.fetchone()
    if row:
        return row["id"]
    cur.execute("select * from bi.report where id = %s", (SRC_DASH,))
    src = cur.fetchone()
    # a library report has no owner (check: owner_id only on personal reports); V64150 goes in updated_by
    cur.execute("insert into bi.report (visibility, owner_id, updated_by, name, description, category, dataset_code, definition,"
                " status, audience_roles, copied_from) values (%s,%s,%s,%s,%s,%s,%s,%s,'draft',%s,%s) returning id",
                (src["visibility"], src["owner_id"], owner, DASH_NAME, NOTE + " " + (src["description"] or ""), src["category"], DS,
                 json.dumps(src["definition"]), src["audience_roles"], src["id"]))
    return cur.fetchone()["id"]


FOLDER = "9751d99c-8a81-4985-b587-fc290f660c30"   # SCM > RDC-OPS > REPORTS > INBOUND > GRC vs Putaway
DASH_CODE = "WM_GRC_VS_PUTAWAY_MBLNR_DASHBOARD"


def publish(cur, dash):
    """Dataset live, dashboard published, and a link in the GRC vs Putaway folder's main list (like the source dashboard,
    matrix null) right after the source dashboard (sort 10 -> 15)."""
    cur.execute("update bi.dataset set status = 'live', updated_at = now() where code = %s", (DS,))
    cur.execute("update bi.report set status = 'published', updated_at = now() where id = %s", (dash,))
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, kind, url, status, audience_roles, tags)"
                " values (%s,%s,%s,'department','WAREHOUSE','link',%s,'live','{}',%s)"
                " on conflict (code) do update set name = excluded.name, url = excluded.url, status = 'live', updated_at = now()"
                " returning id",
                (DASH_CODE, DASH_NAME, NOTE, f"/reports/dynamic/{dash}", ["warehouse", "putaway", "grc", "mblnr"]))
    rid = cur.fetchone()["id"]
    cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (FOLDER, rid))
    if not cur.fetchone():
        cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s, 'report', %s, 15)", (FOLDER, rid))


SWITCH_NOTE = ("[24-Dec-2026, changed by SOUMYA PAIKRAY (V64150), approved by Anupam Singh] Data source changed from "
               "PULSE.V_WM_GRC_VS_PUTAWAY_LINES_SSN (snapshot WM_GRC_VS_PUTAWAY_LINES_SNAP) to PULSE.V_WM_GRC_VS_PUTAWAY_LINES_MBLNR. "
               "Why: only SAP ZWM_ITEM_PUTWAY lines with their own GRC no (MBLNR not blank) are counted; a blank MBLNR is no longer "
               "filled from EKBE. Same columns and logic otherwise; computed live, no snapshot. To undo: set source_object back to "
               "V2RETAIL.PULSE.V_WM_GRC_VS_PUTAWAY_LINES_SSN. Code: snowflake/grc-vs-putaway-mblnr/. ")


def switch(cur):
    """24-Dec-2026 (V64150: "anupam sir has approved: in his version of the dashboard replace his view with my view and delete my
    version"): dataset wm_grc_vs_putaway (dashboard 2d5dcb88 only) -> V_WM_GRC_VS_PUTAWAY_LINES_MBLNR; the copy (dataset
    wm_grc_vs_putaway_mblnr, its dashboard and library link) deleted, backed up to backup_switch_20261224.json. Audit rows in
    audit.event. The Snowflake views stay (the dataset reads them)."""
    cur.execute("select id, emp_code from iam.users where emp_code = %s and status = 'active'", (OWNER_EMP,))
    me = cur.fetchone()
    cur.execute("select * from bi.dataset where code = %s", (SRC_DS,))
    old = cur.fetchone()
    cur.execute("select * from bi.report where dataset_code = %s", (DS,))
    copies = cur.fetchall()
    cur.execute("select * from rpt.report where code = %s", (DASH_CODE,))
    link = cur.fetchone()
    cur.execute("select * from nav.item where report_id = %s", (link["id"] if link else None,))
    items = cur.fetchall()
    cur.execute("select * from bi.dataset where code = %s", (DS,))
    ds = cur.fetchone()
    json.dump({"source_dataset_before": old, "deleted": {"dataset": ds, "dashboards": copies, "rpt_report": link, "nav_items": items}},
              open(os.path.join(HERE, "backup_switch_20261224.json"), "w"), indent=1, default=str)

    if old["source_object"] != P + "V_WM_GRC_VS_PUTAWAY_LINES_MBLNR":
        cur.execute("update bi.dataset set source_object = %s, description = %s || description, updated_at = now(), updated_by = %s"
                    " where code = %s", (P + "V_WM_GRC_VS_PUTAWAY_LINES_MBLNR", SWITCH_NOTE, me["id"], SRC_DS))
        cur.execute("insert into audit.event (actor_id, actor_emp_code, action, object_type, object_id, details)"
                    " values (%s,%s,'bi.dataset.source_change','bi.dataset',%s,%s)",
                    (me["id"], me["emp_code"], SRC_DS, json.dumps({
                        "dashboard": SRC_DASH, "from": old["source_object"], "to": P + "V_WM_GRC_VS_PUTAWAY_LINES_MBLNR",
                        "approved_by": "Anupam Singh", "reason": SWITCH_NOTE.strip()})))
    for n in items:
        cur.execute("delete from nav.item where id = %s", (n["id"],))
    if link:
        cur.execute("delete from rpt.report where id = %s", (link["id"],))
    for r in copies:
        cur.execute("delete from bi.report where id = %s", (r["id"],))
    if ds:
        cur.execute("delete from bi.dataset where code = %s", (DS,))
    if ds or copies or link:
        cur.execute("insert into audit.event (actor_id, actor_emp_code, action, object_type, object_id, details)"
                    " values (%s,%s,'bi.report.delete','bi.report',%s,%s)",
                    (me["id"], me["emp_code"], ",".join(str(r["id"]) for r in copies), json.dumps({
                        "dataset": DS, "rpt_report": DASH_CODE, "reason": "MBLNR copy no longer needed: dashboard " + SRC_DASH +
                        " now reads the same view (V_WM_GRC_VS_PUTAWAY_LINES_MBLNR)"})))
    print("dataset", SRC_DS, "->", P + "V_WM_GRC_VS_PUTAWAY_LINES_MBLNR", "| deleted:", len(copies), "dashboard(s),",
          1 if link else 0, "link(s),", len(items), "folder item(s),", 1 if ds else 0, "dataset")


# 24-Dec-2026 (V64150, Anupam approved): the GRC vs Putaway folder's detailed reports -> their _MBLNR views
MASTERS = [("wm-grc-vs-putaway-date", P + "V_WM_GRC_VS_PUTAWAY_DATE", P + "V_WM_GRC_VS_PUTAWAY_DATE_MBLNR"),
           ("wm-grc-vs-putaway-po", P + "V_WM_GRC_VS_PUTAWAY_PO_SEG", P + "V_WM_GRC_VS_PUTAWAY_PO_SEG_MBLNR"),
           ("wm-putaway-pending-crates", P + "V_WM_PUTAWAY_PENDING_CRATES_SEG", P + "V_WM_PUTAWAY_PENDING_CRATES_SEG_MBLNR"),
           ("wm-grc-putaway-grc-crates", P + "V_WM_GRC_PUTAWAY_GRC_CRATES", P + "V_WM_GRC_PUTAWAY_GRC_CRATES_MBLNR")]
# the GAP side (our own views, snowflake/gap-reports/V_WM_GRC_VS_PUTAWAY_GAP.sql) reads the _MBLNR views directly: no master change


def switch_details(cur):
    cur.execute("select id, emp_code from iam.users where emp_code = %s and status = 'active'", (OWNER_EMP,))
    me = cur.fetchone()
    cur.execute("select code, name, source_object, description, updated_at from mst.master where code = any(%s)", ([m[0] for m in MASTERS],))
    before = {r["code"]: r for r in cur.fetchall()}
    json.dump(before, open(os.path.join(HERE, "backup_switch_details_20261224.json"), "w"), indent=1, default=str)
    for code, old, new in MASTERS:
        b = before[code]
        if b["source_object"].upper() == new.upper():
            print(code, "already on", new)
            continue
        if b["source_object"].upper() != old.upper():
            raise SystemExit(f"{code}: source is {b['source_object']}, expected {old} - check by hand")
        note = (f"[24-Dec-2026, changed by SOUMYA PAIKRAY (V64150), approved by Anupam Singh] Data source changed from {old} to {new}. "
                "Why: only SAP ZWM_ITEM_PUTWAY lines with their own GRC no (MBLNR not blank) are counted; a blank MBLNR is no longer "
                f"filled from EKBE. Same columns and logic otherwise. To undo: set source_object back to {old}. "
                "Code: snowflake/grc-vs-putaway-mblnr/. ")
        cur.execute("update mst.master set source_object = %s, description = %s || coalesce(description, ''), updated_at = now()"
                    " where code = %s", (new, note, code))
        cur.execute("insert into audit.event (actor_id, actor_emp_code, action, object_type, object_id, details)"
                    " values (%s,%s,'mst.master.source_change','mst.master',%s,%s)",
                    (me["id"], me["emp_code"], code, json.dumps({"from": old, "to": new, "approved_by": "Anupam Singh",
                                                                  "reason": note.strip()})))
        print(code, ":", old.split(".")[-1], "->", new.split(".")[-1])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--stage", action="store_true")
    g.add_argument("--publish", action="store_true")
    g.add_argument("--switch", action="store_true")
    g.add_argument("--details", action="store_true")
    g.add_argument("--switch-details", action="store_true")
    a = ap.parse_args()
    if a.details:
        details()
        sys.exit(0)
    import psycopg
    from psycopg.rows import dict_row
    if a.switch_details:
        with psycopg.connect(os.environ["PULSE_DATABASE_URL"], row_factory=dict_row) as con, con.cursor() as cur:
            switch_details(cur)
        sys.exit(0)
    if a.switch:
        with psycopg.connect(os.environ["PULSE_DATABASE_URL"], row_factory=dict_row) as con, con.cursor() as cur:
            switch(cur)
        sys.exit(0)
    if a.stage:
        views()
    with psycopg.connect(os.environ["PULSE_DATABASE_URL"], row_factory=dict_row) as con, con.cursor() as cur:
        dash = stage(cur)
        if a.publish:
            publish(cur, dash)
    print(("published" if a.publish else "draft") + ": /reports/dynamic/%s" % dash)
