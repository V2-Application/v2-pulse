-- Gap checks of the MR-ST-MJ-ALC-GAP-REPORT for the V2Pulse dashboard, for one report date ({RD}), from the published
-- sheets SILVER.ALC_MRST_* (run by publish.py after the sheets). Every check is one of the workbook's own flags:
--   S01-S08  the DASHBOARD sheet's eight 01-ST-ONE-LINER checks (gandola, fill rate in UPC / OLD stores, display)
--   M01-M06  the 02-ST-MJ GAPS columns EY:FC and FH
--   C01-C09  the 03-CO-MJ GAPS columns DN:DT, DX, DY (the hold checks DU:DW have no source)
--   A01-A05  the 04-CO-ART flags CS:CW
-- The DASHBOARD sheet labels its rows 9 and 10 the wrong way round (HIGH FILLRATE IN UPC counts LOW-FR%); here each
-- check is named after what it counts.
-- SILVER.ALC_MRST_GAPS keeps the gap rows; SILVER.ALC_MRST_CHECKS keeps rows checked and gaps per check x SEG x DIV.

create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_CHK as
with st as (select * from V2RETAIL.SILVER.ALC_MRST_ST_ONE where REPORT_DATE = '{RD}'),
sm as (select * from V2RETAIL.SILVER.ALC_MRST_ST_MJ where REPORT_DATE = '{RD}'),
mj as (select * from V2RETAIL.SILVER.ALC_MRST_CO_MJ where REPORT_DATE = '{RD}'),
ca as (select * from V2RETAIL.SILVER.ALC_MRST_CO_ART where REPORT_DATE = '{RD}'),
chk as (
  -- store checks: CHECK_NO, LEVEL, SUBJECT, CHECK_NAME, checked?, gap?, gap qty
  select 'S01' CHECK_NO, 'ST-ONE-LINER' LEVEL, 'GND GAP' SUBJECT, 'INSTALLED VS ALC GND' CHECK_NAME, true CHECKED,
         "DY" = 'GAP' IS_GAP, abs(try_to_number("U")) GAP_QTY, "A" ST_CD, "D" ST_NM, "B" ST_STAT,
         null SEG, null "DIV", null SUB_DIV, null MAJ_CAT, null GEN_ART, null CLR, null VENDOR from st
  union all select 'S02', 'ST-ONE-LINER', 'GND GAP', 'INSTALLED/ALC GND NOT GIVEN', true,
         "DY" = 'INSTALLED/ALC-FIX-NOT-GIVEN', null, "A", "D", "B", null, null, null, null, null, null, null from st
  union all select 'S03', 'ST-ONE-LINER', 'FR% GAP', 'LOW FILLRATE IN UPC (<90%)', "B" = 'UPC',
         "DZ" = 'LOW-FR%', "CR", "A", "D", "B", null, null, null, null, null, null, null from st
  union all select 'S04', 'ST-ONE-LINER', 'FR% GAP', 'HIGH FILLRATE IN UPC (>110%)', "B" = 'UPC',
         "DZ" = 'HIGH-FR%', "CT", "A", "D", "B", null, null, null, null, null, null, null from st
  union all select 'S05', 'ST-ONE-LINER', 'FR% GAP', 'HIGH FILLRATE IN OLD STORES (>110%)', "B" = 'OLD',
         "EA" = 'HIGH-FR%', "CT", "A", "D", "B", null, null, null, null, null, null, null from st
  union all select 'S06', 'ST-ONE-LINER', 'FR% GAP', 'LOW FILLRATE IN OLD STORES (<90%)', "B" = 'OLD',
         "EA" = 'LOW-FR%', "CR", "A", "D", "B", null, null, null, null, null, null, null from st
  union all select 'S07', 'ST-ONE-LINER', 'DISP GAP', 'DISP GIVEN BUT ZERO ALC', true,
         "EC" = 'GAP', "BC", "A", "D", "B", null, null, null, null, null, null, null from st
  union all select 'S08', 'ST-ONE-LINER', 'DISP GAP', 'DISP ZERO BUT ALC DONE', true,
         "EB" = 'GAP', "BR", "A", "D", "B", null, null, null, null, null, null, null from st
  -- store x major category checks
  union all select 'M01', 'ST-MJ', 'ALC CHECK', 'MSA AVAILABLE STILL ALC NOT DONE', "EY" in ('ALC DONE', 'ALC NOT DONE'),
         "EY" = 'ALC NOT DONE', "DC", "A", "C", "B", "G", "H", "I", "J", null, null, null from sm
  union all select 'M02', 'ST-MJ', 'ALC CHECK', 'EXCESS ALC', true,
         "EZ" = 'EXCESS ALC', "DF", "A", "C", "B", "G", "H", "I", "J", null, null, null from sm
  union all select 'M03', 'ST-MJ', 'ALC CHECK', 'MSA AVAILABLE VS ST-SHORT', true,
         "FA" not in ('OKAY', ''), "DC", "A", "C", "B", "G", "H", "I", "J", null, null, null from sm
  union all select 'M04', 'ST-MJ', 'DISP GAP', 'DISP GIVEN BUT ZERO ALC', true,
         "FC" = 'GAP', "BN", "A", "C", "B", "G", "H", "I", "J", null, null, null from sm
  union all select 'M05', 'ST-MJ', 'DISP GAP', 'DISP ZERO BUT ALC DONE', true,
         "FB" = 'GAP', "CD", "A", "C", "B", "G", "H", "I", "J", null, null, null from sm
  union all select 'M06', 'ST-MJ', 'DISP GAP', 'ALC DISP BELOW ACC DENSITY', true,
         "FH" = 'GAP', "V" - "BN", "A", "C", "B", "G", "H", "I", "J", null, null, null from sm
  -- company x major category checks
  union all select 'C01', 'CO-MJ', 'ALC CHECK', 'SHORT WITH MSA BUT ZERO ALC', true,
         "DN" = 'ZERO ALLOC', "BT", null, null, null, "A", "B", "C", "E", null, null, null from mj
  union all select 'C02', 'CO-MJ', 'MSA GAP', 'CO SHORT VS LOW OR ZERO MSA', true,
         "DO" <> 'OK', "BT", null, null, null, "A", "B", "C", "E", null, null, null from mj
  union all select 'C03', 'CO-MJ', 'OPT GAP', 'CO SHORT VS OPT-SHORT', true,
         "DP" = 'OPTION SHORT', "CF", null, null, null, "A", "B", "C", "E", null, null, null from mj
  union all select 'C04', 'CO-MJ', 'MSA GAP', 'MSA VS CO-SHORT (MANUAL REVIEW)', true,
         "DQ" = 'MANUAL REVIEW', "CX", null, null, null, "A", "B", "C", "E", null, null, null from mj
  union all select 'C05', 'CO-MJ', 'MSA GAP', 'MSA VS ZERO ALC CO-SHORT', true,
         "DR" = 'GAP', "CX", null, null, null, "A", "B", "C", "E", null, null, null from mj
  union all select 'C06', 'CO-MJ', 'GRT GAP', 'PROC-GRT STK VS CO-SHORT', true,
         "DS" not in ('OKAY', ''), "DC", null, null, null, "A", "B", "C", "E", null, null, null from mj
  union all select 'C07', 'CO-MJ', 'GRT GAP', 'UN-PROC GRT STK VS CO-SHORT', true,
         "DT" not in ('OKAY', ''), "DH", null, null, null, "A", "B", "C", "E", null, null, null from mj
  union all select 'C08', 'CO-MJ', 'DISP GAP', 'BGT DISP ZERO (ACTIVE MJ)', true,
         "DX" <> 'OK', null, null, null, null, "A", "B", "C", "E", null, null, null from mj
  union all select 'C09', 'CO-MJ', 'MSA GAP', 'LOW MSA (SHORT > 500, MSA < 500)', true,
         "DY" <> 'OK', "BT", null, null, null, "A", "B", "C", "E", null, null, null from mj
  -- RDC generic article x colour checks
  union all select 'A01', 'CO-ART', 'DO GAP', 'DO GAPS', true,
         "CS" = 'GAP', "CA", null, null, null, "E", "F", "G", "H", "I", "L", "B" from ca
  union all select 'A02', 'CO-ART', 'AGING GAP', 'NEED ALC IN ART (AGING)', true,
         "CT" = 'NEED ALC IN ART', "CA", null, null, null, "E", "F", "G", "H", "I", "L", "B" from ca
  union all select 'A03', 'CO-ART', 'ALC CHECK', 'MANUAL ALC', true,
         "CU" = 'MANUAL ALC', "CA", null, null, null, "E", "F", "G", "H", "I", "L", "B" from ca
  union all select 'A04', 'CO-ART', 'AGING GAP', 'MSA HIGH AGING STK NOT DISPATCHED', true,
         "CV" not in ('OKAY', ''), "CA", null, null, null, "E", "F", "G", "H", "I", "L", "B" from ca
  union all select 'A05', 'CO-ART', 'AGING GAP', 'MSA LOW AGING STK NOT DISPATCHED', true,
         "CW" not in ('OKAY', ''), "CA", null, null, null, "E", "F", "G", "H", "I", "L", "B" from ca
)
select '{RD}'::date REPORT_DATE, '{S}' SESSION_ID, CHECK_NO, LEVEL, SUBJECT, CHECK_NAME, CHECKED,
       coalesce(IS_GAP, false) IS_GAP, coalesce(GAP_QTY, 0) GAP_QTY, ST_CD, ST_NM, ST_STAT, SEG, "DIV", SUB_DIV, MAJ_CAT,
       GEN_ART::varchar GEN_ART, CLR, VENDOR
