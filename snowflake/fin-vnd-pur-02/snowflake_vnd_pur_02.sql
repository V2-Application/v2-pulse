-- 02-VND-PUR-DATE-WISE-INV-WISE-GST-INPUT on V2Pulse with the page set of finance file
-- \\file\01-CENTRAL- REPORTS\01-DAILY\28-FINANCE-REPORT\07-snowflake\02-VND-INV\02-VND-PUR-DATE-WISE-INV-WISE-GST-INPUT-REPORT-<date>.xlsb
-- (LOB-DIV, VND-STATE, VND, VND-INV-CLEARED, VND-INV-UNCLEARED-CRD., VND-INV-UNCLEARED-ADV), 2026-12-23 (user OK).
-- Part 2 of 2: run as PROGRAMMER_DEV_ROLE after part 1 (snowflake_vnd_pur_02_src.sql, CRM_DEV_ROLE).
--   python sf_admin.py --user DHYANU_SVC --role PROGRAMMER_DEV_ROLE --run snowflake_vnd_pur_02.sql
--
-- V2Pulse gives a report one dataset, so GOLD.MIS_VND_PUR_02 holds two kinds of rows, and every page filters on KIND:
--   KIND DW     = the date-wise purchase rows the 02 report already showed (GRC date x vendor invoice x store), now also
--                 split by LOB / DIV (MC master) for the LOB-DIV page. Source GOLD.GST_IN_VND_RAW (SAP ZMM_VND_PUR,
--                 VM job about 05:55 IST). Same figures as GOLD.MIS_GST_IN_VND_DW, which stays as it is.
--   KIND LEDGER = one row per vendor bill / payment item, all vendors, all dates: finance 3 ledger tabs. Source
--                 CRM_SILVER.GST_INPUT_REPORT (nightly 05:25 IST) through the part-1 view. TAB: CLEARED = STATUS
--                 CLEARED; UNCLEARED-CRD. = UNCLEARED with TTL_INV >= 0; UNCLEARED-ADV = UNCLEARED with TTL_INV < 0.
--                 Columns as finance: INV DT = PI_DATE (bill date), GRC DT = GRC_DATE, PI DT = POSTING_DATE,
--                 INVOICE QTY / VAL = PUR-FI QTY / VAL, ADJUSTMNT VAL = DEDUCTION. Values exactly as Silver (finance
--                 file matched Silver on 197,610 of 197,618 cleared rows); NOT the SAP-corrected GOLD.FIN_GST_INPUT_INV.
-- Refresh: task T_PULSE_VND_PUR_02 at 06:40 and 09:40 IST (stage table, then swap; an empty or half-size source keeps
-- the old table). Idempotent.

create table if not exists V2RETAIL.GOLD.MIS_VND_PUR_02 (
  KIND VARCHAR, TAB VARCHAR, GRC_DATE DATE, VND_CD VARCHAR, VND_NM VARCHAR, VND_CITY VARCHAR, VND_STATE VARCHAR,
  VND_GST_NO VARCHAR, INV_NO VARCHAR, INV_DT DATE, GRC_TM VARCHAR, PI_DT DATE, PI_TM VARCHAR, PI_DOC VARCHAR,
  ST_CD VARCHAR, ST_NM VARCHAR, ST_STATE VARCHAR, SEG VARCHAR, DIV VARCHAR,
  PO_NO VARCHAR, PO_DT DATE, PAY_DT DATE, PAY_DOC VARCHAR, DOC_TYPE VARCHAR, CRN_DT DATE, CRN_NO VARCHAR,
  CREDIT_DAYS VARCHAR, REMARKS VARCHAR, STATUS VARCHAR,
  PO_Q NUMBER(20,3), PO_V NUMBER(20,2), MM_Q NUMBER(20,3), MM_V NUMBER(20,2), FI_Q NUMBER(20,3), FI_V NUMBER(20,2),
  DIFF_Q NUMBER(20,3), DIFF_V NUMBER(20,2), PAY_V NUMBER(20,2), CRN_V NUMBER(20,2), ADJ_V NUMBER(20,2),
  IGST NUMBER(20,2), CGST NUMBER(20,2), SGST NUMBER(20,2), ISD_CGST NUMBER(20,2), ISD_SGST NUMBER(20,2),
  ISD_IGST NUMBER(20,2), ISD NUMBER(20,2), TOT_TAX NUMBER(20,2), INV_VAL NUMBER(20,2), TAX_RATE NUMBER(9,2),
  TDS NUMBER(20,2), LAST_REFRESHED VARCHAR);

create or replace procedure V2RETAIL.GOLD.SP_REFRESH_VND_PUR_02()
returns varchar
language sql
execute as owner
as
$$
declare
  n integer;
  m integer;
  o integer;
