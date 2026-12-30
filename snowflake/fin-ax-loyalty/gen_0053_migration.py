# Writes db/migrations/0053_fin_ax_loyalty_vs_sap_report.sql (run from the repo root).
# Finance's 3.2-AX-LOYALTY VS SAP-RPT (AX-LOYALTY VS MOP-REPORT): 01-SUMMARY (store, TD | MTD) and 02-DETAIL (store-day).
import json, os

RID = "a56fa646-4552-4388-abc5-50d8ac52af24"
NAME = "3.2-AX-LOYALTY VS SAP-RPT"
DESC = ("Finance's AX-LOYALTY VS MOP-REPORT: loyalty cards sold in Axapta against SAP's loyalty-card postings (MOP). "
        "01-SUMMARY per store: TD = the day picked, MTD = 1st of its month to that day (pick ONE day, default yesterday). "
        "02-DETAIL: every store-day with loyalty on either side (pick a range, Month to date = finance's sheet).")

dims = [
    {"key": "date", "label": "TRANSDATE", "col": "TRANSDATE", "type": "date", "group": "Time"},
    {"key": "month", "label": "Month", "col": "TRANSDATE", "type": "date", "group": "Time", "grain": "month"},
    {"key": "last_refreshed", "label": "Last refreshed", "col": "LAST_REFRESHED", "type": "text", "group": "Time"},
    {"key": "zone", "label": "ZONE", "col": "ZONE", "type": "text", "group": "Store"},
    {"key": "region", "label": "REGION", "col": "REGION", "type": "text", "group": "Store"},
    {"key": "cluster", "label": "CLUSTER", "col": "CLUSTER", "type": "text", "group": "Store"},
    {"key": "cluster_head", "label": "CLUSTER HEAD", "col": "CLUSTER_HEAD", "type": "text", "group": "Store"},
    {"key": "state", "label": "STATE", "col": "STATE", "type": "text", "group": "Store"},
    {"key": "store", "label": "STORE", "col": "STORE", "type": "text", "group": "Store"},
    {"key": "store_name", "label": "ST-NM", "col": "ST_NAME", "type": "text", "group": "Store"},
    {"key": "gap_flag", "label": "GAP (TD)", "col": "GAP_FLAG", "type": "text", "group": "Parameter"},
    {"key": "gap_flag_mtd", "label": "GAP (MTD)", "col": "GAP_FLAG_MTD", "type": "text", "group": "Parameter"},
    {"key": "has_row", "label": "LOYALTY ON THE DAY", "col": "HAS_ROW", "type": "text", "group": "Parameter"},
]


def m(key, label, col):
    return {"key": key, "label": label, "col": col, "agg": "sum", "format": "inr", "time_agg": "sum"}


meas = [
    # 01-SUMMARY (bands AXAPTA / MOP / DIFF, each TD | MTD)
    m("ax_td", "AXAPTA TD", "AX_LOYALTY"), m("ax_mtd", "AXAPTA MTD", "AX_LOYALTY_MTD"),
    m("mop_td", "MOP TD", "SAP_LOYALTY"), m("mop_mtd", "MOP MTD", "SAP_LOYALTY_MTD"),
    m("diff_td", "DIFF TD", "DIFF_LOYALTY"), m("diff_mtd", "DIFF MTD", "DIFF_LOYALTY_MTD"),
    # 02-DETAIL (finance's headings)
    m("ax_loy", "AX-LOYALTY", "AX_LOYALTY"), m("sap_loy", "SAP-LOYALTY (MOP)", "SAP_LOYALTY"),
    m("diff_loy", "DIFF-LOYALTY", "DIFF_LOYALTY"),
    {"key": "stores", "label": "STORES", "col": "STORE", "agg": "count_distinct", "format": "num", "time_agg": "sum"},
]

