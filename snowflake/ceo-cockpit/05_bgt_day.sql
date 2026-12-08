create table if not exists V2RETAIL.PULSE.CEO_CKPT_BGT_DAY (ST_CD varchar, DT date, BGT float, SRC varchar) comment = 'CEO Cockpit: store-day sale budget (MIS_STORE_DAY where the store has one that month, else AUTO_SALE_FINAL team plan spread flat).';
alter table V2RETAIL.PULSE.CEO_CKPT_DRILL add column if not exists M9 float;
