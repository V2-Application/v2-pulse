-- HO WAREHOUSE INVENTORY OUTPUT REPORT (18-Dec-2026, Udit Malik): one row per crate line of SAP ZCRATE_RH01_FILE,
-- with the rules of the business sheet "HO WAREHOUSE INVENTORY OUTPUT REPORT.xlsx":
--   bins       only the series A-SM (acc), F-SM (fabric), AL01 (open / ppt), S-BD (body); no zero-quantity rows
--   WAREHOUSE  OPEN when the bin starts with AL01, else PD
--   ARTICLE TYPE  first 4 digits of the material (leading zeros dropped): 2111 FABRIC, 2110 ACC, 2176 BODY, else OPEN
--   WEAVE01 / MVGR1  1st / 2nd part of the file no. (SJ-PRT-001 -> SJ / PRT), fabric only; blank when the file no. is not WEAVE-MVGR-NO
--   PHOTO      link to the article's photo by ARTICLE SERIES (fab / acc / body; AL01 = SRM; OPEN = blank), see hw_photo.py
--   QTY        1 on every row
-- GAP_REASON (blank = no gap) feeds the GAP REPORT:
--   ARTICLE TYPE NOT AS PER BIN       fabric outside F-SM, acc outside A-SM, body outside S-BD
--   FILE NO. NOT IN WEAVE-MVGR-NO FORMAT   fabric row whose file no. is not like SJ-PRT-001
--   ARTICLE NOT IN SAP ARTICLE MASTER  material missing in BRONZE.MAKT
create or replace view V2RETAIL.PULSE.V_HO_WH_INVENTORY as
with z as (
  select z.* exclude (IM_FILE, ERDAT),
         coalesce(z.IM_FILE, '')                              as IM_FILE,   -- the sync stores an empty SAP field as null
         try_to_date(z.ERDAT, 'YYYYMMDD')                     as ERDAT,
         ltrim(z.MATNR, '0')                                  as MAT,
         left(ltrim(z.MATNR, '0'), 4)                         as SERIES,
         case when z.LGPLA like 'A-SM%' then 'A-SM' when z.LGPLA like 'F-SM%' then 'F-SM'
              when z.LGPLA like 'AL01%' then 'AL01' when z.LGPLA like 'S-BD%' then 'S-BD' end as BIN_SERIES
    from V2RETAIL.BRONZE.ZCRATE_RH01_FILE z   -- 22-Dec-2026: daily 05:15 IST, \SNOWFLAKE\sap_ZCRATE_RH01_FILE on the .24 server
), t as (
  select z.*,
         case z.SERIES when '2111' then 'FABRIC' when '2110' then 'ACC' when '2176' then 'BODY' else 'OPEN' end as ARTICLE_TYPE,
         m.MAKTX,
         regexp_like(z.IM_FILE, '^[A-Z]+-[A-Z]+-[0-9]+$') as FILE_OK   -- WEAVE-MVGR-NO, e.g. SJ-PRT-001
    from z
    left join V2RETAIL.BRONZE.MAKT m on m.MATNR = z.MAT
   where z.BIN_SERIES is not null
)
select iff(t.BIN_SERIES = 'AL01', 'OPEN', 'PD')                                   as WAREHOUSE,
       t.LGPLA                                                                   as ST_BIN,
       t.BIN_SERIES,
       t.CRATE,
       t.IM_FILE                                                                 as FILE_NO,
       t.ARTICLE_TYPE                                                            as ARTICLE_SERIES,   -- 18-Dec (user): only OPEN / FABRIC / ACC / BODY
       t.ARTICLE_TYPE,
       t.MAT                                                                     as ARTICLE_NO,
       coalesce(t.MAKTX, '')                                                     as ARTICLE_DESCRIPTION,
       iff(t.ARTICLE_TYPE = 'FABRIC' and t.FILE_OK, split_part(t.IM_FILE, '-', 1), null) as WEAVE01,
       iff(t.ARTICLE_TYPE = 'FABRIC' and t.FILE_OK, split_part(t.IM_FILE, '-', 2), null) as MVGR1,
       -- 18-Dec (user: "display the photo"): the V2Pulse link that sends <article>.jpg from the bin series' share
       -- (pulse/modules/hw_photo.py; shown as a thumbnail by static/assets/pulse-hwphoto.js)
       -- 21-Dec (user): the photo folder goes by ARTICLE SERIES (FABRIC / ACC / BODY), not by the bin series; the server
       -- fetches it from articlecreated.v2retail.net (V2-PULSE-FABRIC / -ACCESSORIES / -BODY_ARTICLE)
       case
         when t.BIN_SERIES = 'AL01'      then 'SRM'
         when t.ARTICLE_TYPE = 'FABRIC'  then '/api/v1/ho-warehouse/photo/fab/' || t.MAT
         when t.ARTICLE_TYPE = 'ACC'     then '/api/v1/ho-warehouse/photo/acc/' || t.MAT
         when t.ARTICLE_TYPE = 'BODY'    then '/api/v1/ho-warehouse/photo/body/' || t.MAT
       end                                                                       as PHOTO,
       1                                                                         as QTY,
       case
         when (t.ARTICLE_TYPE = 'FABRIC' and t.BIN_SERIES <> 'F-SM') or (t.ARTICLE_TYPE = 'ACC' and t.BIN_SERIES <> 'A-SM')
           or (t.ARTICLE_TYPE = 'BODY' and t.BIN_SERIES <> 'S-BD')       then 'ARTICLE TYPE NOT AS PER BIN'
         when t.ARTICLE_TYPE = 'FABRIC' and not t.FILE_OK                then 'FILE NO. NOT IN WEAVE-MVGR-NO FORMAT'
         when t.MAKTX is null                                            then 'ARTICLE NOT IN SAP ARTICLE MASTER'
         else ''
       end                                                                       as GAP_REASON,
       iff(GAP_REASON = '', 'OK', 'GAP')                                         as GAP_STATUS,
       iff(GAP_REASON = '', 0, 1)                                                as GAP_QTY,
       t.ERDAT                                                                   as CREATED_ON,
       t.ERNAM                                                                   as CREATED_BY,
       t.EXTRACT_DATE::timestamp_ntz                                             as DATA_AS_OF
  from t;
