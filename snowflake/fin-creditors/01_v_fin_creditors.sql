-- CREDITORS REPORT (finance 04-CREDITORS-REPORT-WISE), 2026-10-21.
-- Source: SAP ZRFI_CREDITOR02 (program ZFI_CREDITOR_NEW_REP) through its RFC wrapper ZRFC_CREDITORS_LOVABL,
-- one call per vendor, open items as of SNAP_DATE. Loaded daily 05:50 IST (07:30 until 05-Dec-2026) by the VM job creditors_gold.py.
-- Parity 20-Oct-2026 vs finance's file: 7 vendors (1,927..1 docs), every document and amount equal.
-- Idempotent: create if not exists / create or replace ... copy grants.

create table if not exists V2RETAIL.GOLD.CREDITORS_OPEN_ITEM (
  SNAP_DATE DATE,                  -- open items as of this date (the RFC's POSTING_DATE)
  COMPANY_CODE VARCHAR, VENDOR VARCHAR, VENDOR_NAME VARCHAR, CITY VARCHAR, RECON_ACCOUNT VARCHAR,
  BUS_AREA VARCHAR, BUS_AREA_DESC VARCHAR, NATURE VARCHAR, DIVISION VARCHAR, SUB_DIVISION VARCHAR,
  DOC_TYPE VARCHAR, DOC_NO VARCHAR, FISC_YEAR VARCHAR, DOC_DATE DATE, POSTING_DATE DATE,
  PAY_TERM VARCHAR, CR_DAYS NUMBER, DUE_DATE DATE, OD_DAYS NUMBER, DAYS_SINCE_POSTING NUMBER, AGE_GROUP VARCHAR,
  BASE_AMT NUMBER(18,2), TAX_AMT NUMBER(18,2), TDS NUMBER(18,2),
  PAYABLE NUMBER(18,2),            -- net payable (positive)
  ADVANCE NUMBER(18,2),            -- advance amount (positive)
  NET_CREDITORS NUMBER(18,2),      -- advance - payable: negative = we owe the vendor (finance's NET AMT)
  ADV_WITHOUT_PI NUMBER(18,2),
  AGE_0_30 NUMBER(18,2), AGE_31_60 NUMBER(18,2), AGE_61_120 NUMBER(18,2), AGE_121_180 NUMBER(18,2),
  AGE_181_365 NUMBER(18,2), AGE_366_730 NUMBER(18,2), AGE_OVER_730 NUMBER(18,2),
  BILL_DETAIL VARCHAR, LINE_TEXT VARCHAR, MIRO_NO VARCHAR, MAT_DOC_YEAR VARCHAR, MAT_DOC VARCHAR,
  GATE_ENTRY VARCHAR, VENDOR_INV_NO VARCHAR, VENDOR_INV_DATE DATE, VENDOR_INV_QTY NUMBER(18,3),
  VENDOR_INV_VALUE NUMBER(18,2), PO_NO VARCHAR, SCHEDULE_GROUP VARCHAR, GL_ACCOUNT VARCHAR,
  LOADED_AT TIMESTAMP_NTZ
);
grant select, insert, delete on table V2RETAIL.GOLD.CREDITORS_OPEN_ITEM to role CRM_DEV_ROLE;

-- 2026-11-28 (user: "advances ageing, tagging and pure tagging, GST nos from the GRC bill check and the SAP"):
-- per vendor, the GSTIN read from the vendor's scanned bills in FinanceHUB's GRC bill check (public.grc_check_rows:
-- latest scan_gstin, and how many bills matched SAP / differed / had no GSTIN). Loaded from FinanceHUB (first load
-- 28-Nov-2026 by hand: 832 vendors, 51,743 bills); a daily copy is a follow-up.
create table if not exists V2RETAIL.GOLD.CREDITORS_GRC_GST (
  VENDOR VARCHAR, BILL_GSTIN VARCHAR, BILLS_CHECKED NUMBER, BILLS_GST_SAME NUMBER, BILLS_GST_DIFFERENT NUMBER,
  BILLS_GST_MISSING NUMBER, BILLS_GST_CHECK_MANUALLY NUMBER, BILL_GSTIN_COUNT NUMBER, LAST_CHECKED DATE, LOADED_AT TIMESTAMP_NTZ);
-- the FinanceHUB edge function grc-gst-sf-sync (DHYANU_SVC as CRM_DEV_ROLE) replaces the rows daily
grant select, insert, delete on table V2RETAIL.GOLD.CREDITORS_GRC_GST to role CRM_DEV_ROLE;

-- 2026-12-15 (2): CREDITORS REPORT DIVISION, SUB_DIVISION and NATURE = the values in the finance creditors file
-- (09-CREDITORS-REPORT-WISE), not the SAP values. Replaces snowflake_creditors_div_map.sql (DIV only, same day).
-- 14-Dec: file vs SAP differed on DIV 5,295 / SUB-DIV 4,487 / Nature 7,623 of 16,731 lines.
-- Map GOLD.CREDITORS_FIN_MAP is loaded by deploy/load_creditors_fin_map.py (delete + insert per finance file).
-- Per attribute the view takes the vendor row (SAP_VALUE = *), else the vendor + SAP value row, else the SAP value
-- (Nature then falls back to the vendor code first digit as before). New columns SAP_DIVISION, DIVISION_SOURCE,
-- SAP_SUB_DIVISION, SUB_DIVISION_SOURCE, SAP_NATURE; NATURE_SOURCE gains FINANCE FILE. NOTE: CASHFLOW_GROUP and
-- CASHFLOW_HEAD follow NATURE on non-advance lines, so they move with it.
-- Run as DHYANU_SVC / PROGRAMMER_DEV_ROLE (sf_admin.py). No apostrophes in comments: sf_admin splits on quote counts.
-- 2026-12-15 (3): OVERDUE AGEING columns OD_AGE_GROUP, OD_NOT_DUE, OD_TOTAL, OD_1_30 .. OD_OVER_365 (PAYABLE split by OD_DAYS).
-- 2026-12-15 (4): per-document map rows (DOC_NO, POSTING_DATE) win over the vendor rows: finance splits APPS vs NON-APPS
-- per document (14-Dec: 137 DIV and 3 SUB-DIV lines). Same columns, so the V2Pulse dataset is unchanged.
-- 2026-12-15 (5): map ATTR DUE = finance DUE DATE per document (date, or DRS / HOLD / SOR / TBC); DUE_DATE and OD_DAYS
-- follow it (SAP values kept in SAP_DUE_DATE, SAP_OD_DAYS), new FIN_DUE_STATUS, DUE_DATE_SOURCE, OD_ON_HOLD.
-- ATTR EXCLUDE = documents finance left out of its file (14-Dec: 48, e.g. financier KA / SA offset pairs): not shown.

create table if not exists V2RETAIL.GOLD.CREDITORS_FIN_MAP (
  ATTR varchar,
  VENDOR varchar,
  SAP_VALUE varchar,
  FIN_VALUE varchar,
  SRC_FILE varchar,
  SRC_DATE date,
  LOADED_AT timestamp_ntz);

-- 2026-12-15 (4): document-level rows (DOC_NO + POSTING_DATE set) for lines where the file differs from the vendor pick.
alter table V2RETAIL.GOLD.CREDITORS_FIN_MAP add column if not exists DOC_NO varchar;
alter table V2RETAIL.GOLD.CREDITORS_FIN_MAP add column if not exists POSTING_DATE date;

create or replace view V2RETAIL.PULSE.V_FIN_CREDITORS copy grants as
  with fm as (select ATTR, VENDOR, SAP_VALUE, max(FIN_VALUE) FIN_VALUE from V2RETAIL.GOLD.CREDITORS_FIN_MAP
              where DOC_NO is null group by 1, 2, 3),
  fd as (select ATTR, VENDOR, DOC_NO, POSTING_DATE, max(FIN_VALUE) FIN_VALUE from V2RETAIL.GOLD.CREDITORS_FIN_MAP
         where DOC_NO is not null group by 1, 2, 3, 4),
  v as (
    select c.* exclude (NATURE, DIVISION, SUB_DIVISION, DUE_DATE, OD_DAYS),
           -- 2026-12-15 (5): due date and overdue days from the finance file DUE DATE where it differs from SAP
           coalesce(try_to_date(du.FIN_VALUE, 'YYYY-MM-DD'), c.DUE_DATE) as DUE_DATE,
           iff(try_to_date(du.FIN_VALUE, 'YYYY-MM-DD') is not null,
               datediff(day, try_to_date(du.FIN_VALUE, 'YYYY-MM-DD'), c.SNAP_DATE), c.OD_DAYS) as OD_DAYS,
           c.DUE_DATE as SAP_DUE_DATE, c.OD_DAYS as SAP_OD_DAYS,
           iff(try_to_date(du.FIN_VALUE, 'YYYY-MM-DD') is null, nullif(upper(trim(du.FIN_VALUE)), ''), null) as FIN_DUE_STATUS,
           iff(du.FIN_VALUE is not null, 'FINANCE FILE', 'SAP') as DUE_DATE_SOURCE,
           coalesce(d0.FIN_VALUE, d1.FIN_VALUE, d2.FIN_VALUE, nullif(upper(trim(c.DIVISION)), '')) as DIVISION,
           nullif(upper(trim(c.DIVISION)), '') as SAP_DIVISION,
           iff(coalesce(d0.FIN_VALUE, d1.FIN_VALUE, d2.FIN_VALUE) is not null, 'FINANCE FILE', 'SAP') as DIVISION_SOURCE,
           coalesce(s0.FIN_VALUE, s1.FIN_VALUE, s2.FIN_VALUE, nullif(upper(trim(c.SUB_DIVISION)), '')) as SUB_DIVISION,
           nullif(upper(trim(c.SUB_DIVISION)), '') as SAP_SUB_DIVISION,
           iff(coalesce(s0.FIN_VALUE, s1.FIN_VALUE, s2.FIN_VALUE) is not null, 'FINANCE FILE', 'SAP') as SUB_DIVISION_SOURCE,
           coalesce(n0.FIN_VALUE, n1.FIN_VALUE, n2.FIN_VALUE, nullif(upper(trim(c.NATURE)), ''),
                    case left(ltrim(c.VENDOR, '0'), 1) when '2' then 'TRADING' when '3' then 'CAPITAL' else 'EXPENSES' end) as NATURE,
           nullif(upper(trim(c.NATURE)), '') as SAP_NATURE,
           case when coalesce(n0.FIN_VALUE, n1.FIN_VALUE, n2.FIN_VALUE) is not null then 'FINANCE FILE'
                when nullif(trim(c.NATURE), '') is not null then 'SAP' else 'VENDOR CODE' end as NATURE_SOURCE,
           sum(c.PAYABLE) over (partition by c.SNAP_DATE, c.VENDOR) as V_PAYABLE,
           sum(c.ADVANCE) over (partition by c.SNAP_DATE, c.VENDOR) as V_ADVANCE
    from V2RETAIL.GOLD.CREDITORS_OPEN_ITEM c
    left join fd d0 on d0.ATTR = 'DIV' and d0.VENDOR = ltrim(c.VENDOR, '0') and d0.DOC_NO = ltrim(c.DOC_NO, '0') and d0.POSTING_DATE = c.POSTING_DATE
    left join fd s0 on s0.ATTR = 'SUB_DIV' and s0.VENDOR = ltrim(c.VENDOR, '0') and s0.DOC_NO = ltrim(c.DOC_NO, '0') and s0.POSTING_DATE = c.POSTING_DATE
    left join fd n0 on n0.ATTR = 'NATURE' and n0.VENDOR = ltrim(c.VENDOR, '0') and n0.DOC_NO = ltrim(c.DOC_NO, '0') and n0.POSTING_DATE = c.POSTING_DATE
    left join fd du on du.ATTR = 'DUE' and du.VENDOR = ltrim(c.VENDOR, '0') and du.DOC_NO = ltrim(c.DOC_NO, '0') and du.POSTING_DATE = c.POSTING_DATE
    left join fd xx on xx.ATTR = 'EXCLUDE' and xx.VENDOR = ltrim(c.VENDOR, '0') and xx.DOC_NO = ltrim(c.DOC_NO, '0') and xx.POSTING_DATE = c.POSTING_DATE
    left join fm d1 on d1.ATTR = 'DIV' and d1.VENDOR = ltrim(c.VENDOR, '0') and d1.SAP_VALUE = '*'
    left join fm d2 on d2.ATTR = 'DIV' and d2.VENDOR = ltrim(c.VENDOR, '0') and d2.SAP_VALUE = coalesce(upper(trim(c.DIVISION)), '')
    left join fm s1 on s1.ATTR = 'SUB_DIV' and s1.VENDOR = ltrim(c.VENDOR, '0') and s1.SAP_VALUE = '*'
    left join fm s2 on s2.ATTR = 'SUB_DIV' and s2.VENDOR = ltrim(c.VENDOR, '0') and s2.SAP_VALUE = coalesce(upper(trim(c.SUB_DIVISION)), '')
    left join fm n1 on n1.ATTR = 'NATURE' and n1.VENDOR = ltrim(c.VENDOR, '0') and n1.SAP_VALUE = '*'
    left join fm n2 on n2.ATTR = 'NATURE' and n2.VENDOR = ltrim(c.VENDOR, '0') and n2.SAP_VALUE = coalesce(upper(trim(c.NATURE)), '')
    -- 2026-12-15 (5): documents finance left out of its file (EXCLUDE rows) are not shown
    where xx.FIN_VALUE is null),
  sg as (select ltrim(LIFNR, '0') VENDOR, max(nullif(upper(trim(STCD3)), '')) SAP_GSTIN from V2RETAIL.BRONZE.LFA1 group by 1),
  ad as (select BELNR, GJAHR, VENDOR, max(ADV_GL) ADV_GL from V2RETAIL.GOLD.CREDITORS_ADV_DOC where UMSKZ = 'A' group by 1, 2, 3),
  gl as (select ltrim(SAKNR, '0') GL, max(TXT50) GL_NAME from V2RETAIL.BRONZE.SKAT
         where SPRAS in ('E', 'EN') and KTOPL = '1000' group by 1),
  a as (
    select v.*, ad.ADV_GL, ag.GL_NAME as ADV_GL_NAME,
           case when ad.ADV_GL is null then null
                when ag.GL_NAME ilike '%trade%' then 'TRADING'
                when ag.GL_NAME ilike '%capex%' or ag.GL_NAME ilike '%capital%' then 'CAPITAL'
                when ag.GL_NAME ilike '%employee%' then 'EMPLOYEE'
                else 'EXPENSES' end as ADV_TYPE,
           ap.EBELN as ADV_PO, ap.BSART as ADV_PO_TYPE, ap.ACCT_ASSIGN as ADV_PO_ACCT,
           iff(ap.MATGRP_NAME ilike 'material group%', null, ap.MATGRP_NAME) as ADV_PO_MATGRP,
           ap.PO_GL as ADV_PO_GL, pg.GL_NAME as ADV_PO_GL_NAME
    from v
    left join ad on ad.BELNR = ltrim(v.DOC_NO, '0') and ad.GJAHR = v.FISC_YEAR::varchar and ad.VENDOR = ltrim(v.VENDOR, '0')
    left join gl ag on ag.GL = ltrim(ad.ADV_GL, '0')
    left join V2RETAIL.GOLD.CREDITORS_ADV_PO ap
           on ad.ADV_GL is not null and ap.EBELN = V2RETAIL.GOLD.FN_TEXT_PO(v.LINE_TEXT) and ap.VENDOR = ltrim(v.VENDOR, '0')
    left join gl pg on pg.GL = ltrim(ap.PO_GL, '0')),
  -- 2026-12-29 (2): a KA tagged against exactly one RE (GOLD.CREDITORS_KA_SOURCE, 03_creditors_ka_source_st.sql)
  -- carries that RE details: PO, MIRO, GRN, gate entry, vendor invoice no / date. SOURCE_RE / SOURCE_RE_COUNT show it.
  k1 as (
    select a.*, ks.RE_COUNT as KS_RE_COUNT,
           iff(ks.RE_COUNT = 1 and a.ADV_GL is null, ks.SRC_RE, null) as KS_RE,
           iff(ks.RE_COUNT = 1 and a.ADV_GL is null, ks.SRC_MIRO, null) as KS_MIRO,
           iff(ks.RE_COUNT = 1 and a.ADV_GL is null, ks.SRC_PO, null) as KS_PO,
           iff(ks.RE_COUNT = 1 and a.ADV_GL is null, ks.SRC_GRN, null) as KS_GRN,
           iff(ks.RE_COUNT = 1 and a.ADV_GL is null, ks.SRC_GRN_YEAR, null) as KS_GRN_YEAR,
           iff(ks.RE_COUNT = 1 and a.ADV_GL is null, ks.SRC_GATE_ENTRY, null) as KS_GATE_ENTRY,
           iff(ks.RE_COUNT = 1 and a.ADV_GL is null, ks.SRC_INV_NO, null) as KS_INV_NO,
           iff(ks.RE_COUNT = 1 and a.ADV_GL is null, ks.SRC_INV_DATE, null) as KS_INV_DATE
    from a
    left join V2RETAIL.GOLD.CREDITORS_KA_SOURCE ks
           on a.DOC_TYPE = 'KA' and ks.VENDOR = ltrim(a.VENDOR, '0') and ks.KA_DOC = ltrim(a.DOC_NO, '0')
          and ks.KA_YEAR = a.FISC_YEAR::varchar)
  select v.* exclude (V_PAYABLE, V_ADVANCE, PO_NO, MIRO_NO, MAT_DOC_YEAR, MAT_DOC, GATE_ENTRY, VENDOR_INV_NO, VENDOR_INV_DATE,
                      KS_RE_COUNT, KS_RE, KS_MIRO, KS_PO, KS_GRN, KS_GRN_YEAR, KS_GATE_ENTRY, KS_INV_NO, KS_INV_DATE),
         -- 2026-12-29: one PO column. PO_NO = the SAP PO (MIRO invoices), else the PO read from an advance text
         -- (ADV_PO), else (KA) the PO of its source RE. The SAP value alone stays as SAP_PO_NO.
         coalesce(nullif(trim(v.PO_NO), ''), v.ADV_PO, v.KS_PO) as PO_NO, v.PO_NO as SAP_PO_NO,
         coalesce(v.KS_MIRO, v.MIRO_NO) as MIRO_NO,          -- SAP puts the document no itself here on KA lines
         coalesce(nullif(trim(v.MAT_DOC), ''), v.KS_GRN) as MAT_DOC,
         iff(nullif(trim(v.MAT_DOC), '') is not null, v.MAT_DOC_YEAR, v.KS_GRN_YEAR) as MAT_DOC_YEAR,
         coalesce(nullif(trim(v.GATE_ENTRY), ''), v.KS_GATE_ENTRY) as GATE_ENTRY,
         coalesce(nullif(trim(v.VENDOR_INV_NO), ''), v.KS_INV_NO) as VENDOR_INV_NO,
         coalesce(v.VENDOR_INV_DATE, v.KS_INV_DATE) as VENDOR_INV_DATE,
         v.KS_RE as SOURCE_RE, v.KS_RE_COUNT as SOURCE_RE_COUNT,
         iff(v.KS_RE is not null, 'SOURCE RE OF THE KA', 'SAP') as DETAIL_FROM,
         -- 60-day sale-through of the bill GRN, trading only (GOLD.CREDITORS_BILL_ST = FinanceHUB formula, 40 pct line).
         -- Units and sold (merchandise only, KPI_*) are counted once per GRN per date, so the ratio measure is not doubled
         -- when two open lines share a GRN; GRNs without a 60-day figure and discounting partners are left out.
         iff(v.NATURE = 'TRADING', bs.GRN_DATE, null) as ST_GRN_DATE,
         iff(v.NATURE = 'TRADING', bs.ST_DAYS, null) as ST_DAYS,
         iff(v.NATURE = 'TRADING', bs.ST_PCT_60, null) as ST_PCT_60,
         -- discounting partners (M1, Kredx, ABCL, Ujjivan, SMFG) hold financed bills, not goods: not rated
         case when v.NATURE <> 'TRADING' then null
              when ltrim(v.VENDOR, '0') in ('203083', '203374', '203954', '203907', '204030', '204172') then 'DISCOUNTING PARTNER'
              when bs.ST_BAND is not null then bs.ST_BAND
              when v.DOC_TYPE = 'KA' and v.KS_RE_COUNT > 1 then 'KA TAGGED TO 2+ REs'
              when coalesce(nullif(trim(v.MAT_DOC), ''), v.KS_GRN) is not null then 'NO SALE DATA'
              else 'NO GRN' end as ST_BAND,
         case when v.NATURE <> 'TRADING' or ltrim(v.VENDOR, '0') in ('203083', '203374', '203954', '203907', '204030', '204172') then null
              when coalesce(v.CR_DAYS, 0) < 60 then 'CR TERM UNDER 60 DAYS' else 'CR TERM 60+ DAYS' end as ST_TERM,
         iff(v.NATURE = 'TRADING' and bs.KPI_SOLD_60 is not null
             and ltrim(v.VENDOR, '0') not in ('203083', '203374', '203954', '203907', '204030', '204172')
             and row_number() over (partition by v.SNAP_DATE, bs.GRN, bs.GRN_YEAR order by v.PAYABLE desc, v.DOC_NO) = 1,
             bs.KPI_UNITS, 0) as ST_UNITS,
         iff(v.NATURE = 'TRADING' and bs.KPI_SOLD_60 is not null
             and ltrim(v.VENDOR, '0') not in ('203083', '203374', '203954', '203907', '204030', '204172')
             and row_number() over (partition by v.SNAP_DATE, bs.GRN, bs.GRN_YEAR order by v.PAYABLE desc, v.DOC_NO) = 1,
             bs.KPI_SOLD_60, 0) as ST_SOLD_60,
         -- On track at due date (29-Dec-2026): the bill GRN 60-day percent on the day before the due date (sales known
         -- that morning; GOLD.CREDITORS_BILL_ST_DAY), against the FinanceHUB target for that age: none under day 30 (too
         -- early, pays on terms), 15 to 29 pct for days 30-44, 30 to 39.33 pct for days 45-59, 40 pct from day 60.
         -- Not due yet: the percent so far against the target for today. Trading only, discounting partners not rated.
         iff(v.NATURE = 'TRADING' and ltrim(v.VENDOR, '0') not in ('203083', '203374', '203954', '203907', '204030', '204172') and bs.GRN is not null and v.DUE_DATE is not null, iff(v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO), datediff(day, bs.GRN_DATE, v.DUE_DATE), (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1)), null) as ST_DUE_AGE,
         iff(v.NATURE = 'TRADING' and ltrim(v.VENDOR, '0') not in ('203083', '203374', '203954', '203907', '204030', '204172') and bs.GRN is not null and v.DUE_DATE is not null and iff(v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO), datediff(day, bs.GRN_DATE, v.DUE_DATE), (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1)) >= 30, bd.ST_PCT, null) as ST_DUE_PCT,
         iff(v.NATURE = 'TRADING' and ltrim(v.VENDOR, '0') not in ('203083', '203374', '203954', '203907', '204030', '204172') and bs.GRN is not null and v.DUE_DATE is not null,
             case when iff(v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO), datediff(day, bs.GRN_DATE, v.DUE_DATE), (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1)) < 30 then null when iff(v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO), datediff(day, bs.GRN_DATE, v.DUE_DATE), (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1)) < 45 then round(40 * (0.375 + (iff(v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO), datediff(day, bs.GRN_DATE, v.DUE_DATE), (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1)) - 30) * 0.025), 2)
                   else round(40 * least(iff(v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO), datediff(day, bs.GRN_DATE, v.DUE_DATE), (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1)), 60) / 60, 2) end, null) as ST_DUE_TARGET,
         case when not (v.NATURE = 'TRADING' and ltrim(v.VENDOR, '0') not in ('203083', '203374', '203954', '203907', '204030', '204172')) then null
              when bs.GRN is null then 'NO GRN SALE-THROUGH (SEE ST BAND)'
              when v.DUE_DATE is null then 'NO DUE DATE'
              when datediff(day, bs.GRN_DATE, v.DUE_DATE) < 30 then 'TOO EARLY AT DUE (DUE BEFORE DAY 30)'
              when not (v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO)) and (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1) < 30 then 'NOT DUE YET (UNDER 30 DAYS)'
              when bd.ST_PCT is null then 'NO 60-DAY DATA YET'
              when v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO) and bd.ST_PCT >= case when iff(v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO), datediff(day, bs.GRN_DATE, v.DUE_DATE), (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1)) < 30 then null when iff(v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO), datediff(day, bs.GRN_DATE, v.DUE_DATE), (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1)) < 45 then round(40 * (0.375 + (iff(v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO), datediff(day, bs.GRN_DATE, v.DUE_DATE), (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1)) - 30) * 0.025), 2)
                   else round(40 * least(iff(v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO), datediff(day, bs.GRN_DATE, v.DUE_DATE), (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1)), 60) / 60, 2) end then 'ON TRACK AT DUE DATE'
              when v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO) then 'BEHIND AT DUE DATE'
              when bd.ST_PCT >= case when iff(v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO), datediff(day, bs.GRN_DATE, v.DUE_DATE), (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1)) < 30 then null when iff(v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO), datediff(day, bs.GRN_DATE, v.DUE_DATE), (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1)) < 45 then round(40 * (0.375 + (iff(v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO), datediff(day, bs.GRN_DATE, v.DUE_DATE), (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1)) - 30) * 0.025), 2)
                   else round(40 * least(iff(v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO), datediff(day, bs.GRN_DATE, v.DUE_DATE), (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1)), 60) / 60, 2) end then 'ON TRACK SO FAR (NOT DUE YET)'
              else 'BEHIND SO FAR (NOT DUE YET)' end as ST_DUE_BAND,
         iff(v.ADV_GL is not null, 'A', null) as SPL_GL,
         iff(v.ADV_GL is not null, v.ADV_TYPE, v.NATURE) as CASHFLOW_GROUP,
         iff(v.ADV_GL is not null, coalesce(v.ADV_PO_GL_NAME, v.ADV_PO_MATGRP, v.ADV_GL_NAME), v.NATURE) as CASHFLOW_HEAD,
         case when v.ADV_GL is null then null when v.ADV_PO_GL is not null then 'PO GL'
              when v.ADV_PO_MATGRP is not null then 'PO MATERIAL GROUP' else 'ADVANCE GL' end as CASHFLOW_HEAD_FROM,
         iff(v.NET_CREDITORS < 0, 'PAYABLE', 'ADVANCE') as BALANCE_SIDE,
         coalesce(v.FIN_DUE_STATUS, iff(v.OD_DAYS > 0, 'OVERDUE', 'NOT DUE')) as DUE_STATUS,
         -- 2026-12-15 (3) OVERDUE AGEING tab: payable split by days past the due date (OD_DAYS)
         -- 2026-12-15 (5) lines whose finance DUE DATE is DRS / HOLD / SOR / TBC get their own group and OD_ON_HOLD
         case when v.FIN_DUE_STATUS is not null then 'X ' || v.FIN_DUE_STATUS
              when coalesce(v.OD_DAYS, 0) <= 0 then '0 NOT DUE' when v.OD_DAYS <= 30 then '1 OD 1-30'
              when v.OD_DAYS <= 60 then '2 OD 31-60' when v.OD_DAYS <= 90 then '3 OD 61-90'
              when v.OD_DAYS <= 180 then '4 OD 91-180' when v.OD_DAYS <= 365 then '5 OD 181-365'
              else '6 OD OVER 365' end as OD_AGE_GROUP,
         iff(v.FIN_DUE_STATUS is null and coalesce(v.OD_DAYS, 0) <= 0, v.PAYABLE, 0) as OD_NOT_DUE,
         iff(v.FIN_DUE_STATUS is null and v.OD_DAYS > 0, v.PAYABLE, 0) as OD_TOTAL,
         iff(v.FIN_DUE_STATUS is null and v.OD_DAYS between 1 and 30, v.PAYABLE, 0) as OD_1_30,
         iff(v.FIN_DUE_STATUS is null and v.OD_DAYS between 31 and 60, v.PAYABLE, 0) as OD_31_60,
         iff(v.FIN_DUE_STATUS is null and v.OD_DAYS between 61 and 90, v.PAYABLE, 0) as OD_61_90,
         iff(v.FIN_DUE_STATUS is null and v.OD_DAYS between 91 and 180, v.PAYABLE, 0) as OD_91_180,
         iff(v.FIN_DUE_STATUS is null and v.OD_DAYS between 181 and 365, v.PAYABLE, 0) as OD_181_365,
         iff(v.FIN_DUE_STATUS is null and v.OD_DAYS > 365, v.PAYABLE, 0) as OD_OVER_365,
         iff(v.FIN_DUE_STATUS is not null, v.PAYABLE, 0) as OD_ON_HOLD,
         to_char(max(v.LOADED_AT) over (), 'DD-Mon-YYYY HH24:MI') || ' IST' as LAST_REFRESHED,
         iff(v.ADVANCE > 0, v.AGE_0_30, 0) as ADV_AGE_0_30, iff(v.ADVANCE > 0, v.AGE_31_60, 0) as ADV_AGE_31_60,
         iff(v.ADVANCE > 0, v.AGE_61_120, 0) as ADV_AGE_61_120, iff(v.ADVANCE > 0, v.AGE_121_180, 0) as ADV_AGE_121_180,
         iff(v.ADVANCE > 0, v.AGE_181_365, 0) as ADV_AGE_181_365, iff(v.ADVANCE > 0, v.AGE_366_730, 0) as ADV_AGE_366_730,
         iff(v.ADVANCE > 0, v.AGE_OVER_730, 0) as ADV_AGE_OVER_730,
         v.V_PAYABLE as VENDOR_PAYABLE, v.V_ADVANCE as VENDOR_ADVANCE,
         case when v.V_ADVANCE > 0 and v.V_PAYABLE > 0 and abs(v.V_ADVANCE - v.V_PAYABLE) <= 100 then 'PURE TAGGING'
              when v.V_ADVANCE > 0 and v.V_PAYABLE > 0 then 'TAGGED'
              when v.V_ADVANCE > 0 then 'ADVANCE ONLY' else 'PAYABLE ONLY' end as TAG_STATUS,
         iff(v.ADVANCE > 0 and v.V_ADVANCE > 0, round(v.ADVANCE * least(v.V_ADVANCE, v.V_PAYABLE) / v.V_ADVANCE, 2), 0) as TAGGED_ADV,
         iff(v.ADVANCE > 0 and v.V_ADVANCE > 0, v.ADVANCE - round(v.ADVANCE * least(v.V_ADVANCE, v.V_PAYABLE) / v.V_ADVANCE, 2), 0) as UNTAGGED_ADV,
         iff(v.ADVANCE > 0 and v.V_PAYABLE > 0 and abs(v.V_ADVANCE - v.V_PAYABLE) <= 100, v.ADVANCE, 0) as PURE_TAG_ADV,
         iff(v.V_ADVANCE > 0 and v.V_PAYABLE > 0 and abs(v.V_ADVANCE - v.V_PAYABLE) <= 100, v.VENDOR, null) as PURE_TAG_VENDOR,
         iff(v.V_ADVANCE > 0 and v.V_PAYABLE > 0 and abs(v.V_ADVANCE - v.V_PAYABLE) > 100, v.VENDOR, null) as TAG_VENDOR,
         iff(v.V_ADVANCE > 0 and v.V_PAYABLE > 0 and abs(v.V_ADVANCE - v.V_PAYABLE) <= 100, v.DOC_NO, null) as PURE_TAG_DOC,
         iff(v.V_ADVANCE > 0 and v.V_PAYABLE > 0 and abs(v.V_ADVANCE - v.V_PAYABLE) > 100, v.DOC_NO, null) as TAG_DOC,
         iff(v.ADVANCE > 0 and v.V_PAYABLE > 0 and abs(v.V_ADVANCE - v.V_PAYABLE) > 100, v.ADVANCE, 0) as TAG_ADV,
         sg.SAP_GSTIN, g.BILL_GSTIN, g.BILLS_CHECKED, g.BILLS_GST_SAME, g.BILLS_GST_DIFFERENT, g.BILLS_GST_MISSING,
         g.BILLS_GST_CHECK_MANUALLY, g.LAST_CHECKED as GST_LAST_CHECKED,
         case when sg.SAP_GSTIN is null then 'NO GSTIN IN SAP'
              when g.VENDOR is null then 'NOT IN GRC CHECK'
              when g.BILL_GSTIN is null then 'NO GSTIN ON BILL'
              when g.BILL_GSTIN = sg.SAP_GSTIN then 'MATCH' else 'DIFFERENT' end as GST_STATUS
  from k1 v
  left join V2RETAIL.GOLD.CREDITORS_BILL_ST bs
         on bs.GRN = coalesce(nullif(ltrim(trim(v.MAT_DOC), '0'), ''), v.KS_GRN)
        and bs.GRN_YEAR = iff(nullif(trim(v.MAT_DOC), '') is not null, trim(v.MAT_DOC_YEAR), v.KS_GRN_YEAR)
  left join V2RETAIL.GOLD.CREDITORS_BILL_ST_DAY bd
         on bd.GRN = bs.GRN and bd.GRN_YEAR = bs.GRN_YEAR and bd.DAY_NO = least(60, iff(v.DUE_DATE <= dateadd(day, 1, bs.SALES_TO), datediff(day, bs.GRN_DATE, v.DUE_DATE), (datediff(day, bs.GRN_DATE, bs.SALES_TO) + 1)))
  left join sg on sg.VENDOR = ltrim(v.VENDOR, '0')
  left join V2RETAIL.GOLD.CREDITORS_GRC_GST g on g.VENDOR = ltrim(v.VENDOR, '0');

grant select on view V2RETAIL.PULSE.V_FIN_CREDITORS to role PULSE_SVC_ROLE;