begin
  select count(*) into :n from V2RETAIL.CRM_SILVER.V_GST_INPUT_REPORT_FOR_PULSE;
  select count(*) into :m from V2RETAIL.GOLD.GST_IN_VND_RAW;
  select count(*) into :o from V2RETAIL.GOLD.MIS_VND_PUR_02 where KIND = 'LEDGER';
  if (n = 0 or m = 0 or n < o / 2) then
    return 'VND PUR 02: a source is empty or the ledger halved (' || n || ' vs ' || o || '), table kept';
  end if;

  create or replace table V2RETAIL.GOLD.MIS_VND_PUR_02__STG like V2RETAIL.GOLD.MIS_VND_PUR_02;

  -- DW rows: as GOLD.MIS_GST_IN_VND_DW (SP_REFRESH_GST_INPUT), plus LOB / DIV from the MC master then the article master
  insert into V2RETAIL.GOLD.MIS_VND_PUR_02__STG (KIND, GRC_DATE, VND_CD, VND_NM, VND_CITY, VND_STATE, VND_GST_NO, INV_NO,
         INV_DT, GRC_TM, PI_DT, PI_TM, PI_DOC, ST_CD, ST_NM, ST_STATE, SEG, DIV, MM_Q, MM_V, FI_Q, FI_V, DIFF_Q, DIFF_V,
         IGST, CGST, SGST, ISD_CGST, ISD_SGST, ISD_IGST, ISD, TOT_TAX, INV_VAL, TAX_RATE, LAST_REFRESHED)
    with z as (select ltrim(MATKL, '0') as MC, mode(nullif(trim(SEG), '')) as SEG, mode(nullif(trim(DIVISION), '')) as DIV
               from V2RETAIL.GOLD.ZMC_MASTER where nullif(MATKL, '') is not null group by 1),
    a as (select ltrim(MC_CODE, '0') as MC, mode(SEG) as SEG, mode(DIV) as DIV
          from V2RETAIL.SILVER.V_VAR_ARTICLE_MASTER where nullif(MC_CODE, '') is not null group by 1),
    mc as (select coalesce(z.MC, a.MC) as MC, coalesce(z.SEG, a.SEG) as SEG, coalesce(z.DIV, a.DIV) as DIV
           from z full outer join a on a.MC = z.MC),
    r as (select v.*, nvl(mc.SEG, 'NA') as SG, nvl(mc.DIV, 'NA') as DV
          from V2RETAIL.GOLD.GST_IN_VND_RAW v left join mc on mc.MC = ltrim(v.MATKL, '0'))
    select 'DW', r.GRC_DATE, r.VND_CD, max(r.VND_NM), max(r.VND_CITY), max(r.VND_STATE), max(r.VND_GST_NO), r.INV_NO,
           max(r.INV_DATE), max(r.GRC_TIME), max(r.IR_DATE), max(r.IR_TIME), max(r.PI_DOC),
           r.ST_CD, max(r.ST_NM), max(r.ST_STATE), r.SG, r.DV,
           sum(r.MM_Q), sum(r.MM_V), sum(r.FI_Q), sum(r.FI_V), sum(r.MM_Q) - sum(r.FI_Q), sum(r.MM_V) - sum(r.FI_V),
           sum(r.IGST), sum(r.CGST), sum(r.SGST), sum(r.ISD_CGST), sum(r.ISD_SGST), sum(r.ISD_IGST),
           sum(r.ISD_IGST + r.ISD_CGST + r.ISD_SGST),
           sum(r.IGST + r.CGST + r.SGST + r.ISD_IGST + r.ISD_CGST + r.ISD_SGST),
           sum(r.FI_V + r.IGST + r.CGST + r.SGST + r.ISD_IGST + r.ISD_CGST + r.ISD_SGST),
           max(r.TAX_RATE),
           (select to_char(max(LOADED_AT), 'DD-Mon-YYYY HH24:MI') || ' IST' from V2RETAIL.GOLD.GST_IN_VND_RAW)
    from r
    group by r.GRC_DATE, r.VND_CD, r.INV_NO, r.ST_CD, r.SG, r.DV;

  -- LEDGER rows: finance VND-INV-CLEARED / -UNCLEARED-CRD. / -UNCLEARED-ADV, values as Silver
  insert into V2RETAIL.GOLD.MIS_VND_PUR_02__STG (KIND, TAB, GRC_DATE, VND_CD, VND_NM, VND_CITY, VND_STATE, VND_GST_NO,
         INV_NO, INV_DT, PI_DT, PI_DOC, ST_CD, ST_NM, ST_STATE, PO_NO, PO_DT, PAY_DT, PAY_DOC, DOC_TYPE, CRN_DT, CRN_NO,
         CREDIT_DAYS, REMARKS, STATUS, PO_Q, PO_V, MM_Q, MM_V, FI_Q, FI_V, DIFF_Q, DIFF_V, PAY_V, CRN_V, ADJ_V,
         IGST, CGST, SGST, ISD_CGST, ISD_SGST, ISD_IGST, ISD, TOT_TAX, INV_VAL, TAX_RATE, TDS, LAST_REFRESHED)
    select 'LEDGER',
           case when g.STATUS = 'CLEARED' then 'VND-INV-CLEARED'
                when nvl(g.TTL_INV, 0) >= 0 then 'VND-INV-UNCLEARED-CRD.' else 'VND-INV-UNCLEARED-ADV' end,
           try_to_date(g.GRC_DATE), ltrim(g.VENDOR_CODE, '0'), g.VENDOR_NAME, g.VND_CITY, g.VND_STATE, g.VND_GST_NO,
           g.BILL_NO, try_to_date(g.PI_DATE), try_to_date(g.POSTING_DATE), g.PI_NO, g.ST_CD, g.ST_NM, g.ST_STATE,
           g.PO_NO, try_to_date(g.PO_DATE), try_to_date(g.PAY_DATE), g.PAY_DOC,
           iff(g.DOC_TYPE = 'On-Account' and zpa.BELNR is not null, 'Advance', g.DOC_TYPE), try_to_date(g.CR_NOTE_DATE),
           g.CR_NOTE_NO, to_varchar(g.CREDIT_DAYS), g.REMARKS, g.STATUS,
           g.PO_QTY, g.PO_VALUE, g.MM_GRC_QTY, g.MM_GRC_VAL, g.FI_PI_QTY, g.FI_PI_VAL, g.DIFF_QTY, g.DIFF_VAL,
           g.NET_PAY_AMT, g.CR_NOTE_VAL, g.DEDUCTION, g.IGST, g.CGST, g.SGST, g.ISD_CGST, g.ISD_SGST, g.ISD_IGST,
           nvl(g.ISD_CGST, 0) + nvl(g.ISD_SGST, 0) + nvl(g.ISD_IGST, 0), g.TOT_TAX, g.TTL_INV, g.TAX_PCT, g.TDS,
           to_char(convert_timezone('Asia/Kolkata', current_timestamp()), 'DD-Mon-YYYY HH24:MI') || ' IST'
    from V2RETAIL.CRM_SILVER.V_GST_INPUT_REPORT_FOR_PULSE g
    -- 2026-12-24 (user OK): an open ZP with special G/L A in BSIK is an advance, so DOC-TYPE says Advance there,
    -- not Silver's On-Account. Only those lines change; every other row keeps Silver's DOC_TYPE.
    left join (select distinct BELNR, ltrim(VENDOR_CODE, '0') as VND from V2RETAIL.CRM_BRONZE.VW_BSIK_OPEN
               where DOC_TYPE = 'ZP' and SPECIAL_GL = 'A') zpa
      on zpa.BELNR = g.PI_NO and zpa.VND = ltrim(g.VENDOR_CODE, '0');

  alter table V2RETAIL.GOLD.MIS_VND_PUR_02 swap with V2RETAIL.GOLD.MIS_VND_PUR_02__STG;
  drop table if exists V2RETAIL.GOLD.MIS_VND_PUR_02__STG;
  select count(*) into :o from V2RETAIL.GOLD.MIS_VND_PUR_02 where KIND = 'DW';
  return 'VND PUR 02: ledger ' || n || ', date-wise ' || o;
end;
$$;

-- V2Pulse reads this (plain select; the procedure swaps the GOLD table under the name).
-- RPT_DATE (2026-12-23 fix): the one date filter of the report. V2Pulse keeps a picked filter when the viewer changes
-- page, so a GRC DT filter from the VND pages emptied the ledger tabs. RPT_DATE = GRC DT on DW rows, PI DT on LEDGER rows.
create or replace view V2RETAIL.PULSE.V_FIN_VND_PUR_02 copy grants as
  select g.*, iff(g.KIND = 'LEDGER', g.PI_DT, g.GRC_DATE) as RPT_DATE from V2RETAIL.GOLD.MIS_VND_PUR_02 g;
grant select on view V2RETAIL.PULSE.V_FIN_VND_PUR_02 to role PULSE_SVC_ROLE;

create or replace task V2RETAIL.GOLD.T_PULSE_VND_PUR_02
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 40 6,9 * * * Asia/Kolkata'
  as call V2RETAIL.GOLD.SP_REFRESH_VND_PUR_02();
alter task V2RETAIL.GOLD.T_PULSE_VND_PUR_02 resume;

call V2RETAIL.GOLD.SP_REFRESH_VND_PUR_02();
