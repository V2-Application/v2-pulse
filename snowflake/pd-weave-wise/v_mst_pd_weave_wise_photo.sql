-- V2RETAIL.PULSE.V_MST_PD_WEAVE_WISE_PHOTO: the photos of the MIS page WEAVE WISE REPORT (/mis/pd-weave-wise, master
-- pd-weave-wise-photo). One row per FG article of Article Creation (BRONZE.ARTICLE_CREATION_EXTRACTION_RESULTS_FLAT, latest row per
-- article) whose WEAVE01 + MVGR-2 + MAJ CAT are in the masters (same rule as V_MST_PD_WEAVE_WISE, joined on FOLDER_NAME).
-- IMAGE_URL = the article photo on Cloudflare R2 (Article Creation image_url, e.g. https://pub-...r2.dev/<article>.jpg).
-- STATUS = the page's colour code: APPROVED -> FINAL (APP FINAL CAT HEAD LEVEL), REJECTED -> REJECT, anything else as it is.
-- Routing shown on click: CREATED (created_at, user), APPROVED (approved_at, approved_by_name), SAP (sap_sync_status).
-- PHOTO_NO = 1 for the newest approval in the folder. 07-Dec-2026 piyush. The Snowflake copy holds APPROVED articles only.
create or replace view V2RETAIL.PULSE.V_MST_PD_WEAVE_WISE_PHOTO copy grants
comment = 'Photos (Cloudflare R2 links) of the MIS page WEAVE WISE REPORT (/mis/pd-weave-wise, master pd-weave-wise-photo): Article Creation FG articles by FOLDER_NAME = WEAVE01-MVGR2-MAJ CAT with approval status and routing. 07-Dec-2026 piyush. Source: repo V2pulse snowflake/pd-weave-wise/v_mst_pd_weave_wise_photo.sql'
as
WITH fg AS (
  SELECT TRIM("article_number") ART, UPPER(TRIM("weave")) W, UPPER(TRIM("fabric_main_mvgr")) M2, UPPER(TRIM("major_category")) MC,
         NULLIF(TRIM("image_url"), '') IMG, UPPER(TRIM("approval_status")) APS, "created_at" CRT, COALESCE(NULLIF(TRIM("user_name"), ''), NULLIF(TRIM("creator_user"), '')) CRB,
         "approved_at" APT, NULLIF(TRIM("approved_by_name"), '') APB, NULLIF(TRIM("sap_sync_status"), '') SAP,
         NULLIF(TRIM("vendor_name"), '') VND, NULLIF(TRIM("design_number"), '') DES
  FROM V2RETAIL.BRONZE.ARTICLE_CREATION_EXTRACTION_RESULTS_FLAT
  WHERE NULLIF(TRIM("article_number"), '') IS NOT NULL
  QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM("article_number") ORDER BY "updated_at" DESC) = 1),
w AS (SELECT UPPER(CODE) C, CODE FROM V2RETAIL.PULSE.PD_WEAVE_WISE_MASTER WHERE KIND = 'WEAVE01'),
m AS (SELECT UPPER(CODE) C, CODE FROM V2RETAIL.PULSE.PD_WEAVE_WISE_MASTER WHERE KIND = 'MVGR02'),
c AS (SELECT UPPER(CODE) C, CODE FROM V2RETAIL.PULSE.PD_WEAVE_WISE_MASTER WHERE KIND = 'MAJ_CAT')
SELECT w.CODE || '-' || m.CODE || '-' || c.CODE AS FOLDER_NAME, fg.ART AS ARTICLE_NO, fg.IMG AS IMAGE_URL,
       CASE fg.APS WHEN 'APPROVED' THEN 'FINAL' WHEN 'REJECTED' THEN 'REJECT' ELSE fg.APS END AS STATUS, fg.APS AS APPROVAL_STATUS,
       CONVERT_TIMEZONE('UTC', 'Asia/Kolkata', fg.CRT)::TIMESTAMP_NTZ AS CREATED_AT, fg.CRB AS CREATED_BY,
       CONVERT_TIMEZONE('UTC', 'Asia/Kolkata', fg.APT)::TIMESTAMP_NTZ AS APPROVED_AT, fg.APB AS APPROVED_BY, fg.SAP AS SAP_STATUS,
       fg.VND AS VENDOR_NAME, fg.DES AS DESIGN_NO,
       ROW_NUMBER() OVER (PARTITION BY w.CODE, m.CODE, c.CODE ORDER BY fg.APT DESC NULLS LAST, fg.ART) AS PHOTO_NO,
       ROW_NUMBER() OVER (ORDER BY w.CODE, m.CODE, c.CODE, fg.APT DESC NULLS LAST, fg.ART) AS ROW_NO
FROM fg JOIN w ON w.C = fg.W JOIN m ON m.C = fg.M2 JOIN c ON c.C = fg.MC;
