-- V2RETAIL.PULSE.V_MST_PD_NOMINATED_FAB_TO_PO: rows of the MIS page /mis/pd-nomfab (master pd-nominated-fab-to-po).
-- Source GOLD.PD_NOM_FAB_TO_PO (built by SILVER.V_PD_NOM_FAB_TO_PO_BUILD, task GOLD.TSK_PD_NOM_FAB_TO_PO 11:00 + 16:00 IST).
-- 03-Dec-2026 piyush: + the FG article's FAB grid from Article Creation (card rows M_FAB_DIV .. M_COMPOSITION + M_OUNZ),
-- joined here on FG_ART_NO from BRONZE.ARTICLE_CREATION_EXTRACTION_RESULTS_FLAT (latest approved row); null when no FG.
-- 03-Dec-2026 (b): + OTH GRID-1 M_IMP_ATBT (imp_atrbt_2) and the BODY card M_COLLAR_TYPE, M_COLLAR_STYLE, M_PLACKET,
-- M_SLEEVES_MAIN_STYLE, M_SLEEVE_FOLD, M_NO_OF_POCKET, M_EXTRA_POCKET, M_FIT, M_BODY_STYLE (column "pattern"), M_LENGTH.
-- 17-Dec-2026 (b) piyush: STYLE NOMINATED rows - no vendor / photo borrowed from an FG: the build takes the fabric's details from
-- PULSE.FABRIC_ARTICLE_PORTAL in any type, and for most style-nominated fabrics that record is the FG's own (FABRIC_ARTICLE_TYPE 'FG'),
-- so it showed the FG vendor and the FG garment photo. When the portal record is not a 'Fabric Article': FAB_PHOTO_HYP blank and
-- FAB_VENDOR blank if it is that record's vendor; "MIX VENDOR" (placeholder) shows blank. The FG-vendor fill of the morning is removed.
-- A vendor from SAP (fabric PO / info record) or the FG's fab_vdr stays. Fabric-nominated rows unchanged.
-- 22-Dec-2026 piyush: NOM_TYPE now comes from Article Creation per FG (build view), so fabrics not created in the fabric app can be
-- FABRIC / STYLE / NON NOMINATED. The vendor / photo blanking above now applies to every such fabric (FAB_SOURCE 'FG ARTICLE FABRIC'),
-- not only to rows typed STYLE NOMINATED.
-- 22-Dec-2026 (b) piyush (user): a blank or "MIX VENDOR" fabric vendor (any type) is filled from the FG article's fabric_vendor_name in
-- Article Creation when it has one; its placeholders V2 SMART ... and V2 AFS SAMPLE (and MIX VENDOR) still show blank (user, 17-Dec).
-- New columns go at the END (masters keep column order; pages read by name). COPY GRANTS keeps PULSE_SVC_ROLE's SELECT.
-- After a column change: Pulse Admin > Masters > pd-nominated-fab-to-po > Profile (or the 07:45 masters_profile job).
create or replace view V2RETAIL.PULSE.V_MST_PD_NOMINATED_FAB_TO_PO copy grants
comment = 'Rows of the MIS page NOMINATED FABRIC TO PO CREATION (/mis/pd-nomfab, master pd-nominated-fab-to-po) from GOLD.PD_NOM_FAB_TO_PO, plus the FG article FAB grid (M_FAB_DIV .. M_COMPOSITION, M_OUNZ), OTH GRID-1 M_IMP_ATBT and BODY grid (M_COLLAR_TYPE .. M_LENGTH) from the Article Creation copy BRONZE.ARTICLE_CREATION_EXTRACTION_RESULTS_FLAT. 03-Dec-2026 piyush. Source: repo V2pulse snowflake/pd-nomfab/v_mst_pd_nominated_fab_to_po.sql'
as
WITH fg AS (
  SELECT TRIM("article_number") A, NULLIF(TRIM("fabric_vendor_name"), '') FVN, "fab_div", "yarn_1", "main_mvgr", "fabric_main_mvgr", "weave", "m_fab2", "f_count", "gsm", "f_ounce", "f_construction", "composition",
         "imp_atrbt_2", "collar", "collar_style", "placket", "sleeve", "sleeve_fold", "no_of_pocket", "extra_pocket", "fit", "pattern", "length"
  FROM V2RETAIL.BRONZE.ARTICLE_CREATION_EXTRACTION_RESULTS_FLAT
  WHERE "approval_status" = 'APPROVED' AND NULLIF(TRIM("article_number"), '') IS NOT NULL
  QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM("article_number") ORDER BY "updated_at" DESC) = 1),
pany AS (  -- the same portal record the build picks for a STYLE NOMINATED fabric (approved first, then latest)
  SELECT FABRIC_ARTICLE_NUMBER F, FABRIC_ARTICLE_TYPE T, VENDOR_NAME V FROM V2RETAIL.PULSE.FABRIC_ARTICLE_PORTAL WHERE NULLIF(FABRIC_ARTICLE_NUMBER, '') IS NOT NULL
  QUALIFY ROW_NUMBER() OVER (PARTITION BY FABRIC_ARTICLE_NUMBER ORDER BY IFF(APPROVAL_STATUS = 'APPROVED', 0, 1), UPDATED_AT DESC) = 1)
