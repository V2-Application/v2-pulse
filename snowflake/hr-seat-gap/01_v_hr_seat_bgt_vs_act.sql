-- V2RETAIL.PULSE.V_HR_SEAT_BGT_VS_ACT: "SEAT BGT VS ACT MANPOWER" gap report, one row per store (10-Dec-2026, V64150).
-- The Retail HR Excel \\retail\02-RETAIL-SUPPORT\01-PAN INDIA SUPPORT\MOHIT SINGHAL\03-GAP-REPORTS\GAP_REPORT\GAP_REPORT\2 RETAIL HR\
-- JOB POSTING\2.1 - SEAT BGT VS ACT MANPOWER\SEAT BGT VS ACT MANPOWER <dd-mm-yyyy>.xlsx (sheet HR RETAIL), built from HRMS instead.
--
-- V2Pulse: Reports > Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR) > Gap · Detailed, master hr-seat-bgt-vs-act
-- (deploy/add_hr_seat_bgt_gap.sql), shown in the masters grid (filters, sorting, columns, Excel).
--
-- Reads PULSE.HR_RETAIL_EXP (the HR RETAIL one-liner from V2 Parivar HRMS, reloaded 07:45 and 13:45 IST by TSK_HR_RETAIL_DAILY,
-- snowflake/hr-retail/). Every count INCLUDES the NAPS designations, as the Excel's SEAT BGT sheet does (10-Dec-2026 user:
-- "fix seat report to include NAPS"; HS07 BGT 31 + 2 NAPS = 33 = Excel, as for every store checked):
--   BGT AS PER SEAT BGT-MASTER  HRMS_BGTSEATS_MASTER active seats, non-NAPS + NAPS
--   TTL EMP ACT.                active HRMS employees at the store, non-NAPS + NAPS
--   TTL EMP VACANT / EXCESS     per designation (NAPS ones included): seats without an employee / employees over the seats
--   WRONG DEPARTMENT UPDATED    active (non-NAPS) employees whose HRMS department is not RETAIL OPERATIONS
--   TTL EMP AVAILABLE           ACT - WRONG DEPARTMENT
--   TTL MNPR SHORT/EXCESS       ACT - BGT
-- The NAPS blocks of HR_RETAIL_EXP (NAPS_<desg>_BGT / _ACT, the 9 NAPS designations of snowflake/hr-retail/build_view.py)
-- give the NAPS part of VACANT / EXCESS.
-- STORE AREA = GOLD.DIM_STORE_V2 floor area. Left out (no source in Snowflake): RETAIL_HR_NM, TERRITORY NM and the hand-typed
-- GAP REMARK block (GAP / STATUS / RCA / ATR / REMARK).
--
-- Run as DATA_PLATFORM_ADMIN after snowflake/hr-retail/02_hr_retail_exp_table_task.sql. Idempotent (create or replace).
use role DATA_PLATFORM_ADMIN;

create or replace view V2RETAIL.PULSE.V_HR_SEAT_BGT_VS_ACT
  comment = 'V2Pulse: SEAT BGT VS ACT MANPOWER gap report (Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR)), store-wise, from PULSE.HR_RETAIL_EXP (HRMS). snowflake/hr-seat-gap/'
as
select e.ROW_SEQ                                   as S_N,
       e.ST_CD,
       e.ST_NAME                                   as ST_NM,
       e.STATE,
       a.FLOOR_AREA_SQFT                           as STORE_AREA,
       e.LOC_TYPE,
       e.TERRITORY,
       e.ZONE,
       e.ZM_NM,
       e.CLUSTER,
       e.CM_NAME,
       e.REGION,
       e.RM,
       e.NEW_ST_OP_MONTH,
       e.NEW_ST_OP_DATE,
       decode(e.ST_STATUS, 'Active', 'ACTIVE', 'Upcoming', 'UPC', 'Closed', 'CLOSED', upper(e.ST_STATUS)) as ST_STATUS,   -- as in the Excel
       e.ST_STATUS_OLD_NEW                         as OLD_NEW,
       e.BGT_SEATS + e.STORE_NAPS_BGT              as BGT_SEAT_MASTER,
       e.EMP_ACT + e.STORE_NAPS_ACT                as TTL_EMP_ACT,
       e.EMP_VACANT
         + greatest(e.NAPS_DC_EXECUTIVE_BGT - e.NAPS_DC_EXECUTIVE_ACT, 0)
         + greatest(e.NAPS_TINNY_WINNY_LOBM_BGT - e.NAPS_TINNY_WINNY_LOBM_ACT, 0)
         + greatest(e.NAPS_SG_BGT - e.NAPS_SG_ACT, 0)
         + greatest(e.NAPS_CASHIER_BGT - e.NAPS_CASHIER_ACT, 0)
         + greatest(e.NAPS_HK_BGT - e.NAPS_HK_ACT, 0)
         + greatest(e.NAPS_LOBM_BGT - e.NAPS_LOBM_ACT, 0)
         + greatest(e.NAPS_HANDLER_BGT - e.NAPS_HANDLER_ACT, 0)
         + greatest(e.NAPS_COMMANDO_LOBM_BGT - e.NAPS_COMMANDO_LOBM_ACT, 0)
         + greatest(e.NAPS_COMMANDO_DC_EXECUTIVE_BGT - e.NAPS_COMMANDO_DC_EXECUTIVE_ACT, 0)
                                                   as TTL_EMP_VACANT,
       e.EMP_EXCESS
         + greatest(e.NAPS_DC_EXECUTIVE_ACT - e.NAPS_DC_EXECUTIVE_BGT, 0)
         + greatest(e.NAPS_TINNY_WINNY_LOBM_ACT - e.NAPS_TINNY_WINNY_LOBM_BGT, 0)
         + greatest(e.NAPS_SG_ACT - e.NAPS_SG_BGT, 0)
         + greatest(e.NAPS_CASHIER_ACT - e.NAPS_CASHIER_BGT, 0)
         + greatest(e.NAPS_HK_ACT - e.NAPS_HK_BGT, 0)
         + greatest(e.NAPS_LOBM_ACT - e.NAPS_LOBM_BGT, 0)
         + greatest(e.NAPS_HANDLER_ACT - e.NAPS_HANDLER_BGT, 0)
         + greatest(e.NAPS_COMMANDO_LOBM_ACT - e.NAPS_COMMANDO_LOBM_BGT, 0)
         + greatest(e.NAPS_COMMANDO_DC_EXECUTIVE_ACT - e.NAPS_COMMANDO_DC_EXECUTIVE_BGT, 0)
                                                   as TTL_EXCESS_DESG_EMP,
       e.WRONG_DEPT_UPDATED,
       e.EMP_ACT + e.STORE_NAPS_ACT - e.WRONG_DEPT_UPDATED                   as TTL_EMP_AVAILABLE,
       (e.EMP_ACT + e.STORE_NAPS_ACT) - (e.BGT_SEATS + e.STORE_NAPS_BGT)     as TTL_MNPR_SHORT_EXCESS,
       e.LAST_REFRESHED
from V2RETAIL.PULSE.HR_RETAIL_EXP e
left join (select upper(trim(STORE_CODE)) as ST_CD, max(FLOOR_AREA_SQFT) as FLOOR_AREA_SQFT
             from V2RETAIL.GOLD.DIM_STORE_V2 group by 1) a on a.ST_CD = e.ST_CD;

grant select on view V2RETAIL.PULSE.V_HR_SEAT_BGT_VS_ACT to role PULSE_SVC_ROLE;
