create or replace task V2RETAIL.PULSE.TSK_CEO_CKPT_DAILY
  warehouse = V2_WH
  schedule = 'USING CRON 0 7,11,15 * * * Asia/Kolkata'
  comment = 'CEO Cockpit (V2Pulse > CEO Office): rebuilds yesterday in PULSE.CEO_CKPT_*. 09:45 after the fill-rate / sale-mart builds, 14:00 to pick up late PO / OTB / in-transit refreshes.'
  as call V2RETAIL.PULSE.SP_CEO_CKPT_BUILD();
alter task V2RETAIL.PULSE.TSK_CEO_CKPT_DAILY resume;
show tasks like 'TSK_CEO_CKPT_DAILY' in schema V2RETAIL.PULSE;