SELECT r.FAB_ART_NO, r.FAB_ART_DESC, r.FAB_UOM, r.FAB_RATE,
       COALESCE(CASE WHEN NVL(UPPER(TRIM(r.FAB_VENDOR)), '') IN ('', 'MIX VENDOR') THEN NULL
                     WHEN r.FAB_SOURCE = 'ARTICLE CREATION FABRIC' THEN r.FAB_VENDOR
                     WHEN NVL(pa.T, '') <> 'Fabric Article' AND TRIM(r.FAB_VENDOR) = TRIM(pa.V) THEN NULL
                     ELSE r.FAB_VENDOR END,
                IFF(UPPER(g.FVN) LIKE 'V2 SMART%' OR UPPER(g.FVN) LIKE 'V2 AFS SAMPLE%' OR UPPER(g.FVN) = 'MIX VENDOR', NULL, g.FVN)) AS FAB_VENDOR, r.FAB_WEAVE01, r.FAB_VEND_DES_NO,
       IFF(r.FAB_SOURCE <> 'ARTICLE CREATION FABRIC' AND NVL(pa.T, '') <> 'Fabric Article', NULL, r.FAB_PHOTO_HYP) AS FAB_PHOTO_HYP, r.FAB_CREATED_DATE,
       r.FG_ART_NO, r.FG_ART_DESC, r.FG_DIV, r.FG_MAJ_CAT, r.FG_PHOTO_HYP, r.FG_CREATED_DATE,
       r.BODY_NO, r.BODY_DESC, r.BODY_CREATED_DATE,
       r.COST_FAB, r.COST_BODY, r.COST_BTRIM, r.COST_VAL, r.COST_PKG_COST, r.COST_TOT_COST, r.COST_DATE, r.FAB_CON,
       r.PO_NO, r.PO_QTY, r.PO_VENDOR, r.PO_FAB_QTY, r.PO_DEL_DT, r.FAB_DEL_DT,
       r.PO_PRE_PO_NO, r.PO_CREATED_DATE, r.PO_CREATED_BY, r.PO_STATUS, r.PO_SAP_STATUS, r.PO_SITE, r.PO_COST, r.PO_MRP, r.PO_VALUE,
       r.FAB_DIV, r.FAB_SUB_DIV, r.FAB_MAJ_CAT, r.FAB_CREATED_MONTH, r.ROW_NO, r.NOM_TYPE,
       NULLIF(TRIM(g."fab_div"), '') AS FG_FAB_DIV, NULLIF(TRIM(g."yarn_1"), '') AS FG_YARN,
       NULLIF(TRIM(g."main_mvgr"), '') AS FG_FAB_MVGR_1, NULLIF(TRIM(g."fabric_main_mvgr"), '') AS FG_FAB_MVGR_2,
       NULLIF(TRIM(g."weave"), '') AS FG_WEAVE_01, NULLIF(TRIM(g."m_fab2"), '') AS FG_WEAVE_02,
       NULLIF(TRIM(g."f_count"), '') AS FG_COUNT, NULLIF(TRIM(g."gsm"), '') AS FG_GSM, NULLIF(TRIM(g."f_ounce"), '') AS FG_OUNZ,
       NULLIF(TRIM(g."f_construction"), '') AS FG_CONSTRUCTION, NULLIF(TRIM(g."composition"), '') AS FG_COMPOSITION,
       NULLIF(TRIM(g."imp_atrbt_2"), '') AS FG_IMP_ATBT,
       NULLIF(TRIM(g."collar"), '') AS FG_COLLAR_TYPE, NULLIF(TRIM(g."collar_style"), '') AS FG_COLLAR_STYLE, NULLIF(TRIM(g."placket"), '') AS FG_PLACKET,
       NULLIF(TRIM(g."sleeve"), '') AS FG_SLEEVES_MAIN_STYLE, NULLIF(TRIM(g."sleeve_fold"), '') AS FG_SLEEVE_FOLD,
       NULLIF(TRIM(g."no_of_pocket"), '') AS FG_NO_OF_POCKET, NULLIF(TRIM(g."extra_pocket"), '') AS FG_EXTRA_POCKET,
       NULLIF(TRIM(g."fit"), '') AS FG_FIT, NULLIF(TRIM(g."pattern"), '') AS FG_BODY_STYLE, NULLIF(TRIM(g."length"), '') AS FG_LENGTH
FROM V2RETAIL.GOLD.PD_NOM_FAB_TO_PO r
LEFT JOIN fg g ON g.A = r.FG_ART_NO
LEFT JOIN pany pa ON pa.F = r.FAB_ART_NO;
