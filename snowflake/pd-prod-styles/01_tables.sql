-- PRODUCTION STYLES - APPROVED (MIS page /mis/pd-prod-styles, master pd-prod-styles, B&M > PRODUCT DEVELOPMENT > DETAILED).
-- 15-Dec-2026 piyush. Two tables, filled by snowflake/pd-prod-styles/load_prod_styles.py:
--   PD_PROD_STYLE_XL    the rows of Desktop "PRODUCTION STYLES- APPROVED.xlsx" as they are:
--                       Sheet2 (SHEET = 'APPROVED': APP DT, STYLE NO, DIV, SUB DIV, MAJ CAT, FG ARTICLE) and
--                       Sheet1 (SHEET = 'RECEIVED': RECD DT, STYLE NO, DIV, SUB DIV, MAJ CAT, FG ARTICLE). '#N/A' cells are loaded as NULL.
--   PD_PROD_STYLE_PHOTO the style's photos from the PO COMMITEE share \\File\0-v2\04-DEPARTMENT\02-PO COMMITEE\13-PRESENTATION\02-P-PHOTOS
--                       (file name = style no; REJECTED folders last, newest first, up to 3 per style), resized:
--                       THUMB_URI max 220 px, BIG_URI max 1100 px, both "data:image/jpeg;base64,...". Served by /api/v1/pd-style-photo.
create table if not exists V2RETAIL.PULSE.PD_PROD_STYLE_XL (
  SHEET      varchar(10)  not null,   -- APPROVED (Sheet2) | RECEIVED (Sheet1)
  XL_ROW     number(6)    not null,   -- Excel row number (header = row 4)
  RECD_DT    date,
  APP_DT     date,
  STYLE_NO   varchar(60)  not null,
  DIV        varchar(30),
  SUB_DIV    varchar(30),
  MAJ_CAT    varchar(60),
  FG_ARTICLE varchar(20),
  LOADED_AT  timestamp_ntz not null
) comment = 'PRODUCTION STYLES - APPROVED.xlsx rows (Sheet2 APPROVED, Sheet1 RECEIVED). Loader: repo V2pulse snowflake/pd-prod-styles/load_prod_styles.py';

create table if not exists V2RETAIL.PULSE.PD_PROD_STYLE_PHOTO (
  STYLE_NO    varchar(60)   not null,
  SEQ         number(2)     not null,   -- 1 = shown first
  SRC_PATH    varchar(1000) not null,   -- file on the PO COMMITEE share
  SRC_MTIME   timestamp_ntz,
  MATCH_TYPE  varchar(10),              -- EXACT (file name = style) | CONTAINS (R- prefix, "V2KD61322,-61322A", ...)
  IS_REJECTED boolean,                  -- the file is in a REJECTED folder
  THUMB_URI   varchar,                  -- data:image/jpeg;base64, max 220 px
  BIG_URI     varchar,                  -- data:image/jpeg;base64, max 1100 px
  LOADED_AT   timestamp_ntz not null
) comment = 'Photos of PRODUCTION STYLES - APPROVED from the PO COMMITEE photo share, resized. Loader: repo V2pulse snowflake/pd-prod-styles/load_prod_styles.py';

grant select on table V2RETAIL.PULSE.PD_PROD_STYLE_XL to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.PD_PROD_STYLE_PHOTO to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.PD_PROD_STYLE_XL to role PROGRAMMER_DEV_ROLE;
grant select on table V2RETAIL.PULSE.PD_PROD_STYLE_PHOTO to role PROGRAMMER_DEV_ROLE;
