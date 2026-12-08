-- BODY FABRIC CONSUMPTION - PD (V2Pulse report 40330b25, dataset pd_body_fab_cons)
-- 07-Dec-2026 Pinku: "PIC filter - Blank also shows rows with images" / "blank filter is not working".
--
-- Why: PIC (measure x_photo, format "link") = column PHOTO_HL. The grid keeps a link-format value only when it is a web
-- address; anything else counts as blank. History of this file:
--   v1 'PHOTO' text for share photos  -> the grid still treated it as blank.
--   v2 one link per body               -> correct, but 2,051 different values; the filter list shows 500, so
--                                         "(Blanks)" was out of reach.
--   v3 (this) one and the same link for every body with a photo -> the PIC filter lists exactly two choices:
--         https://v2pulse.v2retail.com/#PHOTO-AVAILABLE  = has a photo
--         (Blanks)                                        = no photo
-- Nothing reads PHOTO_HL's address (photos come from PHOTO_THUMB / PHOTO_BIG; the PIC cell shows only the picture).
-- Checked read-only on 07-Dec-2026: (BLANK)/N 215, PHOTO-AVAILABLE/Y 2,050.
--
-- Run in Snowsight as DATA_PLATFORM_ADMIN. View only, no data is changed. COPY GRANTS keeps PULSE_SVC_ROLE's access.
-- Rollback: run the same statement with  AS SELECT * FROM V2RETAIL.PULSE.PD_BODY_FAB_CONS_T;

USE ROLE DATA_PLATFORM_ADMIN;

CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_BI_PD_BODY_FAB_CONS COPY GRANTS
  COMMENT = 'Body fabric consumption (PD) for V2Pulse dataset pd_body_fab_cons - stored copy PULSE.PD_BODY_FAB_CONS_T; PHOTO_HL = one fixed link when the body has a photo, NULL = no photo (PIC filter)'
AS
SELECT * REPLACE (IFF(HAS_PHOTO = 'Y', 'https://v2pulse.v2retail.com/#PHOTO-AVAILABLE', NULL) AS PHOTO_HL)
FROM V2RETAIL.PULSE.PD_BODY_FAB_CONS_T;

-- check: expect two rows - (BLANK)/N about 215 and PHOTO-AVAILABLE/Y about 2,050
SELECT COALESCE(PHOTO_HL, '(BLANK)') AS PIC_VALUE, HAS_PHOTO, COUNT(*) AS BODIES
FROM V2RETAIL.PULSE.V_BI_PD_BODY_FAB_CONS
GROUP BY 1, 2 ORDER BY 1;