# Slicer state is report-wide in ReportView: both pages carry the same slicers on the same date field.
def slicers(preset):
    return [{"dim": "date", "mode": "range", "preset": preset}, {"dim": "zone"}, {"dim": "region"}, {"dim": "cluster"},
            {"dim": "cluster_head"}, {"dim": "state"}, {"dim": "store"}, {"dim": "store_name"}]


definition = {"pages": [
    {"name": "01-SUMMARY", "slicers": slicers("yesterday"), "visuals": [
        {"id": "axl1", "type": "table",
         "title": "01-SUMMARY: loyalty cards, Axapta vs SAP (MOP). Pick ONE day: TD = that day, MTD = 1st of its month to that day",
         "dims": ["store", "store_name"], "measures": ["ax_td", "ax_mtd", "mop_td", "mop_mtd", "diff_td", "diff_mtd"],
         "bands": ["AXAPTA", "MOP", "DIFF"], "sort": {"by": "store", "dir": "asc"},
         "x": 0, "y": 0, "w": 12, "h": 22, "limit": 5000, "totalsTop": True, "fullTotals": True, "fitScreen": True}]},
    {"name": "02-DETAIL", "slicers": slicers("mtd"), "filters": [{"dim": "has_row", "op": "in", "values": ["Y"]}], "visuals": [
        {"id": "axl2", "type": "table",
         "title": "02-DETAIL: store-days with loyalty on either side. Pick the date range (Month to date = finance's sheet)",
         "dims": ["store", "store_name", "date"], "measures": ["ax_loy", "sap_loy", "diff_loy"],
         "sort": {"by": "store", "dir": "asc"},
         "x": 0, "y": 0, "w": 12, "h": 22, "limit": 5000, "pageRows": 1000,
         "totalsTop": True, "fullTotals": True, "fitScreen": True}]},
]}

J = lambda o: json.dumps(o, ensure_ascii=False)
for s in (J(dims), J(meas), J(definition), DESC, NAME):
    assert "$json$" not in s and "$t$" not in s

