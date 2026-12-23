create or replace view V2RETAIL.PULSE.V_HR_SEP_DONE_AFTER_10_DAYS
comment='6.1.1 SEPERATION DONE AFTER 10 DAYS: rows of PULSE.V_HR_SEP_LPUNCH_VS_SEP_GAP (V-codes separated in FY 2026-27 whose separation date is later than the last valid punch) where the gap (separation date - last punch date) is more than 10 days. 16-Dec-2026.'
as
select * from V2RETAIL.PULSE.V_HR_SEP_LPUNCH_VS_SEP_GAP where LPUNCH_VS_SEP_AGEING > 10;
grant select on view V2RETAIL.PULSE.V_HR_SEP_DONE_AFTER_10_DAYS to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_HR_SEP_DONE_AFTER_10_DAYS to role PROGRAMMER_DEV_ROLE;
