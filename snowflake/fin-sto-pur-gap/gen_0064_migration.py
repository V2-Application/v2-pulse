# Writes db/migrations/0064_fin_sto_pur_gap.sql (run from the repo root).
# 28-Dec-2026 (user: "Vendor STO Purchase Gaps 23.12.2026.xlsx make this and have this infront of the sto gap report"):
#   finance's STO Purchase GAP Report as a V2Pulse report over PULSE.V_FIN_STO_PUR_GAP (fin_sto_pur_gap.sql), linked in
#   FINANCE > COMMERCIAL > GAP REPORTS and 00-ALL FINANCE REPORTS. It is drawn beside 05-STO-PUR-INV-WISE-GST-INPUT
#   (COMMERCIAL > REPORTS) through pulse/theme/overrides.js GAP_PAIRS.
# Set DEF_JSON=<file> to also write the dataset + definition as JSON (for the bi validators).
import json, os

RID = "cff1068b-4e59-451a-a547-6decb5ab785e"
CODE = "fin_sto_pur_gap"
NAME = "STO-PUR GST INPUT GAP (PI PENDING / SHORT PI / SHORT GRC)"
ROLES = "{EXEC,MIS_CENTRAL,PLATFORM,HO_STAFF,FINANCE}"
J = lambda o: json.dumps(o, ensure_ascii=False)
DESC = ("Finance's STO Purchase GAP Report: STO invoices of 05-STO-PUR-INV-WISE-GST-INPUT where the receiving site's goods "
        "receipt (MM) and its purchase invoice (FI, PI) differ, TD and MTD as of the picked day (default yesterday). "
        "PI PENDING = MM posted, no PI yet; SHORT PI = PI less than the MM value; SHORT GRC = PI more than the MM value. "
        "Differences below Rs 10 are left out.")
REFRESH = ("Daily 07:45 IST with 05-STO-PUR-INV-WISE-GST-INPUT (SAP ZMM_STO_PURN_RFC, last 3 days re-read each morning). "
           "An earlier day shows the PI status as last read.")


def D(key, label, col, group, typ="text"):
    return {"key": key, "label": label, "col": col, "type": typ, "group": group}


def pm(key, label, col, fmt="inr"):
    return [{"key": "td_" + key, "label": "TD " + label, "col": "TD_" + col, "agg": "sum", "format": fmt, "time_agg": "last"},
            {"key": "mtd_" + key, "label": "MTD " + label, "col": "MTD_" + col, "agg": "sum", "format": fmt,
             "time_agg": "last"}]


dims = [D("date", "As of date", "SNAP_DATE", "Time", "date"),
        D("last_refreshed", "Last refreshed", "LAST_REFRESHED", "Time"),
        D("snd_cd", "SENDER SITE-CD", "SND_CD", "Vendor"), D("snd_nm", "SENDER SITE-NM", "SND_NM", "Vendor"),
        D("snd_city", "SENDER CITY", "SND_CITY", "Vendor"), D("snd_state", "SENDER STATE", "SND_STATE", "Vendor"),
        D("snd_gst_no", "GSTN NO", "SND_GST_NO", "Vendor"),
        D("inv_no", "VND INV", "INV_NO", "Document"), D("inv_dt", "INV DT", "INV_DT", "Document", "date"),
        D("last_grc_dt", "LAST GRC DT", "LAST_GRC_DT", "Document", "date"),
        D("last_pi_dt", "LAST PI DT", "LAST_PI_DT", "Document", "date"),
        D("store", "RECV SITE-CD", "RCV_CD", "Store"), D("store_name", "RECV SITE-NM", "RCV_NM", "Store"),
        D("loc_typ", "LOC TYP", "LOC_TYP", "Store status"), D("state", "RECV STATE", "RCV_STATE", "Store"),
        D("remarks", "GAP REMARKS", "REMARKS", "Parameter")]
