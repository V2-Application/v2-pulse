-- V2RETAIL.PULSE.V_MST_PD_PROD_STYLES: rows of the MIS page PRODUCTION STYLES - APPROVED (/mis/pd-prod-styles, master pd-prod-styles,
-- B&M > PRODUCT DEVELOPMENT > DETAILED). 15-Dec-2026 piyush. Source: Desktop "PRODUCTION STYLES- APPROVED.xlsx" (PULSE.PD_PROD_STYLE_XL).
--   SHEET = 'APPROVED' : Sheet2, one row per approved style. RECD DT = the style's date on Sheet1 (RECEIVED), if it is there.
--   SHEET = 'RECEIVED' : Sheet1, one row per received style (as the Excel, 31 styles twice). APP DT and STATUS from Sheet2.
-- Blanks / #N/A of the Excel filled from SAP by FG ARTICLE: FG DESCRIPTION = MAKT.MAKTX (empty in the Excel),
-- DIV / SUB DIV / MAJ CAT = ZMC_MASTER of MARA.MATKL when the Excel has none.
-- PHOTOS = photos found on the PO COMMITEE share (PULSE.PD_PROD_STYLE_PHOTO), PHOTO_PATH = the first one (the Excel's PHOTO HYPERLINK).
create or replace view V2RETAIL.PULSE.V_MST_PD_PROD_STYLES copy grants
comment = 'Rows of the MIS page PRODUCTION STYLES - APPROVED (/mis/pd-prod-styles, master pd-prod-styles): PRODUCTION STYLES- APPROVED.xlsx (Sheet2 APPROVED, Sheet1 RECEIVED) + SAP description + photo count. 15-Dec-2026 piyush. Source: repo V2pulse snowflake/pd-prod-styles/02_v_mst_pd_prod_styles.sql'
as
with x as (
  select * from V2RETAIL.PULSE.PD_PROD_STYLE_XL),
ap as (select upper(STYLE_NO) S, min(APP_DT) APP_DT from x where SHEET = 'APPROVED' group by 1),
rc as (select upper(STYLE_NO) S, min(RECD_DT) RECD_DT from x where SHEET = 'RECEIVED' group by 1),
fg as (select distinct FG_ARTICLE from x where FG_ARTICLE is not null),
mk as (
  select ltrim(m.MATNR, '0') FG, max(m.MAKTX) MAKTX
  from V2RETAIL.BRONZE.MAKT m join fg on fg.FG_ARTICLE = ltrim(m.MATNR, '0')
  group by 1),
ma as (
  select ltrim(a.MATNR, '0') FG, max(z.DIVISION) DV, max(z.SUB_DIVISION) SDV, max(z.MAJ_CAT) MC
  from V2RETAIL.BRONZE.MARA a join fg on fg.FG_ARTICLE = ltrim(a.MATNR, '0')
  left join V2RETAIL.BRONZE.ZMC_MASTER z on z.MATKL = a.MATKL
  group by 1),
ph as (
  select upper(STYLE_NO) S, count(*) PHOTOS,
         max(iff(SEQ = 1, SRC_PATH, null)) PHOTO_PATH, max(iff(SEQ = 1, IS_REJECTED, null)) REJ1
  from V2RETAIL.PULSE.PD_PROD_STYLE_PHOTO group by 1)
select
  row_number() over (order by iff(x.SHEET = 'APPROVED', 1, 2), x.XL_ROW) as ROW_NO,
  x.SHEET,
  coalesce(x.RECD_DT, rc.RECD_DT) as RECD_DT,
  coalesce(x.APP_DT, ap.APP_DT) as APP_DT,
  x.STYLE_NO,
  coalesce(x."DIV", ma.DV) as "DIV",
  coalesce(x.SUB_DIV, ma.SDV) as SUB_DIV,
  coalesce(x.MAJ_CAT, ma.MC) as MAJ_CAT,
  x.FG_ARTICLE,
  mk.MAKTX as FG_DESCRIPTION,
  iff(x.SHEET = 'APPROVED' or ap.S is not null, 'APPROVED', 'NOT APPROVED') as STATUS,
  coalesce(ph.PHOTOS, 0) as PHOTOS,
  ph.PHOTO_PATH,
  iff(ph.REJ1, 'PHOTO FROM REJECTED FOLDER', null) as PHOTO_NOTE,
  x.LOADED_AT as LAST_REFRESHED
from x
left join ap on ap.S = upper(x.STYLE_NO)
left join rc on rc.S = upper(x.STYLE_NO)
left join mk on mk.FG = x.FG_ARTICLE
left join ma on ma.FG = x.FG_ARTICLE
left join ph on ph.S = upper(x.STYLE_NO);

grant select on view V2RETAIL.PULSE.V_MST_PD_PROD_STYLES to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_MST_PD_PROD_STYLES to role PROGRAMMER_DEV_ROLE;
