-- 07: the last SD payment date per site (applied 22-Dec-2026; without it the /bd-sd-report page shows "not available").
-- SD MASTER (OPENED STR, UPC STR) has a PAYMENT DATE after TOKEN and after each SD. The GOLD copy of the sheet loses them (its columns
-- shift by one where a column is blank), so they are read from the same snapshot as V_BD_SD_REPORT_SITE. Feeds "Balance ageing" and LAST PAID.

create or replace view V2RETAIL.PULSE.V_BD_SD_LAST_PAYMENT
comment = 'BD SD MASTER: last SD payment date per site (latest of the PAYMENT DATE columns). Feeds /bd-sd-report.'
as
with latest as (
  select SHEET_NAME, ROW_NUM, CELLS, LOADED_AT
  from V2RETAIL.BRONZE.DEPT_DASHBOARD_RAW
  where FILE_NAME = 'SD MASTER.xlsx' and upper(FILE_PATH) like '%09-MASTER%49- SD MASTER%'
  qualify dense_rank() over (order by SNAPSHOT_DATE desc, FILE_MODIFIED desc) = 1
), norm as (
  select SHEET_NAME, ROW_NUM, CELLS, transform(CELLS, c -> upper(trim(c::string))) H
  from latest where SHEET_NAME in ('OPENED STR', 'UPC STR')
  qualify row_number() over (partition by SHEET_NAME, ROW_NUM order by LOADED_AT desc) = 1
), hdr as (
  select SHEET_NAME, ROW_NUM HDR_ROW, array_position('ST CD'::variant, H) CODE_AT, H from norm where array_contains('ST CD'::variant, H)
  qualify row_number() over (partition by SHEET_NAME order by ROW_NUM) = 1
), cols as (
  select h.SHEET_NAME, h.HDR_ROW, h.CODE_AT, f.index AT from hdr h, lateral flatten(input => h.H) f where f.value::string = 'PAYMENT DATE'
)
select upper(trim(get(n.CELLS, c.CODE_AT)::string)) SITE_CODE, max(coalesce(try_to_date(left(get(n.CELLS, c.AT)::string, 10), 'YYYY-MM-DD'),
  iff(regexp_like(get(n.CELLS, c.AT)::string, '[0-9]{5}'), dateadd(day, try_to_number(get(n.CELLS, c.AT)::string), '1899-12-30'::date), null))) LAST_PAID   -- some cells are Excel day numbers
from norm n join cols c on c.SHEET_NAME = n.SHEET_NAME and n.ROW_NUM > c.HDR_ROW
where trim(get(n.CELLS, c.CODE_AT)::string) <> ''
group by 1;

grant select on view V2RETAIL.PULSE.V_BD_SD_LAST_PAYMENT to role PULSE_SVC_ROLE;
