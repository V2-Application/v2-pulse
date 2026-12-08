create or replace task V2RETAIL.PULSE.TSK_BM_CKPT_DAILY
  warehouse = V2_WH
  schedule = 'USING CRON 20 7,11,15 * * * Asia/Kolkata'
  comment = 'B&M Head Cockpit (V2Pulse /bm/cockpit): rebuilds today in PULSE.BM_CKPT_FACT (~50 s). 20 min after TSK_CEO_CKPT_DAILY, which refreshes the category budget share it reads.'
  as call V2RETAIL.PULSE.SP_BM_CKPT_BUILD();
alter task V2RETAIL.PULSE.TSK_BM_CKPT_DAILY resume;
show tasks like 'TSK_BM_CKPT_DAILY' in schema V2RETAIL.PULSE;
