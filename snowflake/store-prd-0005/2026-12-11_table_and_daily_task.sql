-- 11-Dec-2026 (user OK): the view V_WM_STORE_PRD_0005_HU_ART_MV takes ~30 s per page -> the V2Pulse master reads this table,
-- refilled after Anupam's 07:00 GOLD.STORE_PRD_0005_HU_ART build.
create or replace table V2RETAIL.PULSE.WM_STORE_PRD_0005_HU_ART_MV as select * from V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU_ART_MV;
grant select on table V2RETAIL.PULSE.WM_STORE_PRD_0005_HU_ART_MV to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.WM_STORE_PRD_0005_HU_ART_MV to role PROGRAMMER_DEV_ROLE;
create or replace task V2RETAIL.PULSE.TASK_REFRESH_STORE_PRD_0005_MV
  warehouse = V2_WH
  schedule = 'USING CRON 40 7,10 * * * Asia/Kolkata'
  comment = 'STORE PRD-0005 HU x Article + 0005 opening / 0005<->0018 / closing TD-MTD (V2Pulse wm-store-prd-0005-hu-art). Scripts/sf/store_prd_0005'
as insert overwrite into V2RETAIL.PULSE.WM_STORE_PRD_0005_HU_ART_MV select * from V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU_ART_MV;
alter task V2RETAIL.PULSE.TASK_REFRESH_STORE_PRD_0005_MV resume;
