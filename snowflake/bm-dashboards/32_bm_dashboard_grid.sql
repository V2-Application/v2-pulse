-- B&M DASHBOARD - Excel grid (14-Dec-2026, Pinku: "enhance the report same like the GRC PO pend wise report grid format, with
-- filter and everything"). The MIS grid /mis/bm-dsbd (pulse/modules/mis_bm_dsbd_explorer.py), shown inside the dynamic report
-- B&M DASHBOARD (Reports > B&M > SALES) by pulse/static/assets/pulse-bmdsbd.js, reads this stored copy of the report's own
-- dataset view PULSE.V_BI_BM_DASHBOARD for its latest REPORT_DATE (~120 sub-division rows). The view takes ~5 s a query and
-- the grid asks several per page, so it is stored; refreshed 11:50 / 18:50 IST, after PULSE.TASK_BUILD_BM_DASHBOARD_SUBDIV
-- (11:30 / 18:30 IST).
-- Run as DATA_PLATFORM_ADMIN; run the WHOLE file (Run All).
-- Undo: drop task V2RETAIL.PULSE.TSK_BM_DASHBOARD_GRID; drop table V2RETAIL.PULSE.BM_DASHBOARD_GRID;
use role DATA_PLATFORM_ADMIN;

create or replace table V2RETAIL.PULSE.BM_DASHBOARD_GRID
  comment = 'V2Pulse: B&M DASHBOARD Excel grid (/mis/bm-dsbd) - latest REPORT_DATE of PULSE.V_BI_BM_DASHBOARD. snowflake/bm-dashboards/32'
as
select * from V2RETAIL.PULSE.V_BI_BM_DASHBOARD
where REPORT_DATE = (select max(REPORT_DATE) from V2RETAIL.PULSE.V_BI_BM_DASHBOARD);

grant select on table V2RETAIL.PULSE.BM_DASHBOARD_GRID to role PULSE_SVC_ROLE;

create or replace task V2RETAIL.PULSE.TSK_BM_DASHBOARD_GRID
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 50 11,18 * * * Asia/Kolkata'
as
  insert overwrite into V2RETAIL.PULSE.BM_DASHBOARD_GRID
  select * from V2RETAIL.PULSE.V_BI_BM_DASHBOARD
  where REPORT_DATE = (select max(REPORT_DATE) from V2RETAIL.PULSE.V_BI_BM_DASHBOARD);

alter task V2RETAIL.PULSE.TSK_BM_DASHBOARD_GRID resume;

-- Check: select count(*), max(REPORT_DATE), max(DATA_DATE), max(LAST_REFRESHED), sum(PPT_V_TOTAL), sum(SALE_MTD)
--        from V2RETAIL.PULSE.BM_DASHBOARD_GRID;
-- Refresh now by hand:  execute task V2RETAIL.PULSE.TSK_BM_DASHBOARD_GRID;