meas = (pm("mm_q", "MM QTY", "MM_Q", "num") + pm("mm_v", "MM VAL", "MM_V") + pm("fi_q", "FI QTY", "FI_Q", "num")
        + pm("fi_v", "FI VAL", "FI_V") + pm("trf_q", "TRF-IN QTY", "TRF_Q", "num") + pm("trf_v", "TRF-IN VAL", "TRF_V")
        + pm("diff_v", "MM-FI DIFF", "DIFF_V") + pm("igst", "IGST", "IGST") + pm("tot_tax", "TOT-TAX", "TOT_TAX")
        + pm("inv_val", "INV-VAL", "INV_VAL")
        + [{"key": "invoices", "label": "INVOICES", "col": "INV_NO", "agg": "count_distinct", "format": "count",
            "time_agg": "last"},
           {"key": "pending_days", "label": "PENDING DAYS", "col": "PENDING_DAYS", "agg": "max", "format": "count",
            "time_agg": "last"}])

# file order: MM QTY TD, MM QTY MTD, MM VAL TD, MM VAL MTD, FI ..., TRF-IN ..., MM-FI DIFF, IGST, TOT-TAX, INV-VAL
FILE_M = [p + k for k in ("mm_q", "mm_v", "fi_q", "fi_v", "trf_q", "trf_v", "diff_v", "igst", "tot_tax", "inv_val")
          for p in ("td_", "mtd_")]
SUM_M = ["invoices"] + [p + k for k in ("mm_q", "mm_v", "fi_q", "fi_v", "diff_v", "igst", "tot_tax", "inv_val")
                        for p in ("td_", "mtd_")]
SL = [{"dim": "date", "mode": "range", "single": True, "preset": "yesterday"}, {"dim": "remarks"}, {"dim": "loc_typ"},
      {"dim": "state"}, {"dim": "store"}, {"dim": "snd_state"}, {"dim": "snd_cd"}]
T = lambda vid, title, d, m, **k: dict({"id": vid, "type": "table", "title": title, "dims": d, "measures": m, "x": 0, "y": 0,
                                         "w": 12, "h": 18, "limit": 5000, "totalsTop": True, "fullTotals": True}, **k)
INV_DIMS = ["snd_cd", "snd_nm", "snd_city", "snd_state", "snd_gst_no", "inv_no", "store", "store_name", "loc_typ", "state",
            "remarks", "inv_dt", "last_grc_dt", "last_pi_dt"]
definition = {
    "periods": [{"key": "td", "label": "TD"}, {"key": "mtd", "label": "MTD"}], "defaultPeriods": ["td", "mtd"],
    "periodMatch": "prefix",
    "pages": [
        {"name": "STO-INV", "slicers": SL, "visuals": [T(
            "sg1", "STO-INV: STO invoices where MM (goods receipt) and FI (PI) differ", INV_DIMS,
            FILE_M + ["pending_days"], sort={"by": "mtd_diff_v", "dir": "desc"})]},
        {"name": "SUMMARY", "slicers": SL, "visuals": [T("sg2", "By gap remark", ["remarks"], SUM_M, sort={"by": "mtd_diff_v", "dir": "desc"})]},
        {"name": "SENDER", "slicers": SL, "visuals": [T(
            "sg3", "By sender site", ["snd_cd", "snd_nm", "snd_city", "snd_state", "remarks"], SUM_M,
            sort={"by": "mtd_diff_v", "dir": "desc"})]},
        {"name": "RECV-SITE", "slicers": SL, "visuals": [T(
            "sg4", "By receiving site", ["store", "store_name", "loc_typ", "state", "remarks"], SUM_M,
            sort={"by": "mtd_diff_v", "dir": "desc"})]}]}

for s in (J(dims), J(meas), J(definition), DESC, NAME, REFRESH):
    assert "$json$" not in s and "$t$" not in s

