-- 11  Genset service tracker view: find each column by its heading, not its position.   21-Dec-2026.
-- STATUS: APPLIED 21-Dec-2026 (as ACCOUNTADMIN) on the user's go-ahead.
--   Pre-check: one active upload, 3277188e (18-Dec, 482 rows). Grants kept (PULSE_SVC_ROLE, PROGRAMMER_DEV_ROLE select).
--   Post-check SILVER.VW_DG_SVC_TRACKER: 480 machines, 464 with service date, 464 with KVA, 0 person names as brand,
--   HM46 = GREAVES POWER / 160KVA / 2026-03-02. Status: SERVICE DONE 441 (404 not due, 37 due soon), SERVICE PENDING 23,
--   LANDLORD 16. Downstream views all run: V_DG_SERVICE_DASHBOARD_BI 480, V_DG_MASTER_LIST 480, V_DG_GAP_SERVICE_PENDING 60,
--   V_DG_SERVICE_SUMMARY_STATE 78, V_DG_TWO_DG_STORES 25, VW_DG_COMBINED_SRC 78,822, VW_EQUIP_STORE_APP 33,679.
--
-- Why: V2RETAIL.PULSE.V_UR_ADMIN_GENSET_SERVICE_TRACKER_PAN_INDIA__ST_WISE_SERVICE_TRACKER reads the Genset upload
--   (UR Admin app, Admin, "GENSET SERVICE TRACKER-PAN INDIA", sheet ST-WISE-SERVICE TRACKER) by fixed column
--   positions, built for the 24-Nov layout. Dheeraj changed the layout twice:
--     24-Nov  S NO, ST NM, ST CD, EQP.NO./SAP NO., BRAND, GENSET KVA, ... REMARKS, PROOF             (view built for this)
--     01-Dec  ADMIN MANAGER inserted after ST CD                                                     (shift of 1)
--     18-Dec  MACHINE DETAILS instead of S NO; TERRITORY and ADMIN MANAGER after ST CD; one column
--             without a heading after CURRENT METER READING; PROOF dropped                           (shift of 2-3)
--   Seen 21-Dec-2026 in SILVER.VW_DG_SVC_TRACKER (480 machines): BRAND = 'DEVI PRASAD' / 'NEERAJ MISHRA' (the admin
--   managers), LAST_SERVICE_DATE empty for all 480, KVA = the SAP number. E.g. HM46: file says GREAVES POWER, 160KVA,
--   last service 02-03-2026; the view says brand DEVI PRASAD, KVA 100010569, no service date.
--   Affected: SILVER.VW_DG_SVC_TRACKER and PULSE V_DG_SERVICE_DASHBOARD_BI, V_DG_SERVICE_TRACKER, V_DG_GAP_SERVICE_PENDING,
--   V_DG_SERVICE_SUMMARY_STATE, V_DG_TWO_DG_STORES, V_DG_MASTER_LIST.
--
-- What changes:
--   1. Reads ONLY the latest active upload of the Genset group (same as 07 Light).
--   2. Takes the column numbers from that upload's heading row (row 2), so an inserted or moved column no longer
--      shifts the data. Headings are compared without spaces / punctuation ("EQP.NO.\nSAP NO." = EQPNOSAPNO).
--      The 3 columns without a heading (C14, C21, C25) are the column right after LAST SERVICE RUN HOURS,
--      BGT HRS FOR NEXT SERVICE and SERVICE ALERT, as in every layout so far.
--      S_NO is the "S NO" column, or "MACHINE DETAILS" (18-Dec name for the same serial number).
--   3. Same output columns and names as before, so VW_DG_SVC_TRACKER and the 6 PULSE views need no change.
--      Two new columns at the END: TERRITORY, ADMIN_MANAGER (NULL for a file without them).
--      PROOF comes out NULL for the 18-Dec file (it has no PROOF column).
--      A heading that disappears comes out as NULL in its column instead of another column's data.
--   Not shown: the 18-Dec column without a heading after CURRENT METER READING (e.g. HM46: 2036.00 then 2035.00).
--      Ask Dheeraj what it is before adding it.
--
-- Tested 21-Dec-2026 (read-only, same logic on BRONZE.ROUTING_APP_RAW) on the 24-Nov, 01-Dec and 18-Dec uploads:
--   row 3 of each gives the right S_NO, ST_CD, EQP, BRAND, KVA, LAST_SERVICE_DATE, STATUS, C25, REMARKS
--   (18-Dec HM46: 100010569 / GREAVES POWER / 160KVA / 02-03-2026 / SERVICE DONE / SERVICE NOT REQ.).
--
-- Role: the view is owned by ACCOUNTADMIN. Run as ACCOUNTADMIN; "copy grants" keeps PULSE_SVC_ROLE's select grant.
--
-- Before running, CHECK that the Genset group still has one active upload:
--   select UPLOAD_ID, FILE_NAME, SHEET_NAME, ROW_COUNT, UPLOADED_AT_IST from V2RETAIL.SILVER.VW_RTG_UPLOAD_LIST
--   where GROUP_ID = 'b8a1d35f-8ae6-4cd1-9581-4b6c65dc72ba' order by UPLOADED_AT_IST desc;
--   Expect 3277188e-... (18-Dec, "(Repaired).xls", 482 rows) on top.

