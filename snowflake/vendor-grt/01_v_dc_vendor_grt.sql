-- =============================================================================================
-- VENDOR GRT (PO COMT > VENDOR GRT in V2Pulse) - 22-Dec-2026, Pinku
--   "i have this report \\10.200.0.10\dc kolkata\...\10- VENDOR GRT\KOLKATA DC VENDOR GRT REPORT-2026-FINAL.xlsx there are 2
--    report file Vender grt dispatch pending and Vender grt dispatch Done create dashboard, summary report, detailed report"
--
-- The DC (CLA team) keeps the GRT register in Excel; it is not in SAP / Snowflake otherwise.
-- DAILY LOAD: the dept-dashboard copier (snowflake/dept-dashboards/sync_dept_dashboards.py, 10:00 and 18:30 IST, service user
--   DEPTDASH_SVC) copies the folder listed in MASTER.xlsx under DEPARTMENT 'DC KOLKATA VENDOR GRT'
--   (\\10.200.0.10\dc kolkata\02-RETAIL- OPERATION\05- CLA\02-REPORTS\01-DAILY\10- VENDOR GRT; OLD is skipped)
--   into BRONZE.DEPT_DASHBOARD_RAW, one row per Excel row (CELLS = array of the row's cells).
-- THIS VIEW: the newest loaded version of every file of that department, sheets 'VENDOR GRT DISPATCH PENDING' and
--   'VENDOR GRT DISPATCH DONE', read BY HEADING NAME (the row holding 'G.E NO'), one row per GRT line (S.NO is a number).
--   A column moved or added in the sheet does not shift the data; a heading renamed gives NULLs and LAYOUT_CHANGED = TRUE.
--   Cells kept as typed; '-' and blanks = NULL; numbers typed with stray dots / commas (e.g. '918..76') are cleaned.
--   STATUS = PENDING / DONE from the sheet name.
-- Next year's file (e.g. ...-2027-FINAL.xlsx) in the same folder is picked up as is (FILE_NAME tells them apart).
-- Run as DATA_PLATFORM_ADMIN. Undo: drop view V2RETAIL.PULSE.V_DC_VENDOR_GRT;
-- =============================================================================================

create or replace view V2RETAIL.PULSE.V_DC_VENDOR_GRT
  comment = 'DC vendor GRT register (Kolkata DC, CLA team Excel), sheets VENDOR GRT DISPATCH PENDING / DONE, one row per GRT line, newest copy of the file. Source BRONZE.DEPT_DASHBOARD_RAW (dept DC KOLKATA VENDOR GRT). See snowflake/vendor-grt.'
as
with raw0 as (
  select DEPT, FILE_PATH, FILE_NAME, FILE_MODIFIED, SNAPSHOT_DATE, LOADED_AT, SHEET_NAME, ROW_NUM, CELLS
  from V2RETAIL.BRONZE.DEPT_DASHBOARD_RAW
  where DEPT = 'DC KOLKATA VENDOR GRT' and upper(trim(SHEET_NAME)) like 'VENDOR GRT DISPATCH%'
), ver as (            -- newest loaded version of each file
  select FILE_PATH, SNAPSHOT_DATE, FILE_MODIFIED, LOADED_AT
  from (select distinct FILE_PATH, SNAPSHOT_DATE, FILE_MODIFIED, LOADED_AT from raw0)
  qualify row_number() over (partition by FILE_PATH order by SNAPSHOT_DATE desc, FILE_MODIFIED desc, LOADED_AT desc) = 1
), raw as (
  select r.* from raw0 r
  join ver v on v.FILE_PATH = r.FILE_PATH and v.SNAPSHOT_DATE = r.SNAPSHOT_DATE and v.FILE_MODIFIED = r.FILE_MODIFIED
            and v.LOADED_AT = r.LOADED_AT
), norm as (
  select r.*, transform(CELLS, c -> upper(regexp_replace(trim(c::string), '\\s+', ' '))) H from raw r
), hdr as (            -- the heading row of each sheet: the first row that holds 'G.E NO'
  select FILE_PATH, SHEET_NAME, ROW_NUM HDR_ROW, H,
         array_position('REMARKS'::variant, H) P_RMK1,
         array_position('BILTY NO./PROCESS'::variant, H) P_BILTY
  from norm where array_contains('G.E NO'::variant, H)
  qualify row_number() over (partition by FILE_PATH, SHEET_NAME order by ROW_NUM) = 1
), cells as (
  select n.FILE_PATH, n.FILE_NAME, n.FILE_MODIFIED, n.SNAPSHOT_DATE, n.LOADED_AT, n.SHEET_NAME, n.ROW_NUM,
    -- one helper per heading: the cell under it, as text, '-' / blank = NULL
    nullif(nullif(trim(get(n.CELLS, array_position('S.NO'::variant, h.H))::string), ''), '-') C_SNO,
    nullif(nullif(trim(get(n.CELLS, array_position('G.E NO'::variant, h.H))::string), ''), '-') C_GE_NO,
    nullif(nullif(trim(get(n.CELLS, array_position('DATE'::variant, h.H))::string), ''), '-') C_GE_DATE,
    nullif(nullif(trim(get(n.CELLS, array_position('DIV'::variant, h.H))::string), ''), '-') C_DIV,
    nullif(nullif(trim(get(n.CELLS, array_position('SUB DIV'::variant, h.H))::string), ''), '-') C_SUB_DIV,
    nullif(nullif(trim(get(n.CELLS, array_position('MAJ CAT'::variant, h.H))::string), ''), '-') C_MAJ_CAT,
    nullif(nullif(trim(get(n.CELLS, array_position('VND CD'::variant, h.H))::string), ''), '-') C_VND_CD,
    nullif(nullif(trim(get(n.CELLS, array_position('VND NAME'::variant, h.H))::string), ''), '-') C_VND_NAME,
    nullif(nullif(trim(get(n.CELLS, array_position('BILL NO.'::variant, h.H))::string), ''), '-') C_BILL_NO,
    nullif(nullif(trim(get(n.CELLS, array_position('PO NO'::variant, h.H))::string), ''), '-') C_PO_NO,
    nullif(nullif(trim(get(n.CELLS, array_position('CITY'::variant, h.H))::string), ''), '-') C_CITY,
    nullif(nullif(trim(get(n.CELLS, array_position('CONTACT NO.'::variant, h.H))::string), ''), '-') C_CONTACT,
    nullif(nullif(trim(get(n.CELLS, array_position('GRT NO'::variant, h.H))::string), ''), '-') C_GRT_NO,
    nullif(nullif(trim(get(n.CELLS, array_position('GST NO.'::variant, h.H))::string), ''), '-') C_GST_NO,
    nullif(nullif(trim(get(n.CELLS, array_position('BOX'::variant, h.H))::string), ''), '-') C_BOX,
    nullif(nullif(trim(get(n.CELLS, array_position('QTY'::variant, h.H))::string), ''), '-') C_QTY,
    nullif(nullif(trim(get(n.CELLS, array_position('VALUE'::variant, h.H))::string), ''), '-') C_VALUE,
    nullif(nullif(trim(get(n.CELLS, array_position('GRT BOX'::variant, h.H))::string), ''), '-') C_GRT_BOX,
    nullif(nullif(trim(get(n.CELLS, array_position('GRT QTY'::variant, h.H))::string), ''), '-') C_GRT_QTY,
    nullif(nullif(trim(get(n.CELLS, array_position('GRT VALUE'::variant, h.H))::string), ''), '-') C_GRT_VALUE,
    nullif(nullif(trim(get(n.CELLS, array_position('GRT REASON'::variant, h.H))::string), ''), '-') C_GRT_REASON,
    nullif(nullif(trim(get(n.CELLS, array_position('PROOF VIDEO OF DEFFETCS'::variant, h.H))::string), ''), '-') C_PROOF_VIDEO,
    nullif(nullif(trim(get(n.CELLS, array_position('PROOF OF PIC'::variant, h.H))::string), ''), '-') C_PROOF_PIC,
    nullif(nullif(trim(get(n.CELLS, array_position('APPROVED BY'::variant, h.H))::string), ''), '-') C_APPROVED_BY,
    nullif(nullif(trim(get(n.CELLS, h.P_RMK1)::string), ''), '-') C_REMARKS,
    nullif(nullif(trim(get(n.CELLS, array_position('H/O TO CLA'::variant, h.H))::string), ''), '-') C_HO_TO_CLA,
    nullif(nullif(trim(get(n.CELLS, array_position('HANDOVER DT'::variant, h.H))::string), ''), '-') C_HANDOVER_DT,
    nullif(nullif(trim(get(n.CELLS, array_position('DISPATCH DATE'::variant, h.H))::string), ''), '-') C_DISPATCH_DT,
    nullif(nullif(trim(get(n.CELLS, h.P_BILTY)::string), ''), '-') C_BILTY,
    -- the second REMARKS heading (after BILTY NO./PROCESS) = the line's status remark (PENDING / DONE)
    nullif(nullif(trim(get(n.CELLS, h.P_BILTY + 1 + array_position('REMARKS'::variant,
          array_slice(h.H, h.P_BILTY + 1, array_size(h.H))))::string), ''), '-') C_STATUS_REMARK,
    array_position('GRT NO'::variant, h.H) is null or array_position('GRT QTY'::variant, h.H) is null
      or array_position('HANDOVER DT'::variant, h.H) is null or array_position('VND NAME'::variant, h.H) is null LAYOUT_CHANGED
  from norm n
  join hdr h on h.FILE_PATH = n.FILE_PATH and h.SHEET_NAME = n.SHEET_NAME
  where n.ROW_NUM > h.HDR_ROW
)
select
  'KOLKATA' AS DC,
  iff(upper(SHEET_NAME) like '%PENDING%', 'PENDING', 'DONE') AS STATUS,
  try_to_number(C_SNO) AS S_NO,
  C_GE_NO AS GE_NO,
  coalesce(try_to_date(left(C_GE_DATE, 10), 'YYYY-MM-DD'), try_to_date(C_GE_DATE, 'DD.MM.YYYY'), try_to_date(C_GE_DATE, 'DD-MM-YYYY'),
           try_to_date(C_GE_DATE, 'DD/MM/YYYY'), try_to_date(C_GE_DATE, 'DD-MON-YYYY'), try_to_date(C_GE_DATE, 'DD-MON-YY')) AS GE_DATE,
  upper(C_DIV) AS DIV, upper(C_SUB_DIV) AS SUB_DIV, upper(C_MAJ_CAT) AS MAJ_CAT,
  regexp_replace(C_VND_CD, '\\.0$', '') AS VENDOR_CODE, upper(C_VND_NAME) AS VENDOR_NAME,
  C_BILL_NO AS BILL_NO, regexp_replace(C_PO_NO, '\\.0$', '') AS PO_NO, upper(C_CITY) AS CITY,
  regexp_replace(C_CONTACT, '\\.0$', '') AS CONTACT_NO, regexp_replace(C_GRT_NO, '\\.0$', '') AS GRT_NO, upper(C_GST_NO) AS GST_NO,
  try_to_number(regexp_replace(replace(C_BOX, '..', '.'), '[^0-9.\\-]', ''), 18, 2) AS BOX,
  try_to_number(regexp_replace(replace(C_QTY, '..', '.'), '[^0-9.\\-]', ''), 18, 2) AS QTY,
  try_to_number(regexp_replace(replace(C_VALUE, '..', '.'), '[^0-9.\\-]', ''), 18, 2) AS VALUE,
  try_to_number(regexp_replace(replace(C_GRT_BOX, '..', '.'), '[^0-9.\\-]', ''), 18, 2) AS GRT_BOX,
  try_to_number(regexp_replace(replace(C_GRT_QTY, '..', '.'), '[^0-9.\\-]', ''), 18, 2) AS GRT_QTY,
  try_to_number(regexp_replace(replace(C_GRT_VALUE, '..', '.'), '[^0-9.\\-]', ''), 18, 2) AS GRT_VALUE,
  C_GRT_REASON AS GRT_REASON, C_PROOF_VIDEO AS PROOF_VIDEO, C_PROOF_PIC AS PROOF_PIC,
  C_APPROVED_BY AS APPROVED_BY, upper(C_REMARKS) AS REMARKS, upper(C_HO_TO_CLA) AS HO_TO_CLA,
  coalesce(try_to_date(left(C_HANDOVER_DT, 10), 'YYYY-MM-DD'), try_to_date(C_HANDOVER_DT, 'DD.MM.YYYY'), try_to_date(C_HANDOVER_DT, 'DD-MM-YYYY'),
           try_to_date(C_HANDOVER_DT, 'DD/MM/YYYY'), try_to_date(C_HANDOVER_DT, 'DD-MON-YYYY'), try_to_date(C_HANDOVER_DT, 'DD-MON-YY')) AS HANDOVER_DT,
  coalesce(try_to_date(left(C_DISPATCH_DT, 10), 'YYYY-MM-DD'), try_to_date(C_DISPATCH_DT, 'DD.MM.YYYY'), try_to_date(C_DISPATCH_DT, 'DD-MM-YYYY'),
           try_to_date(C_DISPATCH_DT, 'DD/MM/YYYY'), try_to_date(C_DISPATCH_DT, 'DD-MON-YYYY'), try_to_date(C_DISPATCH_DT, 'DD-MON-YY')) AS DISPATCH_DT,
  C_BILTY AS BILTY_NO, upper(C_STATUS_REMARK) AS STATUS_REMARK,
  FILE_NAME, SHEET_NAME, ROW_NUM, FILE_MODIFIED, SNAPSHOT_DATE, LOADED_AT, LAYOUT_CHANGED
from cells
where try_to_number(C_SNO) is not null and (C_GRT_NO is not null or C_GE_NO is not null);

grant select on view V2RETAIL.PULSE.V_DC_VENDOR_GRT to role PULSE_SVC_ROLE;
