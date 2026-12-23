-- 23-Dec-2026 (V64150): GAP of Hourly Scanning Dashboard / Hourly Scanning Report (SCM > ... > MSA > HOURLY SCANNING REPORT, Gap side):
-- "the gap condition is PRODUCTIVITY IS LESS THAN 95%". Productivity = PERCENTAGE DAY (PCT_DAY = the picker's day ACT qty /
-- benchmark, stored as a fraction). Gap = picker-days with PCT_DAY < 0.95. Picker-days with no benchmark (PCT_DAY blank) can't be
-- measured and are left out. Same columns as the source, so the copied report and dashboard work unchanged.
-- SCM_HOURLY_SCANNING is DATA_PLATFORM_ADMIN's table, rebuilt by its own task: only read here, never changed.

create or replace view V2RETAIL.PULSE.V_SCM_HOURLY_SCANNING_GAP copy grants
  COMMENT='Hourly Scanning GAP: picker-days whose productivity (PCT_DAY, day ACT qty / benchmark) is below 95%'
as
select * from V2RETAIL.PULSE.SCM_HOURLY_SCANNING
 where PCT_DAY < 0.95;

grant select on view V2RETAIL.PULSE.V_SCM_HOURLY_SCANNING_GAP to role PULSE_SVC_ROLE