use role accountadmin;
use secondary roles none;

create or replace view V2RETAIL.PULSE.V_UR_ADMIN_GENSET_SERVICE_TRACKER_PAN_INDIA__ST_WISE_SERVICE_TRACKER
copy grants
comment = 'ADMIN report upload GENSET SERVICE TRACKER-PAN INDIA, sheet ST-WISE-SERVICE TRACKER - latest upload only; columns found by heading (row 2), so layout changes do not shift data. 11, 21-Dec-2026'
as
with latest as (
  select UPLOAD_ID
  from V2RETAIL.SILVER.VW_RTG_UPLOAD_LIST
  where GROUP_ID = 'b8a1d35f-8ae6-4cd1-9581-4b6c65dc72ba' and SHEET_NAME = 'ST-WISE-SERVICE TRACKER'
  qualify row_number() over (order by UPLOADED_AT_IST desc, LOADED_AT desc) = 1
),
hdr as (   -- heading row: column number -> heading without spaces / punctuation
  select f.index as IDX, regexp_replace(upper(f.value::varchar), '[^A-Z0-9]', '') as H
  from V2RETAIL.SILVER.VW_RTG_UPLOAD_ROWS r
  join latest l on l.UPLOAD_ID = r.UPLOAD_ID,
  lateral flatten(input => r.ROW_DATA) f
  where r.ROW_NO = 2
),
p as (     -- column number of each field in this upload (NULL when the heading is missing)
  select
    min(iff(H in ('SNO', 'MACHINEDETAILS'), IDX, null))     as S_NO,
    min(iff(H = 'STNM', IDX, null))                          as ST_NM,
    min(iff(H = 'STCD', IDX, null))                          as ST_CD,
    min(iff(H = 'TERRITORY', IDX, null))                     as TERRITORY,
    min(iff(H = 'ADMINMANAGER', IDX, null))                  as ADMIN_MANAGER,
    min(iff(H = 'EQPNOSAPNO', IDX, null))                    as EQP,
    min(iff(H = 'BRAND', IDX, null))                         as BRAND,
    min(iff(H = 'GENSETKVA', IDX, null))                     as KVA,
    min(iff(H = 'ENGINENO', IDX, null))                      as ENGINE,
    min(iff(H = 'MODELNO', IDX, null))                       as MODEL,
    min(iff(H = 'HL', IDX, null))                            as HL,
    min(iff(H = 'LASTSERVICEDATE', IDX, null))               as LSD,
    min(iff(H = 'STATUS', IDX, null))                        as STATUS,
    min(iff(H = 'LASTSERVICEMETERREADING', IDX, null))       as LSMR,
    min(iff(H = 'LASTSERVICERUNHOURS', IDX, null))           as LSRH,
    min(iff(H = 'CURRENTMETERREADINGDT', IDX, null))         as CMR_DT,
    min(iff(H = 'CURRENTMETERREADING', IDX, null))           as CMR,
    min(iff(H = 'RUNHRSTILLLASTSERVICE', IDX, null))         as RHTLS,
    min(iff(H = 'DAYSTILLLASTSERVICE', IDX, null))           as DTLS,
    min(iff(H = 'AVGRUNNINGHRSPERDAY', IDX, null))           as AVG_HRS,
    min(iff(H = 'BGTHRSFORNEXTSERVICE', IDX, null))          as BGT_HRS,
    min(iff(H = 'SERVICEDUEHRS', IDX, null))                 as DUE_HRS,
    min(iff(H = 'AUTODAYSLEFTFORNEXTSERVICE', IDX, null))    as AUTO_DAYS,
    min(iff(H = 'SERVICEALERT', IDX, null))                  as ALERT,
    min(iff(H = 'WEEKLEFTFORSERVICE', IDX, null))            as WEEK_LEFT,
    min(iff(H = 'AUTOSERVICEDATE', IDX, null))               as AUTO_DATE,
    min(iff(H = 'BGTSERVICEDATE', IDX, null))                as BGT_DATE,
    min(iff(H = 'ACTUALSERVICEDATE', IDX, null))             as ACTUAL_DATE,
    min(iff(H = 'SERVICEDELAYDAYS', IDX, null))              as DELAY,
    min(iff(H = 'REMARKS', IDX, null))                       as REMARKS,
    min(iff(H = 'PROOF', IDX, null))                         as PROOF
  from hdr
)
select
  r.ROW_DATA[p.S_NO]::varchar            as "S_NO",
  r.ROW_DATA[p.ST_NM]::varchar           as "ST_NM",
  r.ROW_DATA[p.ST_CD]::varchar           as "ST_CD",
  r.ROW_DATA[p.EQP]::varchar             as "EQP_NO_SAP_NO",
  r.ROW_DATA[p.BRAND]::varchar           as "BRAND",
  r.ROW_DATA[p.KVA]::varchar             as "GENSET_KVA",
  r.ROW_DATA[p.ENGINE]::varchar          as "ENGINE_NO",
  r.ROW_DATA[p.MODEL]::varchar           as "MODEL_NO",
  r.ROW_DATA[p.HL]::varchar              as "HL",
  r.ROW_DATA[p.LSD]::varchar             as "LAST_SERVICE_DATE",
  r.ROW_DATA[p.STATUS]::varchar          as "STATUS",
  r.ROW_DATA[p.LSMR]::varchar            as "LAST_SERVICE_METER_READING",
  r.ROW_DATA[p.LSRH]::varchar            as "LAST_SERVICE_RUN_HOURS",
  r.ROW_DATA[p.LSRH + 1]::varchar        as "C14",
  r.ROW_DATA[p.CMR_DT]::varchar          as "CURRENT_METER_READING_DT",
  r.ROW_DATA[p.CMR]::varchar             as "CURRENT_METER_READING",
  r.ROW_DATA[p.RHTLS]::varchar           as "RUN_HRS_TILL_LAST_SERVICE",
  r.ROW_DATA[p.DTLS]::varchar            as "DAYS_TILL_LAST_SERVICE",
  r.ROW_DATA[p.AVG_HRS]::varchar         as "AVG_RUNNING_HRS_PER_DAY",
  r.ROW_DATA[p.BGT_HRS]::varchar         as "BGT_HRS_FOR_NEXT_SERVICE",
  r.ROW_DATA[p.BGT_HRS + 1]::varchar     as "C21",
  r.ROW_DATA[p.DUE_HRS]::varchar         as "SERVICE_DUE_HRS",
  r.ROW_DATA[p.AUTO_DAYS]::varchar       as "AUTO_DAYS_LEFT_FOR_NEXT_SERVICE",
  r.ROW_DATA[p.ALERT]::varchar           as "SERVICE_ALERT",
  r.ROW_DATA[p.ALERT + 1]::varchar       as "C25",
  r.ROW_DATA[p.WEEK_LEFT]::varchar       as "WEEK_LEFT_FOR_SERVICE",
  r.ROW_DATA[p.AUTO_DATE]::varchar       as "AUTO_SERVICE_DATE",
  r.ROW_DATA[p.BGT_DATE]::varchar        as "BGT_SERVICE_DATE",
  r.ROW_DATA[p.ACTUAL_DATE]::varchar     as "ACTUAL_SERVICE_DATE",
  r.ROW_DATA[p.DELAY]::varchar           as "SERVICE_DELAY_DAYS",
  r.ROW_DATA[p.REMARKS]::varchar         as "REMARKS",
  r.ROW_DATA[p.PROOF]::varchar           as "PROOF",
  r.ROW_NO                               as ROW_NO,
  r.UPLOADED_AT_IST                      as UPLOADED_AT,
  r.LOADED_AT                            as LAST_REFRESHED,
  r.ROW_DATA[p.TERRITORY]::varchar       as "TERRITORY",
  r.ROW_DATA[p.ADMIN_MANAGER]::varchar   as "ADMIN_MANAGER"
