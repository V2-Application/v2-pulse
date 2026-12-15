-- 10-Dec-2026: removes the SECOND ATTENDANCE REPORT views (source table GOLD.DC_SECOND_ATTENDANCE_REPORT is not ours and is left alone).
-- V2Pulse items using them: master dc-second-att-report (+ older -summary/-process/-detail), dataset dc_second_att.
drop view if exists V2RETAIL.PULSE.V_DC_SECOND_ATT_ALL;
drop view if exists V2RETAIL.PULSE.V_DC_SECOND_ATT_ROLE;
drop view if exists V2RETAIL.PULSE.V_DC_SECOND_ATT_SUMMARY;
drop view if exists V2RETAIL.PULSE.V_DC_SECOND_ATT_PROCESS;
drop view if exists V2RETAIL.PULSE.V_DC_SECOND_ATT_DETAIL;
