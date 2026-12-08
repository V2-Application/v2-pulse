create table if not exists V2RETAIL.PULSE.CEO_CKPT_CELL (
  AS_OF date not null,
  ROW_CODE varchar not null,
  CELL_CODE varchar not null,
  PERIOD varchar not null,
  N number(18,0),
  VAL number(22,2),
  QTY number(22,2),
  BGT number(22,2),
  PCT float,
  NOTE varchar,
  BUILT_AT timestamp_ntz default convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz
) comment = 'CEO Cockpit (V2Pulse, dept CEO Office): one row per cockpit cell x period per day. Built by PULSE.SP_CEO_CKPT_BUILD.';
create table if not exists V2RETAIL.PULSE.CEO_CKPT_DRILL (
  AS_OF date not null,
  ENT_TYPE varchar not null,
  PERIOD varchar not null,
  ENT_CODE varchar,
  ENT_NAME varchar,
  GRP1 varchar,
  GRP2 varchar,
  M1 float, M2 float, M3 float, M4 float, M5 float, M6 float, M7 float, M8 float,
  FLAGS varchar
) comment = 'CEO Cockpit drill rows: one row per entity (store, sub-division, RDC, hub, lane, division) x period; FLAGS lists the ROW:CELL exceptions the entity falls in.';
create table if not exists V2RETAIL.PULSE.CEO_CKPT_RUN (
  AS_OF date, SECTION varchar, STATUS varchar, ERROR varchar,
  BUILT_AT timestamp_ntz default convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz
) comment = 'CEO Cockpit build log: one row per section per build.';
create table if not exists V2RETAIL.PULSE.CEO_CKPT_MC_SHARE (
  MONTH date, ST_CD varchar, MAJ_CAT varchar, SHARE float
) comment = 'CEO Cockpit: store x major-category share of the month sale plan (BUDGET_SALE_BGT_ST_MAJ_CAT_SALE_V_PLAN_<MON>), used to split the store-day budget of GOLD.MIS_STORE_DAY to categories.';
grant select on table V2RETAIL.PULSE.CEO_CKPT_CELL to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.CEO_CKPT_DRILL to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.CEO_CKPT_RUN to role PULSE_SVC_ROLE;
