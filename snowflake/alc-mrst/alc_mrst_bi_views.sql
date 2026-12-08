-- V2Pulse BI datasets of the MR-ST-MJ-ALC-GAP-REPORT dashboard (pulse/modules/alc_mrst_catalog.py).
-- Run by publish.py after every publish (cheap; keeps the views in step with the tables).

-- every gap the report flags, one row per check x flagged store / store-MJ / MJ / gen-colour
create or replace view V2RETAIL.PULSE.V_BI_ALC_MRST_GAPS as
select g.*, h.ZONE_CODE, h.REGION_CODE,
       iff(g.ST_CD is not null, g.ST_CD, null) GAP_ST_CD,
       iff(g.MAJ_CAT is not null, g.MAJ_CAT, null) GAP_MAJ_CAT,
       iff(g.GEN_ART is not null, g.GEN_ART || '-' || coalesce(g.CLR, ''), null) GAP_GEN_CLR
from V2RETAIL.SILVER.ALC_MRST_GAPS g
left join V2RETAIL.PULSE.V_STORE_HIERARCHY h on h.STORE_CODE = g.ST_CD;

-- rows checked and gaps per report date x check x SEG x DIV (gap %, trend)
create or replace view V2RETAIL.PULSE.V_BI_ALC_MRST_CHECKS as
select * from V2RETAIL.SILVER.ALC_MRST_CHECKS;

-- the allocation position: 02-ST-MJ quantities, store x major category
create or replace view V2RETAIL.PULSE.V_BI_ALC_MRST_STMJ as
select s.REPORT_DATE, s.SESSION_ID, s."A" ST_CD, s."C" ST_NM, s."B" ST_STAT, s."E" RDC, s."G" SEG, s."H" "DIV",
       s."I" SUB_DIV, s."J" MAJ_CAT, s."K" MJ_STAT, s."L" SSN, iff(s."N" = s."A", 'Y', 'N') SCHLD,
       h.ZONE_CODE, h.REGION_CODE,
       s."T" BGT_GND, s."U" ALC_GND, s."W" SALE_L7D, s."BJ" DC_PEND_Q,
       s."BM" BGT_DISP, s."BN" ALC_DISP, s."BS" BGT_MBQ, s."BT" ALC_MBQ, s."BV" ART_EXCESS_STK, s."BW" STK_BEFORE,
       s."CB" DH24_ALC_Q, s."CC" DW01_ALC_Q, s."CD" ALC_Q, s."CE" STK_AFTER,
       s."DC" SHORT_Q, s."DD" SHORT_DISP_Q, s."DE" EXCESS_Q, s."DF" EXCESS_ALC_Q,
       iff(s."BT" > 0 and s."CE" / s."BT" < 0.8, 1, 0) LOW_FR_FLAG, iff(s."BT" > 0 and s."CE" / s."BT" > 1.2, 1, 0) HIGH_FR_FLAG
from V2RETAIL.SILVER.ALC_MRST_ST_MJ s
left join V2RETAIL.PULSE.V_STORE_HIERARCHY h on h.STORE_CODE = s."A";

grant select on view V2RETAIL.PULSE.V_BI_ALC_MRST_GAPS to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_BI_ALC_MRST_CHECKS to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_BI_ALC_MRST_STMJ to role PULSE_SVC_ROLE;
