---
name: v2pulse-alc-store-master
description: Reports > Allocation > ALLOCATION > MASTER > STORE MASTER (15-Dec-2026) - AKS_SILVER.SLV_DIM_STORE as an allocation explorer; also the empty CONTRIBUTION % folder made the same day
metadata:
  type: reference
  modified: 2026-12-15
---

What: user asked "AKS_SILVER.SLV_DIM_STORE AS STORE MASTER". Third report in Allocation > ALLOCATION > MASTER, same pattern as
[[v2pulse-alc-disp-master]] and [[v2pulse-alc-auto-sale-live]].

## Source
`V2RETAIL.AKS_SILVER.SLV_DIM_STORE` (BASE TABLE, AKS-loaded, owner ACCOUNTADMIN; SELECT to DPA and PULSE_MIS_ROLE, not to
PULSE_SVC_ROLE). One row per store, ST_CD unique: 659 on 15-Dec. 37 columns: ST_NM, CLUSTER, RDC_CD/NM, HUB_CD/NM, STATUS
(OLD / NEW ...), OP_DATE, AREA, STATE, REF_STATE / REF_ST_CD / REF_ST_NM / REF_GRP_NEW / REF_GRP_OLD, BK_FLD_STATUS,
IS_DIMAPUR_MODEL, festival flags (D_PUJA, DIWALI, CHHAT, EID, B_EID, UGADI, HOLI, G_PUJA, S_PUJA, P_ASTHMI, PONGAL, RAJJO, BIHU,
CHAITRO), WINTER_GROUP, APF, UPDATED_AT, PUJA_STAT, PLANT_TYPE. 212 of its 659 stores are not in SLV_MIS_STORE_MASTER (ZONE 'NA').

## Objects
- View `V2RETAIL.PULSE.V_RPT_ALC_STORE_MASTER` (deploy\36_alc_store_master_view.sql, owner DPA, SELECT to PULSE_SVC_ROLE):
  every column + ZONE / REG from the MIS store master; OP_DATE, UPDATED_AT, REF_GRP_* as text. No month in the source, so
  ARS_SESSION = 'LIVE' and MONTH_DT = today (IST): the explorer's dropdown has one option, "LIVE". Totals = source
  (659 stores, AREA 7,118,164.22, APF avg 23.25).
- Explorer `alc-store-master`: measures STORES (COUNT), AREA (SUM), APF (AVG); everything else is a drill / Detail column.
  Drill presets: ZONE > REGION > STATE > ST_CD and RDC_CD > HUB_CD > CLUSTER.
- Library: rpt.report `alc-store-master` in MASTER: deploy\add_alc_store_master.sql/.bat. Stamp 20261215stm.

## CONTRIBUTION % folder (same day) - removed
User asked for a "CONTRIBUTION %" heading for ~8 reports; it was made under ALLOCATION, moved inside MASTER ("i wanted it where the
other files were created"), then removed ("remove the contr% folder...just drop these files in master folder"): the 8 reports now sit
directly in MASTER, the folder is archived (local id a8c44023-f406-4020-8ef7-5001178f6eaf). See [[v2pulse-alc-contribution]].

## State (15-Dec-2026)
- Done: view in Snowflake; report row + folder in the LOCAL database; checked on localhost:8882.
- Not done: share deploy (pulse_deploy.sh + update.bat), then add_alc_disp_master.bat, add_alc_auto_sale_live.bat,
  add_alc_store_master.bat, add_alc_contribution_reports.bat on the server.
