-- 15-Dec-2026 (user: "AKS_SILVER.SLV_DIM_STORE AS STORE MASTER"): Allocation > ALLOCATION > MASTER > STORE MASTER, opened in the
-- allocation explorer /mis/alc-explorer?rpt=alc-store-master.
-- Source: V2RETAIL.AKS_SILVER.SLV_DIM_STORE (table, one row per store: 659 on 15-Dec, ST_CD unique) - cluster, RDC, hub, status,
-- opening date, area, state, reference store / group, book-fold, festival flags, winter group, APF, puja status, plant type.
-- Added: ZONE / REG from the MIS store master. Dates and reference-group numbers as text (drill / Detail columns).
-- No month in the source: ARS_SESSION = 'LIVE' (the explorer's dropdown has one option), MONTH_DT = today (IST).
-- Run as DATA_PLATFORM_ADMIN (it has SELECT on the source).
CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_RPT_ALC_STORE_MASTER
  COMMENT = 'STORE MASTER (Allocation library): AKS_SILVER.SLV_DIM_STORE + zone / region. deploy\\36_alc_store_master_view.sql'
AS
WITH sm AS (
    SELECT TRIM(ST_CD) AS K, ZONE, REG
      FROM V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER
   QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY UPDATED_AT DESC NULLS LAST) = 1
)
SELECT CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS MONTH_DT,
       'LIVE' AS ARS_SESSION,
       COALESCE(sm.ZONE, 'NA') AS ZONE,
       COALESCE(sm.REG, 'NA') AS REG,
       TRIM(d.ST_CD) AS ST_CD,
       d.ST_NM,
       d.CLUSTER,
       d.RDC_CD,
       d.RDC_NM,
       d.HUB_CD,
       d.HUB_NM,
       d.STATUS,
       TO_CHAR(d.OP_DATE, 'YYYY-MM-DD') AS OP_DATE,
       d.AREA,
       d.STATE,
       d.REF_STATE,
       d.REF_ST_CD,
       d.REF_ST_NM,
       TO_VARCHAR(d.REF_GRP_NEW) AS REF_GRP_NEW,
       TO_VARCHAR(d.REF_GRP_OLD) AS REF_GRP_OLD,
       d.BK_FLD_STATUS,
       d.IS_DIMAPUR_MODEL,
       d.D_PUJA,
       d.DIWALI,
       d.CHHAT,
       d.EID,
       d.B_EID,
       d.UGADI,
       d.HOLI,
       d.G_PUJA,
       d.S_PUJA,
       d.P_ASTHMI,
       d.PONGAL,
       d.RAJJO,
       d.BIHU,
       d.CHAITRO,
       d.WINTER_GROUP,
       d.APF,
       TO_CHAR(d.UPDATED_AT, 'YYYY-MM-DD HH24:MI') AS UPDATED_AT,
       d.PUJA_STAT,
       d.PLANT_TYPE
  FROM V2RETAIL.AKS_SILVER.SLV_DIM_STORE d
  LEFT JOIN sm ON sm.K = TRIM(d.ST_CD);

-- If created by another role (e.g. ACCOUNTADMIN through the MCP), hand it to DPA:
GRANT OWNERSHIP ON VIEW V2RETAIL.PULSE.V_RPT_ALC_STORE_MASTER TO ROLE DATA_PLATFORM_ADMIN COPY CURRENT GRANTS;
GRANT SELECT ON VIEW V2RETAIL.PULSE.V_RPT_ALC_STORE_MASTER TO ROLE PULSE_SVC_ROLE;
