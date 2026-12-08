-- V2RETAIL.PULSE.V_MST_PD_WEAVE_WISE: rows of the MIS page WEAVE WISE REPORT (/mis/pd-weave-wise, master pd-weave-wise,
-- B&M > PRODUCT DEVELOPMENT > DETAILED). Format: Desktop "WEAVE WISE REPORT.xlsx" sheet OUT PUT REPORT
-- (WEAVE01 WISE_MVGR-02 WISE_MAJ CAT WISE_PHOTO WISE_APPROVAL STATUS).
-- One row per WEAVE01 + MVGR-2 + MAJ CAT that FG articles in Article Creation have (BRONZE.ARTICLE_CREATION_EXTRACTION_RESULTS_FLAT,
-- latest row per article; columns weave / fabric_main_mvgr / major_category), kept only where all 3 values are in the masters
-- PULSE.PD_WEAVE_WISE_MASTER (loaded from the xlsx sheets WEAVE01, MVGR02, MAJ CAT MASTER; snowflake/pd-weave-wise/pd_weave_wise_master.sql).
-- DIV / SUB DIV = the most common division / sub division of those articles. FOLDER NAME = WEAVE01-MVGR2-MAJ CAT (as the xlsx formula).
-- ALL_PHOTO = articles of the combination (each has a photo in Article Creation). Order: master sheet order WEAVE01, MVGR02, MAJ CAT.
-- 07-Dec-2026 piyush. The Article Creation copy holds APPROVED articles only (nightly sync), so pending / rejected are not counted yet.
create or replace view V2RETAIL.PULSE.V_MST_PD_WEAVE_WISE copy grants
comment = 'Rows of the MIS page WEAVE WISE REPORT (/mis/pd-weave-wise, master pd-weave-wise): WEAVE01 x MVGR-2 x MAJ CAT of Article Creation FG articles within the masters PULSE.PD_WEAVE_WISE_MASTER. 07-Dec-2026 piyush. Source: repo V2pulse snowflake/pd-weave-wise/v_mst_pd_weave_wise.sql'
as
WITH fg AS (
  SELECT UPPER(TRIM("weave")) W, UPPER(TRIM("fabric_main_mvgr")) M2, UPPER(TRIM("major_category")) MC,
         NULLIF(TRIM("division"), '') DV, NULLIF(TRIM("sub_division"), '') SDV
  FROM V2RETAIL.BRONZE.ARTICLE_CREATION_EXTRACTION_RESULTS_FLAT
  WHERE NULLIF(TRIM("article_number"), '') IS NOT NULL
  QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM("article_number") ORDER BY "updated_at" DESC) = 1),
w AS (SELECT UPPER(CODE) C, CODE, SORT_NO FROM V2RETAIL.PULSE.PD_WEAVE_WISE_MASTER WHERE KIND = 'WEAVE01'),
m AS (SELECT UPPER(CODE) C, CODE, SORT_NO FROM V2RETAIL.PULSE.PD_WEAVE_WISE_MASTER WHERE KIND = 'MVGR02'),
c AS (SELECT UPPER(CODE) C, CODE, SORT_NO FROM V2RETAIL.PULSE.PD_WEAVE_WISE_MASTER WHERE KIND = 'MAJ_CAT'),
g AS (
  SELECT w.CODE WEAVE01, m.CODE MVGR_2, c.CODE MAJ_CAT, MODE(fg.DV) DV, MODE(fg.SDV) SDV, COUNT(*) ALL_PHOTO,
         MIN(w.SORT_NO) WS, MIN(m.SORT_NO) MS, MIN(c.SORT_NO) CS
  FROM fg JOIN w ON w.C = fg.W JOIN m ON m.C = fg.M2 JOIN c ON c.C = fg.MC
  GROUP BY 1, 2, 3)
SELECT WEAVE01, MVGR_2, DV AS "DIV", SDV AS SUB_DIV, MAJ_CAT, WEAVE01 || '-' || MVGR_2 || '-' || MAJ_CAT AS FOLDER_NAME, ALL_PHOTO,
       ROW_NUMBER() OVER (ORDER BY WS, MS, CS) AS ROW_NO,
       CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ AS LAST_REFRESHED
FROM g;
