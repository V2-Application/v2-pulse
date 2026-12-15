-- 15-Dec-2026 (user: "use v2retail.aks_gold.vw_alloc_desp as DISPLAY MASTER"): Allocation > ALLOCATION > MASTER >
-- DISPLAY MASTER, opened in the allocation explorer /mis/alc-explorer?rpt=alc-disp-master.
-- Source: V2RETAIL.AKS_GOLD.VW_ALLOC_DESP (Planning > Open Stock > Alloc Disp, live over AKS_OPS.ALLOC_DESP), one row per
-- ST_CD x MAJ_CAT x MONTH_YEAR (checked unique: 233,382 rows for DEC-2026, 516 stores, 453 MAJ_CATs).
-- Added: store name / zone / region / RDC / status from the MIS store master (all 516 stores match) and SEG / DIV / SUB_DIV
-- from DIM_PRODUCT_V2 (most common hierarchy row per MAJ_CAT; 452 of 453 MAJ_CATs match, the miss shows 'NA').
-- ARS_SESSION = MONTH_YEAR: the explorer's dropdown (engine PICK) is the month; MONTH_DT is its date column.
-- Run as DATA_PLATFORM_ADMIN (it has SELECT on the source; PULSE_SVC_ROLE reads through this view).
CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_RPT_ALC_DISP_MASTER
  COMMENT = 'DISPLAY MASTER (Allocation library): AKS_GOLD.VW_ALLOC_DESP + store master + MAJ_CAT hierarchy. deploy\\34_alc_disp_master_view.sql'
AS
WITH sm AS (
    SELECT TRIM(ST_CD) AS K, ST_NM, ZONE, REG, RDC_CD, ST_STAT
      FROM V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER
   QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY UPDATED_AT DESC NULLS LAST) = 1
), p AS (
    SELECT MAJ_CAT, SEG, DIV, SUB_DIV, COUNT(*) AS N
      FROM V2RETAIL.GOLD.DIM_PRODUCT_V2
     WHERE MAJ_CAT IS NOT NULL
     GROUP BY 1, 2, 3, 4
   QUALIFY ROW_NUMBER() OVER (PARTITION BY MAJ_CAT ORDER BY N DESC, SEG) = 1
)
SELECT TRY_TO_DATE('01-' || TRIM(d.MONTH_YEAR), 'DD-MON-YYYY')  AS MONTH_DT,
       TRIM(d.MONTH_YEAR)                                       AS ARS_SESSION,
       TRIM(d.MONTH_YEAR)                                       AS MONTH_YEAR,
       TRIM(d.ST_CD)                                            AS ST_CD,
       sm.ST_NM,
       COALESCE(sm.ZONE, 'NA')                                  AS ZONE,
       COALESCE(sm.REG, 'NA')                                   AS REG,
       sm.RDC_CD,
       sm.ST_STAT,
       COALESCE(p.SEG, 'NA')                                    AS SEG,
       COALESCE(p.DIV, 'NA')                                    AS DIV,
       COALESCE(p.SUB_DIV, 'NA')                                AS SUB_DIV,
       TRIM(d.MAJ_CAT)                                          AS MAJ_CAT,
       d.DISP_Q,
       d.DISP_V,
       d.DISP_CONSIDERATION,
       d.FIXTURE,
       d.ACC_DENSITY,
       TO_CHAR(d.UPDATED_AT, 'YYYY-MM-DD HH24:MI')              AS UPDATED_AT,
       d.UPDATED_BY
  FROM V2RETAIL.AKS_GOLD.VW_ALLOC_DESP d
  LEFT JOIN sm ON sm.K = TRIM(d.ST_CD)
  LEFT JOIN p ON p.MAJ_CAT = TRIM(d.MAJ_CAT);

-- If created by another role (e.g. ACCOUNTADMIN through the MCP), hand it to DPA:
GRANT OWNERSHIP ON VIEW V2RETAIL.PULSE.V_RPT_ALC_DISP_MASTER TO ROLE DATA_PLATFORM_ADMIN COPY CURRENT GRANTS;
GRANT SELECT ON VIEW V2RETAIL.PULSE.V_RPT_ALC_DISP_MASTER TO ROLE PULSE_SVC_ROLE;