from chk where CHECKED;

create table if not exists V2RETAIL.SILVER.ALC_MRST_GAPS as
select * exclude (CHECKED, IS_GAP) from V2RETAIL.SILVER.TMP_ALCR_CHK where false;

create table if not exists V2RETAIL.SILVER.ALC_MRST_CHECKS as
select REPORT_DATE, SESSION_ID, CHECK_NO, LEVEL, SUBJECT, CHECK_NAME, SEG, "DIV", 0::number(18, 0) CHECKED_ROWS, 0::number(18, 0) GAPS, 0::float GAP_QTY
from V2RETAIL.SILVER.TMP_ALCR_CHK where false;

begin;
delete from V2RETAIL.SILVER.ALC_MRST_GAPS where REPORT_DATE = '{RD}' or REPORT_DATE < dateadd(day, -{KEEP}, '{RD}'::date);
insert into V2RETAIL.SILVER.ALC_MRST_GAPS
select * exclude (CHECKED, IS_GAP) from V2RETAIL.SILVER.TMP_ALCR_CHK where IS_GAP;
delete from V2RETAIL.SILVER.ALC_MRST_CHECKS where REPORT_DATE = '{RD}' or REPORT_DATE < dateadd(day, -{KEEP}, '{RD}'::date);
insert into V2RETAIL.SILVER.ALC_MRST_CHECKS
select REPORT_DATE, SESSION_ID, CHECK_NO, LEVEL, SUBJECT, CHECK_NAME, SEG, "DIV", count(*), count_if(IS_GAP),
       sum(iff(IS_GAP, GAP_QTY, 0))
from V2RETAIL.SILVER.TMP_ALCR_CHK group by all;
commit;
