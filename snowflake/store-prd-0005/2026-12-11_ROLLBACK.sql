-- ROLLBACK of the 11-Dec-2026 STORE PRD-0005 change. First point the V2Pulse master back to Anupam's view
-- (node Scripts/v2p/prd0005_mv.js restore -> source V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU_ART, 36 columns), then:
alter task if exists V2RETAIL.PULSE.TASK_REFRESH_STORE_PRD_0005_MV suspend;
drop task if exists V2RETAIL.PULSE.TASK_REFRESH_STORE_PRD_0005_MV;
drop table if exists V2RETAIL.PULSE.WM_STORE_PRD_0005_HU_ART_MV;
drop view if exists V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU_ART_MV;
