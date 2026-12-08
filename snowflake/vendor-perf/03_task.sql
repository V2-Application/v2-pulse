-- Daily rebuild of SILVER.VND_PERF_PO_LINE for the V2Pulse Vendor Performance Report (B&M).
create or replace task V2RETAIL.SILVER.TASK_VND_PERF_DAILY
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 30 9 * * * Asia/Kolkata'
  comment = 'V2Pulse B&M > Vendor Performance Report: SILVER.SP_VND_PERF_BUILD() rebuilds SILVER.VND_PERF_PO_LINE'
as call V2RETAIL.SILVER.SP_VND_PERF_BUILD();
alter task V2RETAIL.SILVER.TASK_VND_PERF_DAILY resume;
show tasks like 'TASK_VND_PERF_DAILY' in schema V2RETAIL.SILVER;
