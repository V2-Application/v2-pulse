-- 11-Dec-2026 (user): STORE PRD-0005 - HU x Article (V2Pulse master wm-store-prd-0005-hu-art) + SLOC 0005 opening / 0005<->0018 / closing, TD and MTD.
-- Base = Anupam's PULSE.V_WM_STORE_PRD_0005_HU_ART (GOLD.STORE_PRD_0005_HU_ART, latest closing date only) - not changed; this view is ours.
--   D = report CLOSING_DATE (latest SILVER.FACT_STOCK day for SLOC 0005).
--   OPENING TD  = SLOC 0005 stock of the store x article at the close of D-1      (SILVER.FACT_STOCK)
--   OPENING MTD = SLOC 0005 stock at the close of the last day of the previous month
--   0001->0018 / 0018->0005 = SAP transfer postings (11-Dec user: 0001->0018 instead of 0005->0018) (BRONZE.MATDOC mvt 311, issuing line SHKZG H: LGORT = from, UMLGO = to), BUDAT = D (TD) / 1st of month..D (MTD)
--   CLOSING TD / MTD = SLOC 0005 stock at the close of D (same number; MTD = month to date ending D)
-- The store x article numbers sit on ONE line per store x article (first HU line), other lines 0 - totals add up.
-- Store x articles with an opening or a move but no 0005 closing stock get their own line, STOCK_TYPE 'NO CLOSING STOCK'.
create or replace view V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU_ART_MV copy grants as
with b as (select * from V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU_ART),
d as (select max(CLOSING_DATE) D from b),
p as (select D, dateadd(day, -1, D) D1, last_day(dateadd(month, -1, D)) DM, date_trunc(month, D) M1 from d),
st as (select ST_CD from V2RETAIL.BRONZE.STORE_PLANT_MASTER_DV2 where ST_TYP = 'STORE' group by 1),
fs as (select f.STORE_CODE, ltrim(f.ARTICLE_CODE, '0') ARTICLE,
         sum(iff(f.STOCK_DATE = p.D1, f.STOCK_QTY, 0)) OPEN_TD, sum(iff(f.STOCK_DATE = p.DM, f.STOCK_QTY, 0)) OPEN_MTD,
         sum(iff(f.STOCK_DATE = p.D, f.STOCK_QTY, 0)) CLOSE_Q
       from V2RETAIL.SILVER.FACT_STOCK f, p
       where f.STORAGE_LOC = '0005' and f.STOCK_DATE in (p.D, p.D1, p.DM) and f.STORE_CODE in (select ST_CD from st)
       group by 1, 2),
mv as (select m.WERKS STORE_CODE, ltrim(m.MATNR, '0') ARTICLE,
         sum(iff(m.LGORT = '0001' and m.BUDAT = to_char(p.D, 'YYYYMMDD'), abs(m.STOCK_QTY), 0)) T01_18_TD,
         sum(iff(m.LGORT = '0001', abs(m.STOCK_QTY), 0)) T01_18_MTD,
         sum(iff(m.LGORT = '0018' and m.BUDAT = to_char(p.D, 'YYYYMMDD'), abs(m.STOCK_QTY), 0)) T18_05_TD,
         sum(iff(m.LGORT = '0018', abs(m.STOCK_QTY), 0)) T18_05_MTD
       from V2RETAIL.BRONZE.MATDOC m, p
       where m.BUDAT between to_char(p.M1, 'YYYYMMDD') and to_char(p.D, 'YYYYMMDD') and m.BWART in ('311', '312') and m.SHKZG = 'H'
         and ((m.LGORT = '0001' and m.UMLGO = '0018') or (m.LGORT = '0018' and m.UMLGO = '0005'))
       group by 1, 2),
k as (select coalesce(fs.STORE_CODE, mv.STORE_CODE) STORE_CODE, coalesce(fs.ARTICLE, mv.ARTICLE) ARTICLE,
        coalesce(OPEN_TD, 0) OPEN_TD, coalesce(OPEN_MTD, 0) OPEN_MTD, coalesce(CLOSE_Q, 0) CLOSE_Q,
        coalesce(T01_18_TD, 0) T01_18_TD, coalesce(T01_18_MTD, 0) T01_18_MTD, coalesce(T18_05_TD, 0) T18_05_TD, coalesce(T18_05_MTD, 0) T18_05_MTD
      from fs full outer join mv on mv.STORE_CODE = fs.STORE_CODE and mv.ARTICLE = fs.ARTICLE),