sql = f"""-- 28-Dec-2026 (Finance, Dhyanu; user: "Vendor STO Purchase Gaps 23.12.2026.xlsx make this and have this infront of the
-- sto gap report"). Finance's STO Purchase GAP Report: STO invoices where the receiving site's goods receipt (MM) and its
-- purchase invoice (FI, PI) differ.
--   PI PENDING  MM posted, no PI yet
--   SHORT PI    PI posted for less than the MM value
--   SHORT GRC   PI posted for more than the MM value
-- Data: V2RETAIL.PULSE.V_FIN_STO_PUR_GAP (snowflake/fin-sto-pur-gap) <- GOLD.MIS_GST_IN_STO, the rows of
-- 05-STO-PUR-INV-WISE-GST-INPUT rolled up per STO invoice; differences below Rs 10 left out.
--
-- 1. Dataset {CODE} (created, or its fields refreshed).
-- 2. Library report {NAME} (created once; its pages refreshed on a re-run).
-- 3. Linked in FINANCE > COMMERCIAL > GAP REPORTS (created after COMMERCIAL > REPORTS if missing) and in 00-ALL FINANCE
--    REPORTS. It is drawn beside 05-STO-PUR-INV-WISE-GST-INPUT through pulse/theme/overrides.js GAP_PAIRS.
-- * Only the dept:FINANCE reports tree is written. Safe to re-run. The links are skipped when FINANCE > COMMERCIAL is missing.

insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,
                        refresh_note, status, audience_roles, cache_seconds)
values ('{CODE}', $t${NAME}$t$, $t${DESC}$t$, 'V2RETAIL.PULSE.V_FIN_STO_PUR_GAP',
        $json${J(dims)}$json$,
        $json${J(meas)}$json$,
        'date', null, $t${REFRESH}$t$, 'live', '{ROLES}', 900)
on conflict (code) do update set name = excluded.name, description = excluded.description,
    source_object = excluded.source_object, dimensions = excluded.dimensions, measures = excluded.measures,
    snapshot_dim = excluded.snapshot_dim, refresh_note = excluded.refresh_note, updated_at = now();

update bi.report set name = $t${NAME}$t$, definition = $json${J(definition)}$json$, description = $t${DESC}$t$,
       updated_at = now()
 where id = '{RID}';

insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status, audience_roles)
select '{RID}', 'library', $t${NAME}$t$, $t${DESC}$t$, 'Finance', '{CODE}', $json${J(definition)}$json$,
       'published', '{ROLES}'
 where not exists (select 1 from bi.report where id = '{RID}');

do $$
declare
  t     constant text := 'dept:FINANCE';
  base  constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  rid   constant uuid := '{RID}';
  fin_id uuid;
  com    record;
  rep    record;
  gap_id uuid;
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
  select id, path into com from nav.folder
   where section = 'reports' and tree = t and parent_id = fin_id and upper(btrim(name)) = 'COMMERCIAL' and not is_archived;
  if com.id is null then
    return;
  end if;
  select id, sort_order into rep from nav.folder
   where section = 'reports' and tree = t and parent_id = com.id and lower(btrim(name)) = 'reports' and not is_archived;
  select id into gap_id from nav.folder
   where section = 'reports' and tree = t and parent_id = com.id and lower(btrim(name)) = 'gap reports' and not is_archived;
  if gap_id is null then
    gap_id := gen_random_uuid();
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    values (gap_id, 'reports', t, com.id, 'GAP REPORTS', 'Vendor purchase gap reports (finance AP-REVIEW GAP).',
            com.path || gap_id || '/', coalesce(rep.sort_order, 120) + 1);
  end if;
  select coalesce(max(sort_order), 0) + 10 into ord from nav.item where folder_id = gap_id;
  insert into nav.item (folder_id, kind, url, title, sort_order)
  select gap_id, 'link', base || rid, rname, ord
   where not exists (select 1 from nav.item i where i.folder_id = gap_id and i.url ilike '%/reports/dynamic/' || rid || '%');

  select id into all_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = '00-all finance reports' and not is_archived;
  if all_id is not null then
    insert into nav.item (folder_id, kind, url, title, sort_order)
    select all_id, 'link', base || rid, rname, 456
     where not exists (select 1 from nav.item i where i.folder_id = all_id and i.url ilike '%/reports/dynamic/' || rid || '%');
  end if;
end $$;
"""
open(os.path.join("db", "migrations", "0064_fin_sto_pur_gap.sql"), "w", encoding="utf-8", newline="\n").write(sql)
if os.environ.get("DEF_JSON"):
    json.dump([{"dataset": {"code": CODE, "name": NAME, "source_object": "V2RETAIL.PULSE.V_FIN_STO_PUR_GAP",
                            "dimensions": dims, "measures": meas, "snapshot_dim": "date"},
                "report": {"definition": definition}}], open(os.environ["DEF_JSON"], "w", encoding="utf-8"))
print("wrote 0064_fin_sto_pur_gap.sql")
