create or replace view V2RETAIL.PULSE.V_WM_RDC_BLANK_BINTYPE copy grants
comment = 'RDC BLANK BIN TYPE (V2Pulse tab of RDC-MSA-BIN-MVT-RPT): E01/E03 pick bins with stock whose bin type (LAGP.LPTYP F1/G1) is blank, bin x article, last movement, how stock came in, why blank. Source GOLD.RDC_BLANK_BINTYPE_STK, rebuilt daily 06:00 IST.'
as select *, iff(STK_QTY > 0, ARTICLE, null) as STK_ART_KEY from V2RETAIL.GOLD.RDC_BLANK_BINTYPE_STK;
grant select on view V2RETAIL.PULSE.V_WM_RDC_BLANK_BINTYPE to role PULSE_SVC_ROLE;
create or replace task V2RETAIL.GOLD.TASK_RDC_BLANK_BINTYPE
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 0 6 * * * Asia/Kolkata'
  comment = 'RDC blank bin type tab (Pulse dashboard 52bab60b) - daily 06:00 IST'
as call V2RETAIL.GOLD.SP_RDC_BLANK_BINTYPE();
alter task V2RETAIL.GOLD.TASK_RDC_BLANK_BINTYPE resume;
show tasks like 'TASK_RDC_BLANK_BINTYPE' in schema V2RETAIL.GOLD;
select count(*), count(distinct RDC_BIN), max(LAST_REFRESHED) from V2RETAIL.PULSE.V_WM_RDC_BLANK_BINTYPE;