br as (select b.*, row_number() over (partition by b.STORE_CODE, b.ARTICLE order by b.HU_DATE nulls last, b.HU) RN from b),
x as (  -- store x articles not in the report (no 0005 closing stock) that had an opening or a move
  select k.* from k where not exists (select 1 from b where b.STORE_CODE = k.STORE_CODE and b.ARTICLE = k.ARTICLE)
    and (OPEN_TD <> 0 or OPEN_MTD <> 0 or T01_18_MTD <> 0 or T18_05_MTD <> 0)),
sm as (select STORE_CODE, any_value(STORE_NAME) STORE_NAME, any_value(STORE) STORE, any_value(ZONE) ZONE, any_value(REGION) REGION, any_value(STATE) STATE, any_value(STORE_STATUS) STORE_STATUS from b group by 1),
am as (select ARTICLE, any_value(SEG) SEG, any_value("DIV") "DIV", any_value(SUB_DIV) SUB_DIV, any_value(MAJ_CAT) MAJ_CAT, any_value(MC_CODE) MC_CODE, any_value(MC_DESC) MC_DESC,
         any_value(SSN) SSN, any_value(GEN_ART) GEN_ART, any_value(ARTICLE_DESC) ARTICLE_DESC, any_value(COLOR) COLOR, any_value(SIZE) SIZE, any_value(MRP) MRP from b group by 1)
select br.CLOSING_DATE, br.CLOSING_DATE_TXT, br.STORE_CODE, br.STORE_NAME, br.STORE, br.ZONE, br.REGION, br.STATE, br.STORE_STATUS, br.STOCK_TYPE, br.HU, br.HU_DATE, br.HU_DATE_TXT,
  br.PACK_OBJECT, br.PACK_MAT, br.AGING_DAYS, br.AGING_BUCKET, br.SEG, br."DIV", br.SUB_DIV, br.MAJ_CAT, br.MC_CODE, br.MC_DESC, br.SSN, br.GEN_ART, br.ARTICLE, br.ARTICLE_DESC,
  br.COLOR, br.SIZE, br.MRP, br.HU_PACKED_QTY, br.QTY, br.RATE, br.VALUE,
  iff(br.RN = 1, coalesce(k.OPEN_TD, 0), 0) OPEN_0005_TD_Q, iff(br.RN = 1, coalesce(k.OPEN_MTD, 0), 0) OPEN_0005_MTD_Q,
  iff(br.RN = 1, coalesce(k.T01_18_TD, 0), 0) SCAN_0001_0018_TD_Q, iff(br.RN = 1, coalesce(k.T01_18_MTD, 0), 0) SCAN_0001_0018_MTD_Q,
  iff(br.RN = 1, coalesce(k.T18_05_TD, 0), 0) SCAN_0018_0005_TD_Q, iff(br.RN = 1, coalesce(k.T18_05_MTD, 0), 0) SCAN_0018_0005_MTD_Q,
  iff(br.RN = 1, coalesce(k.CLOSE_Q, 0), 0) CLOSE_0005_TD_Q, iff(br.RN = 1, coalesce(k.CLOSE_Q, 0), 0) CLOSE_0005_MTD_Q,
  br.REFRESHED_AT, br.LAST_REFRESHED
from br left join k on k.STORE_CODE = br.STORE_CODE and k.ARTICLE = br.ARTICLE
union all
select p.D, to_varchar(p.D, 'DD-MM-YYYY'), x.STORE_CODE, sm.STORE_NAME, coalesce(sm.STORE, x.STORE_CODE), sm.ZONE, sm.REGION, sm.STATE, sm.STORE_STATUS, 'NO CLOSING STOCK', null, null, null,
  null, null, null, null, am.SEG, am."DIV", am.SUB_DIV, am.MAJ_CAT, am.MC_CODE, am.MC_DESC, am.SSN, am.GEN_ART, x.ARTICLE, am.ARTICLE_DESC,
  am.COLOR, am.SIZE, am.MRP, 0, 0, null, 0,
  x.OPEN_TD, x.OPEN_MTD, x.T01_18_TD, x.T01_18_MTD, x.T18_05_TD, x.T18_05_MTD, x.CLOSE_Q, x.CLOSE_Q, null, null
from x cross join p left join sm on sm.STORE_CODE = x.STORE_CODE left join am on am.ARTICLE = x.ARTICLE;
grant select on view V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU_ART_MV to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU_ART_MV to role PROGRAMMER_DEV_ROLE;
