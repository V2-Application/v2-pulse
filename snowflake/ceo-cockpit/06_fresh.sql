create table if not exists V2RETAIL.PULSE.CEO_CKPT_FRESH (AS_OF date, ROW_CODE varchar, SRC varchar, SRC_REFRESHED_AT timestamp_ntz, DATA_DATE date) comment = 'CEO Cockpit: per row, when its source last refreshed (IST) and the latest data day it holds.';
grant select on table V2RETAIL.PULSE.CEO_CKPT_FRESH to role PULSE_SVC_ROLE;
