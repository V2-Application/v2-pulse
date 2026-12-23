-- =============================================================================================
-- VENDOR GRT (PO COMT > VENDOR GRT in V2Pulse) - 22-Dec-2026, Pinku
--   "i have this report \\10.200.0.10\dc kolkata\...\10- VENDOR GRT\KOLKATA DC VENDOR GRT REPORT-2026-FINAL.xlsx there are 2
--    report file Vender grt dispatch pending and Vender grt dispatch Done create dashboard, summary report, detailed report"
--   then: "\\10.100.102.3\dc\02-SHED-C\...\04-VENDOR GRT\VENDOR GRT DISP PENDING-DEC-2026.xlsb kindly do it now"
--
-- The DCs (CLA team) keep the GRT register in Excel; it is not in SAP / Snowflake otherwise. Two registers, two layouts:
--
-- DC KOLKATA  (MASTER.xlsx department 'DC KOLKATA VENDOR GRT',
--              \\10.200.0.10\dc kolkata\02-RETAIL- OPERATION\05- CLA\02-REPORTS\01-DAILY\10- VENDOR GRT; OLD is skipped)
--   sheets 'VENDOR GRT DISPATCH PENDING' / 'VENDOR GRT DISPATCH DONE', one heading row (the row holding 'G.E NO').
--   Every file of the folder is read (next year's ...-2027-FINAL.xlsx is picked up as is; FILE_NAME tells them apart), but
--   only sheets named VENDOR GRT DISPATCH PENDING... / ...DONE... (not the LOCATION file's 'VENDOR GRT DISPATCH LOCATION').
-- DC SHED-C   (MASTER.xlsx department 'DC SHED-C VENDOR GRT',
--              \\10.100.102.3\dc\02-SHED-C\01-RETAIL-OPERATION\05- CLA\02-REPORTS\01-DAILY\04-VENDOR GRT; the copier reads
--              only the files right in that folder, not 00-OLD FILE - see TOP_ONLY in sync_dept_dashboards.py)
--   one file a month (VENDOR GRT DISP PENDING-<MON>-<YYYY>.xlsb, the whole open register); ONLY THE NEWEST FILE is read.
--   sheets 'VENDOR GRT PENDING' (= PENDING) / 'VENDOR GRT DISPATCH' (= DONE); the other sheets (VENDOR NOT AGREE, PH.NO,
--   STPM BELTY PENDING, Sheet1, Sheet2) are not read. Headings sit on 2-3 rows (main row holding 'S.NO', then the
--   CLA-DEPT-PROCESS sub-headings REC-DT / REC BY / DISPATCH-DT ..., then LR/BILTY NO / TPT NAME ...): each column takes its
--   lowest text heading. Dates are Excel serial numbers (.xlsb), turned into dates here.
--   GRT-BOX / QTY / VAL = the GRT's box / qty / value (GRT_BOX / GRT_QTY / GRT_VALUE); BOX / QTY / VALUE (inward) are not in
--   this register (NULL). DATE -> GE_DATE, REC-DT (received by CLA) -> HANDOVER_DT, FINAL HO STATUS -> HO_TO_CLA,
--   CLA STATUS -> STATUS_REMARK, LR/BILTY NO + TPT NAME + VEHICLE NO. -> BILTY_NO.
--
-- DAILY LOAD: the dept-dashboard copier (snowflake/dept-dashboards/sync_dept_dashboards.py, 10:00 and 18:30 IST, service user
--   DEPTDASH_SVC) loads both folders into BRONZE.DEPT_DASHBOARD_RAW, one row per Excel row (CELLS = array of the row's cells).
-- THIS VIEW: one row per GRT line (S.NO is a number), newest loaded version of each file, read BY HEADING NAME: a column moved
--   or added in the sheet does not shift the data; a heading renamed gives NULLs and LAYOUT_CHANGED = TRUE.
--   Cells kept as typed; '-' and blanks = NULL; numbers typed with stray dots / commas (e.g. '918..76') are cleaned.
-- Run as DATA_PLATFORM_ADMIN. Undo: drop view V2RETAIL.PULSE.V_DC_VENDOR_GRT;
-- =============================================================================================

create or replace view V2RETAIL.PULSE.V_DC_VENDOR_GRT
  comment = 'DC vendor GRT registers (CLA team Excel: Kolkata DC, Shed-C DC), one row per GRT line, STATUS PENDING / DONE, newest copy of the file. Source BRONZE.DEPT_DASHBOARD_RAW (depts DC KOLKATA VENDOR GRT, DC SHED-C VENDOR GRT). See snowflake/vendor-grt.'
as
with raw0 as (
  select DEPT, FILE_PATH, FILE_NAME, FILE_MODIFIED, SNAPSHOT_DATE, LOADED_AT, SHEET_NAME, ROW_NUM, CELLS
  from V2RETAIL.BRONZE.DEPT_DASHBOARD_RAW
  -- Kolkata: only the PENDING / DONE sheets - the folder also holds KOLKATA DC VENDOR GRT REPORT LOCATION.xlsx, whose sheet
  -- 'VENDOR GRT DISPATCH LOCATION' (where each GRT is kept: floor / section) is not a dispatch status (fixed 22-Dec-2026)
  where (DEPT = 'DC KOLKATA VENDOR GRT' and (upper(trim(SHEET_NAME)) like 'VENDOR GRT DISPATCH PENDING%'
                                            or upper(trim(SHEET_NAME)) like 'VENDOR GRT DISPATCH DONE%'))
     or (DEPT = 'DC SHED-C VENDOR GRT' and upper(trim(SHEET_NAME)) in ('VENDOR GRT PENDING', 'VENDOR GRT DISPATCH'))
), ver0 as (           -- newest loaded version of each file
  select DEPT, FILE_PATH, SNAPSHOT_DATE, FILE_MODIFIED, LOADED_AT
  from (select distinct DEPT, FILE_PATH, SNAPSHOT_DATE, FILE_MODIFIED, LOADED_AT from raw0)
  qualify row_number() over (partition by FILE_PATH order by SNAPSHOT_DATE desc, FILE_MODIFIED desc, LOADED_AT desc) = 1
), ver as (            -- Kolkata: every file; Shed-C: only the newest file (one file a month, the whole open register)
  select * from ver0
  qualify DEPT <> 'DC SHED-C VENDOR GRT'
       or row_number() over (partition by DEPT order by FILE_MODIFIED desc, SNAPSHOT_DATE desc, LOADED_AT desc) = 1
), raw as (
  select r.* from raw0 r
  join ver v on v.FILE_PATH = r.FILE_PATH and v.SNAPSHOT_DATE = r.SNAPSHOT_DATE and v.FILE_MODIFIED = r.FILE_MODIFIED
            and v.LOADED_AT = r.LOADED_AT
), norm as (
  select r.*, transform(CELLS, c -> upper(regexp_replace(trim(c::string), '\\s+', ' '))) H from raw r

-- ---------------------------------------------------------------------------------------------- DC KOLKATA
), hdr as (            -- the heading row of each sheet: the first row that holds 'G.E NO'
  select FILE_PATH, SHEET_NAME, ROW_NUM HDR_ROW, H,
         array_position('REMARKS'::variant, H) P_RMK1,
         array_position('BILTY NO./PROCESS'::variant, H) P_BILTY
  from norm where DEPT = 'DC KOLKATA VENDOR GRT' and array_contains('G.E NO'::variant, H)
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

-- ---------------------------------------------------------------------------------------------- DC SHED-C
), s_hdr as (          -- the main heading row of each sheet: the first row that holds 'S.NO'
  select FILE_PATH, SHEET_NAME, min(ROW_NUM) HDR_ROW
  from norm where DEPT = 'DC SHED-C VENDOR GRT' and array_contains('S.NO'::variant, H)
  group by FILE_PATH, SHEET_NAME
), s_names as (        -- each column's heading: the lowest text cell of the main heading row and the 2 rows under it
  select n.FILE_PATH, n.SHEET_NAME, f.index IDX, upper(regexp_replace(trim(f.value::string), '\\s+', ' ')) NM
  from norm n
  join s_hdr h on h.FILE_PATH = n.FILE_PATH and h.SHEET_NAME = n.SHEET_NAME and n.ROW_NUM between h.HDR_ROW and h.HDR_ROW + 2,
  lateral flatten(input => n.CELLS) f
  where is_varchar(f.value) and trim(f.value::string) <> ''
  qualify row_number() over (partition by n.FILE_PATH, n.SHEET_NAME, f.index order by n.ROW_NUM desc) = 1
), s_pos as (          -- the first column carrying each heading (GRT-BOX / VAL / APPROVED BY repeat further right)
  select FILE_PATH, SHEET_NAME,
    min(iff(NM = 'S.NO', IDX, null)) P_SNO,           min(iff(NM = 'DIV', IDX, null)) P_DIV,
    min(iff(NM = 'SUB-DIV', IDX, null)) P_SUB_DIV,     min(iff(NM = 'BILL NO', IDX, null)) P_BILL_NO,
    min(iff(NM = 'VENDOR CODE', IDX, null)) P_VND_CD,  min(iff(NM = 'CITY', IDX, null)) P_CITY,
    min(iff(NM = 'VENDOR NAME', IDX, null)) P_VND_NAME, min(iff(NM = 'DATE', IDX, null)) P_DATE,
    min(iff(NM = 'GRT NO', IDX, null)) P_GRT_NO,       min(iff(NM = 'GRT-BOX', IDX, null)) P_GRT_BOX,
    min(iff(NM = 'QTY', IDX, null)) P_GRT_QTY,         min(iff(NM = 'VAL', IDX, null)) P_GRT_VAL,
    min(iff(NM like 'FINAL HO STATUS%', IDX, null)) P_HO_STATUS,
    min(iff(NM = 'GRT-REASON', IDX, null)) P_REASON,   min(iff(NM = 'APPROVED BY', IDX, null)) P_APPROVED,
    min(iff(NM = 'REC-DT', IDX, null)) P_REC_DT,       min(iff(NM = 'DISPATCH-DT', IDX, null)) P_DISP_DT,
    min(iff(NM in ('REMARKS IF ANY', 'DISPATCH/CANCELE APROVAL'), IDX, null)) P_REMARKS,
    min(iff(NM = 'CLA STATUS', IDX, null)) P_CLA_STATUS,
    min(iff(NM = 'LR/BILTY NO', IDX, null)) P_LR,      min(iff(NM = 'TPT NAME', IDX, null)) P_TPT,
    min(iff(NM = 'VEHICLE NO.', IDX, null)) P_VEHICLE
  from s_names group by FILE_PATH, SHEET_NAME
), s_cells as (
  select n.FILE_PATH, n.FILE_NAME, n.FILE_MODIFIED, n.SNAPSHOT_DATE, n.LOADED_AT, n.SHEET_NAME, n.ROW_NUM,
    nullif(nullif(trim(get(n.CELLS, p.P_SNO)::string), ''), '-') C_SNO,
    nullif(nullif(trim(get(n.CELLS, p.P_DIV)::string), ''), '-') C_DIV,
    nullif(nullif(trim(get(n.CELLS, p.P_SUB_DIV)::string), ''), '-') C_SUB_DIV,
    nullif(nullif(trim(get(n.CELLS, p.P_BILL_NO)::string), ''), '-') C_BILL_NO,
    nullif(nullif(trim(get(n.CELLS, p.P_VND_CD)::string), ''), '-') C_VND_CD,
    nullif(nullif(trim(get(n.CELLS, p.P_CITY)::string), ''), '-') C_CITY,
    nullif(nullif(trim(get(n.CELLS, p.P_VND_NAME)::string), ''), '-') C_VND_NAME,
    nullif(nullif(trim(get(n.CELLS, p.P_DATE)::string), ''), '-') C_GE_DATE,
    nullif(nullif(trim(get(n.CELLS, p.P_GRT_NO)::string), ''), '-') C_GRT_NO,
    nullif(nullif(trim(get(n.CELLS, p.P_GRT_BOX)::string), ''), '-') C_GRT_BOX,
    nullif(nullif(trim(get(n.CELLS, p.P_GRT_QTY)::string), ''), '-') C_GRT_QTY,
    nullif(nullif(trim(get(n.CELLS, p.P_GRT_VAL)::string), ''), '-') C_GRT_VALUE,
    nullif(nullif(trim(get(n.CELLS, p.P_HO_STATUS)::string), ''), '-') C_HO_TO_CLA,
    nullif(nullif(trim(get(n.CELLS, p.P_REASON)::string), ''), '-') C_GRT_REASON,
    nullif(nullif(trim(get(n.CELLS, p.P_APPROVED)::string), ''), '-') C_APPROVED_BY,
    nullif(nullif(trim(get(n.CELLS, p.P_REC_DT)::string), ''), '-') C_HANDOVER_DT,
    nullif(nullif(trim(get(n.CELLS, p.P_DISP_DT)::string), ''), '-') C_DISPATCH_DT,
    nullif(nullif(trim(get(n.CELLS, p.P_REMARKS)::string), ''), '-') C_REMARKS,
    nullif(nullif(trim(get(n.CELLS, p.P_CLA_STATUS)::string), ''), '-') C_STATUS_REMARK,
    nullif(array_to_string(array_construct_compact(
      nullif(nullif(trim(get(n.CELLS, p.P_LR)::string), ''), '-'),
      nullif(nullif(trim(get(n.CELLS, p.P_TPT)::string), ''), '-'),
      nullif(nullif(trim(get(n.CELLS, p.P_VEHICLE)::string), ''), '-')), ' / '), '') C_BILTY,
    p.P_GRT_NO is null or p.P_GRT_QTY is null or p.P_REC_DT is null or p.P_VND_NAME is null LAYOUT_CHANGED
  from norm n
  join s_hdr h on h.FILE_PATH = n.FILE_PATH and h.SHEET_NAME = n.SHEET_NAME
  join s_pos p on p.FILE_PATH = n.FILE_PATH and p.SHEET_NAME = n.SHEET_NAME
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
where try_to_number(C_SNO) is not null and (C_GRT_NO is not null or C_GE_NO is not null)

union all

select
  'SHED-C' AS DC,
  iff(upper(trim(SHEET_NAME)) = 'VENDOR GRT PENDING', 'PENDING', 'DONE') AS STATUS,
  try_to_number(C_SNO) AS S_NO,
  null::string AS GE_NO,
  -- .xlsb dates arrive as Excel serial numbers (days since 30-Dec-1899); typed text dates are tried as well
  iff(try_to_number(C_GE_DATE) between 20000 and 80000, dateadd(day, try_to_number(C_GE_DATE), '1899-12-30'::date),
      coalesce(try_to_date(left(C_GE_DATE, 10), 'YYYY-MM-DD'), try_to_date(C_GE_DATE, 'DD.MM.YYYY'), try_to_date(C_GE_DATE, 'DD-MM-YYYY'),
               try_to_date(C_GE_DATE, 'DD/MM/YYYY'), try_to_date(C_GE_DATE, 'DD-MON-YYYY'), try_to_date(C_GE_DATE, 'DD-MON-YY'))) AS GE_DATE,
  upper(C_DIV) AS DIV, upper(C_SUB_DIV) AS SUB_DIV, null::string AS MAJ_CAT,
  regexp_replace(C_VND_CD, '\\.0$', '') AS VENDOR_CODE, upper(C_VND_NAME) AS VENDOR_NAME,
  regexp_replace(C_BILL_NO, '\\.0$', '') AS BILL_NO, null::string AS PO_NO, upper(C_CITY) AS CITY,
  null::string AS CONTACT_NO, regexp_replace(C_GRT_NO, '\\.0$', '') AS GRT_NO, null::string AS GST_NO,
  null::number(18, 2) AS BOX, null::number(18, 2) AS QTY, null::number(18, 2) AS VALUE,
  try_to_number(regexp_replace(replace(C_GRT_BOX, '..', '.'), '[^0-9.\\-]', ''), 18, 2) AS GRT_BOX,
  try_to_number(regexp_replace(replace(C_GRT_QTY, '..', '.'), '[^0-9.\\-]', ''), 18, 2) AS GRT_QTY,
  try_to_number(regexp_replace(replace(C_GRT_VALUE, '..', '.'), '[^0-9.\\-]', ''), 18, 2) AS GRT_VALUE,
  C_GRT_REASON AS GRT_REASON, null::string AS PROOF_VIDEO, null::string AS PROOF_PIC,
  C_APPROVED_BY AS APPROVED_BY, upper(C_REMARKS) AS REMARKS, upper(C_HO_TO_CLA) AS HO_TO_CLA,
  iff(try_to_number(C_HANDOVER_DT) between 20000 and 80000, dateadd(day, try_to_number(C_HANDOVER_DT), '1899-12-30'::date),
      coalesce(try_to_date(left(C_HANDOVER_DT, 10), 'YYYY-MM-DD'), try_to_date(C_HANDOVER_DT, 'DD.MM.YYYY'), try_to_date(C_HANDOVER_DT, 'DD-MM-YYYY'),
               try_to_date(C_HANDOVER_DT, 'DD/MM/YYYY'), try_to_date(C_HANDOVER_DT, 'DD-MON-YYYY'), try_to_date(C_HANDOVER_DT, 'DD-MON-YY'))) AS HANDOVER_DT,
  iff(try_to_number(C_DISPATCH_DT) between 20000 and 80000, dateadd(day, try_to_number(C_DISPATCH_DT), '1899-12-30'::date),
      coalesce(try_to_date(left(C_DISPATCH_DT, 10), 'YYYY-MM-DD'), try_to_date(C_DISPATCH_DT, 'DD.MM.YYYY'), try_to_date(C_DISPATCH_DT, 'DD-MM-YYYY'),
               try_to_date(C_DISPATCH_DT, 'DD/MM/YYYY'), try_to_date(C_DISPATCH_DT, 'DD-MON-YYYY'), try_to_date(C_DISPATCH_DT, 'DD-MON-YY'))) AS DISPATCH_DT,
  C_BILTY AS BILTY_NO, upper(C_STATUS_REMARK) AS STATUS_REMARK,
  FILE_NAME, SHEET_NAME, ROW_NUM, FILE_MODIFIED, SNAPSHOT_DATE, LOADED_AT, LAYOUT_CHANGED
from s_cells
where try_to_number(C_SNO) is not null and C_GRT_NO is not null;

grant select on view V2RETAIL.PULSE.V_DC_VENDOR_GRT to role PULSE_SVC_ROLE;
