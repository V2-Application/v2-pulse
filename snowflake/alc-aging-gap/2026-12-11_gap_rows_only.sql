create or replace view V2RETAIL.PULSE.V_RPT_ALC_AGING_GAP copy grants
comment='09-Dec-2026 (user, format Desktop\AGING GAP REPORT.xlsx): company x MAJ-CAT x GEN-ART x CLR per ARS run, from 04-CO-ART (PULSE.V_RPT_ALC_MRST_CO_ART_LATEST, same ARS sessions/report dates). ACC DEN = most common ACC_DENSITY of the MJ across stores in 02-ST-MJ (V_RPT_ALC_ST_MJ_LATEST, same session). AGING GAP = format formula IF(AND(CO.MJ-SH>1000, F-LAST AGING DAYS>15, TTL ALC-Q=0, TTL REM MSA-Q AFT ALLOC>50, TTL ST-STK AFTER ALC=0),"NEED ALC IN ART",""). 11-Dec-2026 (user): only rows with AGING GAP = NEED ALC IN ART are kept.'
as
with den as (
  select ARS_SESSION, MJ, mode(ACC_DENSITY) ACC_DEN from V2RETAIL.PULSE.V_RPT_ALC_ST_MJ_LATEST group by 1,2)
select a.REPORT_DATE, a.ARS_SESSION,
  a.C_E SEG, a.C_F "DIV", a.C_G SUB_DIV, a.C_H MAJ_CAT, a.C_I GEN_ART, a.C_L CLR, a.C_T RNG_SEG, a.C_U FAB_MAIN_MVGR_1, a.C_Z SSN,
  d.ACC_DEN, a.C_AB F_LAST_AGING_DAYS, a.C_AZ TTL_ST_STK_AFTER_ALC, a.C_BX TTL_ALC_Q, a.C_CA TTL_REM_MSA_AFT_ALLOC, a.C_CD CO_MJ_SH,
  iff(nvl(a.C_CD,0) > 1000 and nvl(a.C_AB,0) > 15 and nvl(a.C_BX,0) = 0 and nvl(a.C_CA,0) > 50 and nvl(a.C_AZ,0) = 0, 'NEED ALC IN ART', null) AGING_GAP,
  a.LATEST_SESSION
from V2RETAIL.PULSE.V_RPT_ALC_MRST_CO_ART_LATEST a
left join den d on d.ARS_SESSION = a.ARS_SESSION and d.MJ = a.C_H
-- 11-Dec-2026 (user): only the gap rows (AGING GAP blank rows not shown)
where nvl(a.C_CD,0) > 1000 and nvl(a.C_AB,0) > 15 and nvl(a.C_BX,0) = 0 and nvl(a.C_CA,0) > 50 and nvl(a.C_AZ,0) = 0;
grant select on view V2RETAIL.PULSE.V_RPT_ALC_AGING_GAP to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_RPT_ALC_AGING_GAP to role PROGRAMMER_DEV_ROLE;
