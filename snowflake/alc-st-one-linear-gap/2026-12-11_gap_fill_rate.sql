create or replace view V2RETAIL.PULSE.V_RPT_ALC_ST_ONE_LINEAR_GAP copy grants(
	REPORT_DATE,
	ARS_SESSION,
	C_A,
	C_B,
	C_D,
	GAP,
	C_BF,
	C_BL,
	C_BR,
	C_BS,
	C_BT,
	C_BU,
	C_CN,
	C_CT,
	C_CV,
	C_CW,
	C_CX,
	C_CY,
	C_CZ,
	C_DA,
	C_DB,
	LATEST_SESSION
) COMMENT='08-Dec-2026 (3rd version, user screenshot: only the 19 columns of the CMD explorer view + GAP): ST-ONE LINEAR GAP = every column of PULSE.V_RPT_ALC_MRST_ST_ONE_CMD_LATEST (01-ST-ONE-LINER CMD, table ALC_MRST_ST_ONE_CMD_LATEST, last 10 days of ARS runs) + GAP: GAP when ST-TTL STK-Q (AFT ALC) C_BU / (MBQ) ST-TTL C_BL is above 120% or below 80%, else OK. 1st version (store, MBQ, stock, fill rate only, from V_RPT_ALC_MRST_ST_ONE) in bak_20261208bview_before.sql. | 08-Dec-2026 (user, format MR-ST-MJ-ALC-GAP-REPORT-2026-12-06-V2 01-ST-ONE-LINER CMD formulas): last 3 columns counted from ST-MJ (PULSE.V_RPT_ALC_ST_MJ_LATEST, same ARS session + store): C_CZ = REQ (BEFORE)>5 and TTL-REM-MSA>50 and TTL ALC-Q=0; C_DA = REQ (BEFORE)>5 and TTL-REM-MSA<50; C_DB = FR% (BEFORE)>110% and TTL ALC-Q>0. Format also zeroes stores whose SCHLD ST=0, but that list is typed by hand in the format and does not match ARS column O, so not applied.'
 as
with mj as (
  -- exact formulas of MR-ST-MJ-ALC-GAP-REPORT 01-ST-ONE-LINER CMD (CZ/DA/DB) over 02-ST-MJ
  select ARS_SESSION, ST_CD,
    count_if(REQ_BEFORE>5 and TTL_REM_MSA>50 and TTL_ALC_Q=0) CZ,   -- MJ WITH REQ & MSA BUT ZERO ALC
    count_if(REQ_BEFORE>5 and TTL_REM_MSA<50) DA,                    -- MJ WITH REQ BUT ZERO MSA
    count_if(FR_BEFORE>1.1 and TTL_ALC_Q>0) DB                       -- MJ WITH EXCESS STK
  from V2RETAIL.PULSE.V_RPT_ALC_ST_MJ_LATEST
  where ARS_SESSION in (select distinct ARS_SESSION from V2RETAIL.PULSE.V_RPT_ALC_MRST_ST_ONE_CMD_LATEST)
  group by 1,2)
select t.REPORT_DATE, t.ARS_SESSION, t.C_A, t.C_B, t.C_D,
  case when nvl(t.C_BT,0) <= 0 then null   -- 11-Dec-2026 (user): GAP only when TTL ALC-Q > 0
       when coalesce(t.C_CN, t.C_BU / nullif(t.C_BL,0)) < 0.8 then 'LOW FILL RATE'
       when coalesce(t.C_CN, t.C_BU / nullif(t.C_BL,0)) > 1.3 then 'HIGH FILL RATE'
       when coalesce(t.C_CN, t.C_BU / nullif(t.C_BL,0)) is not null then 'OK' end as GAP,
  t.C_BF, t.C_BL, t.C_BR, t.C_BS, t.C_BT, t.C_BU, t.C_CN, t.C_CT, t.C_CV, t.C_CW, t.C_CX, t.C_CY,
  m.CZ as C_CZ, m.DA as C_DA, m.DB as C_DB, t.LATEST_SESSION
from V2RETAIL.PULSE.V_RPT_ALC_MRST_ST_ONE_CMD_LATEST t
left join mj m on m.ARS_SESSION=t.ARS_SESSION and m.ST_CD=t.C_A;