from V2RETAIL.SILVER.VW_RTG_UPLOAD_ROWS r
join latest l on l.UPLOAD_ID = r.UPLOAD_ID
cross join p
where r.ROW_NO > 2
  and array_to_string(r.ROW_DATA, '') <> ''
order by r.ROW_NO;

-- Check after applying. Expect 480 machines; brands like GREAVES POWER / MAHINDRA / KIRLOSKAR (no person names);
-- most machines with a last service date; HM46 = GREAVES POWER, 160KVA, 2026-03-02.
-- select count(*) machines, count(LAST_SERVICE_DATE) with_service_date, count(GENSET_KVA) with_kva,
--        count(distinct BRAND) brands, max(iff(ST_CD = 'HM46', BRAND || ' / ' || GENSET_KVA_TEXT || ' / ' || LAST_SERVICE_DATE, null)) hm46
-- from V2RETAIL.SILVER.VW_DG_SVC_TRACKER;
-- select BRAND, count(*) from V2RETAIL.SILVER.VW_DG_SVC_TRACKER group by 1 order by 2 desc;
-- The DG dashboard shows the fixed figures after its next refresh (hh:05).

-- Undo (the definition before 11, position-based, built for the 24-Nov layout):
-- create or replace view V2RETAIL.PULSE.V_UR_ADMIN_GENSET_SERVICE_TRACKER_PAN_INDIA__ST_WISE_SERVICE_TRACKER
-- copy grants
-- comment = 'ADMIN report upload "GENSET SERVICE TRACKER-PAN INDIA.xls", sheet "ST-WISE-SERVICE TRACKER" (Add Report / Master); header rows 2 (0 = column labels)'
-- as select r.ROW_DATA[0]::varchar as "S_NO", r.ROW_DATA[1]::varchar as "ST_NM", r.ROW_DATA[2]::varchar as "ST_CD",
--   r.ROW_DATA[3]::varchar as "EQP_NO_SAP_NO", r.ROW_DATA[4]::varchar as "BRAND", r.ROW_DATA[5]::varchar as "GENSET_KVA",
--   r.ROW_DATA[6]::varchar as "ENGINE_NO", r.ROW_DATA[7]::varchar as "MODEL_NO", r.ROW_DATA[8]::varchar as "HL",
--   r.ROW_DATA[9]::varchar as "LAST_SERVICE_DATE", r.ROW_DATA[10]::varchar as "STATUS",
--   r.ROW_DATA[11]::varchar as "LAST_SERVICE_METER_READING", r.ROW_DATA[12]::varchar as "LAST_SERVICE_RUN_HOURS",
--   r.ROW_DATA[13]::varchar as "C14", r.ROW_DATA[14]::varchar as "CURRENT_METER_READING_DT",
--   r.ROW_DATA[15]::varchar as "CURRENT_METER_READING", r.ROW_DATA[16]::varchar as "RUN_HRS_TILL_LAST_SERVICE",
--   r.ROW_DATA[17]::varchar as "DAYS_TILL_LAST_SERVICE", r.ROW_DATA[18]::varchar as "AVG_RUNNING_HRS_PER_DAY",
--   r.ROW_DATA[19]::varchar as "BGT_HRS_FOR_NEXT_SERVICE", r.ROW_DATA[20]::varchar as "C21",
--   r.ROW_DATA[21]::varchar as "SERVICE_DUE_HRS", r.ROW_DATA[22]::varchar as "AUTO_DAYS_LEFT_FOR_NEXT_SERVICE",
--   r.ROW_DATA[23]::varchar as "SERVICE_ALERT", r.ROW_DATA[24]::varchar as "C25", r.ROW_DATA[25]::varchar as "WEEK_LEFT_FOR_SERVICE",
--   r.ROW_DATA[26]::varchar as "AUTO_SERVICE_DATE", r.ROW_DATA[27]::varchar as "BGT_SERVICE_DATE",
--   r.ROW_DATA[28]::varchar as "ACTUAL_SERVICE_DATE", r.ROW_DATA[29]::varchar as "SERVICE_DELAY_DAYS",
--   r.ROW_DATA[30]::varchar as "REMARKS", r.ROW_DATA[31]::varchar as "PROOF",
--   r.ROW_NO as ROW_NO, r.UPLOADED_AT_IST as UPLOADED_AT, r.LOADED_AT as LAST_REFRESHED
-- from V2RETAIL.SILVER.VW_RTG_UPLOAD_ROWS r
-- where r.UPLOAD_ID in (select UPLOAD_ID from V2RETAIL.SILVER.VW_RTG_UPLOAD_LIST
--                       where GROUP_ID = 'b8a1d35f-8ae6-4cd1-9581-4b6c65dc72ba' and SHEET_NAME = 'ST-WISE-SERVICE TRACKER')
--   and r.ROW_NO > 2 and array_to_string(r.ROW_DATA, '') <> ''
-- order by r.ROW_NO;

-- Optional clean-up, separate decision: the hourly job (08) made a second view for the 18-Dec file name
-- V2RETAIL.PULSE.V_UR_ADMIN_GENSET_SERVICE_TRACKER_PAN_INDIA_REPAIRED__ST_WISE_SERVICE_TRACKER (same rows,
-- no V2Pulse report uses it). After 11 it is redundant:
-- drop view V2RETAIL.PULSE.V_UR_ADMIN_GENSET_SERVICE_TRACKER_PAN_INDIA_REPAIRED__ST_WISE_SERVICE_TRACKER;
