-- VND-PUR GST INPUT GAP report (finance file VND-PUR-DATE-WISE-INV-WISE-GST-INPUT-(MTD)-GAP-REPORT), 2026-12-22.
-- Article lines of vendor purchases where the goods receipt (MM, GRC) and the purchase invoice (FI, PI) differ:
--   PI PENDING  GRC posted, no PI yet
--   SHORT GRC   PI posted, DIFF = MM - FI below 0 (the bill is more than the GRC value)
--   SHORT PI    PI posted, DIFF above 0 (the bill is less than the GRC value)
-- Source: SAP ZMM_VND_PUR article lines, written by the VM job gst_input_gold.py (same calls as GST_IN_VND_RAW)
-- into GOLD.GST_IN_VND_GAP_RAW, one GRC day replaced at a time. This script: raw table, procedure, PULSE view.
-- Run with sf_admin.py as DHYANU_SVC / PROGRAMMER_DEV_ROLE. Idempotent.

create table if not exists V2RETAIL.GOLD.GST_IN_VND_GAP_RAW (
  GRC_DATE DATE, GRC_TIME VARCHAR, IR_DATE DATE, IR_TIME VARCHAR, PI_DOC VARCHAR, INV_DATE DATE, INV_NO VARCHAR,
  VND_CD VARCHAR, VND_NM VARCHAR, VND_CITY VARCHAR, VND_STATE VARCHAR, VND_GST_NO VARCHAR,
  ST_CD VARCHAR, ST_NM VARCHAR, ST_STATE VARCHAR, PO_NO VARCHAR, GL_CD VARCHAR, GL_NM VARCHAR,
  MATKL VARCHAR, ART_CD VARCHAR, ART_DESC VARCHAR,
  MM_Q NUMBER(18,3), MM_V NUMBER(18,2), FI_Q NUMBER(18,3), FI_V NUMBER(18,2),
  IGST NUMBER(18,2), CGST NUMBER(18,2), SGST NUMBER(18,2), ISD_IGST NUMBER(18,2), ISD_CGST NUMBER(18,2), ISD_SGST NUMBER(18,2),
  TAX_RATE NUMBER(9,2), LOADED_AT TIMESTAMP_NTZ);
grant select, insert, delete on table V2RETAIL.GOLD.GST_IN_VND_GAP_RAW to role CRM_DEV_ROLE;

create or replace procedure V2RETAIL.GOLD.SP_REFRESH_VND_PUR_GAP()
returns varchar
language sql
execute as owner
as
$$
declare
  n integer;
  -- An article line with a PI is shown when abs(MM - FI) value >= cutoff (Rs) or the qty differs. Finance 29-Nov-2026 file:
  -- it hides up to Rs 62.56 and shows from Rs 77.44 (exact figure not known), so 63 never hides a line finance shows.
  cutoff number(10,2) := 63;
begin
  select count(*) into :n from V2RETAIL.GOLD.GST_IN_VND_GAP_RAW;
  create or replace table V2RETAIL.GOLD.MIS_VND_PUR_GAP__STG as
    with mc as (select ltrim(MATKL, '0') as MC, mode(nullif(trim(SEG), '')) as SEG, mode(nullif(trim(DIVISION), '')) as DIV,
                       mode(nullif(trim(SUB_DIVISION), '')) as SUB_DIV, mode(nullif(trim(MAJ_CAT), '')) as MJ
                from V2RETAIL.GOLD.ZMC_MASTER where nullif(MATKL, '') is not null group by 1),
    r as (select g.*, nvl(g.MM_Q, 0) - nvl(g.FI_Q, 0) as DQ, nvl(g.MM_V, 0) - nvl(g.FI_V, 0) as DV,
                 nvl(g.IGST, 0) + nvl(g.CGST, 0) + nvl(g.SGST, 0) + nvl(g.ISD_IGST, 0) + nvl(g.ISD_CGST, 0) + nvl(g.ISD_SGST, 0) as TT
          from V2RETAIL.GOLD.GST_IN_VND_GAP_RAW g)
    select r.GRC_DATE, r.GRC_TIME as GRC_TM, r.IR_DATE as PI_DT, r.IR_TIME as PI_TM, nullif(r.PI_DOC, '') as PI_DOC,
           r.INV_DATE as INV_DT, r.INV_NO, r.VND_CD || ' | ' || r.INV_NO as INV_KEY, r.VND_CD, r.VND_NM, r.VND_CITY, r.VND_STATE, r.VND_GST_NO,
           r.ST_CD, r.ST_NM, r.ST_STATE, r.PO_NO, r.GL_CD, r.GL_NM,
           nvl(m.SEG, 'NA') as SEG, nvl(m.DIV, 'NA') as DIV, nvl(m.SUB_DIV, 'NA') as SUB_DIV, nvl(m.MJ, 'NA') as MJ,
           r.MATKL as MC_CD, r.ART_CD, r.ART_DESC,
           r.MM_Q, r.MM_V, r.FI_Q, r.FI_V, r.DQ as DIFF_Q, r.DV as DIFF_V,
           r.IGST, r.CGST, r.SGST, r.ISD_CGST, r.ISD_SGST, r.ISD_IGST, r.TT as TOT_TAX, nvl(r.FI_V, 0) + r.TT as INV_VAL, r.TAX_RATE,
           case when nullif(r.PI_DOC, '') is null then 'PI PENDING'
                when r.DV < 0 or (r.DV = 0 and r.DQ < 0) then 'SHORT GRC'
                else 'SHORT PI' end as REMARKS,
           iff(nullif(r.PI_DOC, '') is null,
               datediff(day, r.GRC_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date), null) as PENDING_DAYS,
           r.LOADED_AT
    from r left join mc m on m.MC = ltrim(r.MATKL, '0')
    where nullif(r.PI_DOC, '') is null or abs(r.DV) >= :cutoff or abs(r.DQ) >= 0.001;
  create table if not exists V2RETAIL.GOLD.MIS_VND_PUR_GAP like V2RETAIL.GOLD.MIS_VND_PUR_GAP__STG;
  alter table V2RETAIL.GOLD.MIS_VND_PUR_GAP swap with V2RETAIL.GOLD.MIS_VND_PUR_GAP__STG;
  select count(*) into :n from V2RETAIL.GOLD.MIS_VND_PUR_GAP;
  return 'VND PUR GAP: ' || n || ' article lines';
end;
$$;
grant usage on procedure V2RETAIL.GOLD.SP_REFRESH_VND_PUR_GAP() to role CRM_DEV_ROLE;

call V2RETAIL.GOLD.SP_REFRESH_VND_PUR_GAP();

create or replace view V2RETAIL.PULSE.V_MIS_VND_PUR_GAP copy grants as
  select g.*, (select to_char(max(LOADED_AT), 'DD-Mon-YYYY HH24:MI') || ' IST' from V2RETAIL.GOLD.GST_IN_VND_GAP_RAW) as LAST_REFRESHED
  from V2RETAIL.GOLD.MIS_VND_PUR_GAP g;
grant select on view V2RETAIL.PULSE.V_MIS_VND_PUR_GAP to role PULSE_SVC_ROLE;