sql = f"""-- 23-Dec-2026 (Finance, Dhyanu): {NAME}, finance's AX-LOYALTY VS MOP-REPORT
-- (\\\\file\\01-CENTRAL- REPORTS\\01-DAILY\\28-FINANCE-REPORT\\01 REVENUE\\3.2-AX-LOYALTY VS SAP-RPT).
-- Loyalty cards sold in Axapta (AX-LOYALTY) against SAP's loyalty-card postings (SAP-LOYALTY (MOP), GL 3101000021/22/23 x 1.18).
--   01-SUMMARY  per store: AXAPTA / MOP / DIFF, each TD (the day picked) and MTD (1st of that month to the day picked)
--   02-DETAIL   per store-day with loyalty on either side
-- Data: V2RETAIL.PULSE.V_FIN_AX_LOYALTY <- PULSE.V_MIS_AXAPTA_VS_SAP <- GOLD.MIS_GAP_AXAPTA_VS_SAP (SP_REFRESH_MIS_GAP,
-- task T_PULSE_MIS_GAP 08:15 + 11:15 IST). The view gives every store one row per day of each month it sold or posted a card,
-- so a store with nothing on the day picked still shows its MTD (finance shows it with TD 0). See snowflake/fin-ax-loyalty/.
-- Checked against finance's 22-Dec file: all 6,329 store-days; AX MTD 1,38,18,776 equal.
--
-- 1. Dataset fin_ax_loyalty (created, or its fields refreshed).
-- 2. Library report {NAME} (created once; its pages refreshed on a re-run).
-- 3. Linked in FINANCE > REVENUE > REPORTS (after the 3.2- reports) and in 00-ALL FINANCE REPORTS.
-- * Only the dept:FINANCE reports tree is written. Safe to re-run. The links are skipped when FINANCE > REVENUE is missing.

insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,
                        refresh_note, status, audience_roles, cache_seconds)
values ('fin_ax_loyalty', 'AX-LOYALTY VS SAP',
        $t$Loyalty cards sold in Axapta against SAP's loyalty-card postings, per store-day, with month-to-date totals.$t$,
        'V2RETAIL.PULSE.V_FIN_AX_LOYALTY',
        $json${J(dims)}$json$,
        $json${J(meas)}$json$,
        null, null,
        $t$Twice a day, 08:15 and 11:15 IST (SP_REFRESH_MIS_GAP): Axapta mirror and SAP loyalty GLs, history from Sep-2026.$t$,
        'live', '{{EXEC,MIS_CENTRAL,PLATFORM,HO_STAFF,FINANCE}}', 900)
on conflict (code) do update set description = excluded.description, source_object = excluded.source_object,
    dimensions = excluded.dimensions, measures = excluded.measures, refresh_note = excluded.refresh_note, updated_at = now();

update bi.report
   set definition = $json${J(definition)}$json$,
       description = $t${DESC}$t$, updated_at = now()
 where id = '{RID}';

insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status, audience_roles)
select '{RID}', 'library', $t${NAME}$t$, $t${DESC}$t$, 'Finance', 'fin_ax_loyalty', $json${J(definition)}$json$,
       'published', '{{EXEC,MIS_CENTRAL,PLATFORM,HO_STAFF,FINANCE}}'
 where not exists (select 1 from bi.report where id = '{RID}');

do $$
declare
  t     constant text := 'dept:FINANCE';
  base  constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  rid   constant uuid := '{RID}';
  fin_id uuid;
  rev_id uuid;
  rep_id uuid;
  all_id uuid;
  rname  text;
  ord    int;
begin
  select name into rname from bi.report where id = rid;
  select id into fin_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = 'finance' and not is_archived;
  if fin_id is null or rname is null then
    return;
  end if;
  select id into rev_id from nav.folder
   where section = 'reports' and tree = t and parent_id = fin_id and upper(btrim(name)) = 'REVENUE' and not is_archived;
  if rev_id is null then
    return;
  end if;
  -- REVENUE > REPORTS holds the 1.1 .. 3.2 reports; without it the link goes in REVENUE itself
  select id into rep_id from nav.folder
   where section = 'reports' and tree = t and parent_id = rev_id and lower(btrim(name)) = 'reports' and not is_archived;
  rep_id := coalesce(rep_id, rev_id);

  select coalesce(max(sort_order) filter (where btrim(title) like '3.2-%'), max(sort_order), 0) + 1 into ord
    from nav.item where folder_id = rep_id;
  insert into nav.item (folder_id, kind, url, title, sort_order)
  select rep_id, 'link', base || rid, rname, ord
   where not exists (select 1 from nav.item i where i.folder_id = rep_id and i.url ilike '%/reports/dynamic/' || rid || '%');

  select id into all_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = '00-all finance reports' and not is_archived;
  if all_id is not null then
    select coalesce(max(sort_order) filter (where btrim(title) like '3.2-%'), max(sort_order), 0) + 1 into ord
      from nav.item where folder_id = all_id;
    insert into nav.item (folder_id, kind, url, title, sort_order)
    select all_id, 'link', base || rid, rname, ord
     where not exists (select 1 from nav.item i where i.folder_id = all_id and i.url ilike '%/reports/dynamic/' || rid || '%');
  end if;
end $$;
"""
out = os.path.join("db", "migrations", "0053_fin_ax_loyalty_vs_sap_report.sql")
open(out, "w", encoding="utf-8", newline="\n").write(sql)
json.dump({"dataset": {"code": "fin_ax_loyalty", "name": "AX-LOYALTY VS SAP", "source_object": "V2RETAIL.PULSE.V_FIN_AX_LOYALTY",
                       "dimensions": dims, "measures": meas, "snapshot_dim": None, "scope_column": None},
           "report": {"definition": definition}},
          open(os.environ.get("DEF_JSON", os.devnull), "w", encoding="utf-8"))
print(out)
