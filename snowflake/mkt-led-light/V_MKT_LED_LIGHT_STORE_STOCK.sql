-- MARKETING > DASHBOARDS > PLANNING > LED LIGHT (30-Dec-2026, V64150): "LADI LIGHT FORMAT" Excel (LED LIGHT.xlsx), same 17 columns.
-- One row per store x article for the 5 LED light articles, latest closing day. Stores only (ST_TYP = 'STORE').
-- Rows: every active store x all 5 articles (0 = none), plus any other store (upcoming, closed, not yet in the store master) with a figure.
-- Same sources as V_MKT_MRST_GIFT_SALE_VS_STOCK_DAILY_FROMMIS_V2 (the Excel's column names are that report's), except:
--   IN-TRANSIT = SLOC 0099 at stores + packed at DC / hub for the store (MIS Total Store Stock members), not SLOC 0013
--     (0013 is the write-off location; these articles never had stock there)
--   DO QTY = DOs created in the last 120 days (the report has no date column), so DO PENDING QTY is always a part of it
--   0014 / 0016 / CAPITALISED (marketing, 30-Dec-2026): 0014 and 0016 = closing stock of that SLOC, same day as STORE STOCK, not part of
--     STORE STOCK. CAPITALISED = goods issue to asset, movement 241 less reversal 242, all dates, any SLOC: marketing
--     named SLOC 0015, but SAP has no 0015 stock or movement; all 241 of these articles is posted from 0014
--   TOTAL STOCK = STORE STOCK + 0014 + CAPITALISED + 0016 + IN-TRANSIT, qty and value (V64150, 30-Dec-2026)
create or replace view V2RETAIL.PULSE.V_MKT_LED_LIGHT_STORE_STOCK copy grants
comment = 'V2Pulse Marketing LED LIGHT: store x article, 5 LED light articles, latest day. Built by snowflake/mkt-led-light (30-Dec-2026, V64150).'
as
with art as (
  select a.column1::number ARTICLE, p.MAJOR_CATEGORY_DESCRIPTION MAJ_CAT, p.ARTICLE_DESCRIPTION ARTICLE_DESC
  from values (1510040321), (1510040862), (1510041196), (1510041362), (1510044283) a
  left join V2RETAIL.AKS_SILVER.SLV_PRODUCT_MASTER_SNAP p on p.ARTICLE_NUMBER = a.column1::varchar
  qualify row_number() over (partition by a.column1 order by p.ARTICLE_CREATION_DATE desc nulls last) = 1),
stm as (
  select trim(ST_CD) ST_CD, ST_NM, ST_OP_DT, nullif(RDC_CD, 'NA') RDC_CD,
    upper(trim(STATE)) STATE /* the master has both 'Punjab' and 'PUNJAB' */, ST_STAT
  from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER where ST_TYP = 'STORE'
  qualify row_number() over (partition by trim(ST_CD) order by UPDATED_AT desc nulls last) = 1),
rgn as (   -- SAP region -> state, from the stores the master has
  select w.REGIO, mode(m.STATE) STATE from V2RETAIL.BRONZE.T001W w join stm m on m.ST_CD = w.WERKS where w.REGIO <> '' group by 1),
st as (
  select * from stm
  union all   -- new store codes SAP has and the store master does not yet (e.g. HY07 NIRMAL): shown only when they have a figure
  select w.WERKS, w.NAME1, null, null, r.STATE, 'NOT IN MASTER' from V2RETAIL.BRONZE.T001W w left join rgn r on r.REGIO = w.REGIO
  where w.VLFKZ = 'A' and regexp_like(w.WERKS, '(H[A-Z]|U[0-9])[0-9]{2}')
    and w.WERKS not in (select trim(ST_CD) from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER where ST_CD is not null)),
stk as (
  select trim(ST_CD) ST_CD, ARTICLE_NUMBER ARTICLE,
    sum(iff(KPI in ('0001','0002','0004','0005','0006','0008','0009','0017'), STOCK_Q, 0)) ST_Q,
    sum(iff(KPI in ('0001','0002','0004','0005','0006','0008','0009','0017'), STOCK_V, 0)) ST_V,
    sum(iff(KPI in ('0099','DH24_PRD','DW01_PRD','F_HUBPRD','G_HUBPRD','LQB_TRANSIT'), STOCK_Q, 0)) TR_Q,
    sum(iff(KPI in ('0099','DH24_PRD','DW01_PRD','F_HUBPRD','G_HUBPRD','LQB_TRANSIT'), STOCK_V, 0)) TR_V,
    sum(iff(KPI = '0014', STOCK_Q, 0)) S14_Q, sum(iff(KPI = '0014', STOCK_V, 0)) S14_V,
    sum(iff(KPI = '0016', STOCK_Q, 0)) S16_Q, sum(iff(KPI = '0016', STOCK_V, 0)) S16_V
  from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK
  where DT = (select max(DT) from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK where DT >= dateadd(day, -7, current_date) and KPI = '0001')
    and ARTICLE_NUMBER in (1510040321, 1510040862, 1510041196, 1510041362, 1510044283)
  group by 1, 2),
cap as (   -- capitalised: 241 = GI for asset, 242 = its reversal
  select trim(WERKS) ST_CD, try_to_number(ltrim(MATNR, '0')) ARTICLE, sum(iff(BWART = '241', MENGE, -MENGE)) CAP_Q,
    sum(iff(BWART = '241', DMBTR, -DMBTR)) CAP_V
  from V2RETAIL.BRONZE.MATDOC
  where BWART in ('241', '242')
    and MATNR in ('000000001510040321', '000000001510040862', '000000001510041196', '000000001510041362', '000000001510044283',
      '1510040321', '1510040862', '1510041196', '1510041362', '1510044283')   -- zero-padded up to Mar-2026, plain after
  group by 1, 2),
doz as (
  select ltrim(VBELN, '0') VBELN, max(ZPLANT) ZPLANT from V2RETAIL.BRONZE.ZSTODO_DATA where nullif(trim(ZPLANT), '') is not null group by 1),
dlv as (   -- delivery -> store (the final store when the DO goes via a hub)
  select ltrim(k.VBELN, '0') VBELN, max(coalesce(z.ZPLANT, ltrim(k.KUNNR, '0')))::varchar(20) ST_CD, max(k.VSTEL) VSTEL, max(k.LFART) LFART,
    max(coalesce(try_to_date(k.ERDAT::varchar, 'YYYYMMDD'), try_to_date(left(k.ERDAT::varchar, 10)))) DO_DT,
    max(coalesce(try_to_date(k.WADAT_IST::varchar, 'YYYYMMDD'), try_to_date(left(k.WADAT_IST::varchar, 10)))) GI_DT
  from V2RETAIL.BRONZE.LIKP k left join doz z on z.VBELN = ltrim(k.VBELN, '0') group by 1),
sto as (
  select coalesce(nullif(trim(p.STORE), ''), d.ST_CD)::varchar(20) ST_CD, try_to_number(ltrim(p.MATERIAL, '0')) ARTICLE, sum(p.PEN_QTY) STO_Q
  from V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC_SF p left join dlv d on d.VBELN = ltrim(p.DEST_BIN, '0')
  where try_to_number(ltrim(p.MATERIAL, '0')) in (select ARTICLE from art)
    and p.PUR_DATE = (select max(PUR_DATE) from V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC_SF)
  group by 1, 2),
v04 as (
  select d.ST_CD, try_to_number(ltrim(l.MATNR, '0')) ARTICLE, sum(l.GESME) V04_Q
  from V2RETAIL.BRONZE.LQUA_SNAPSHOT l join dlv d on d.VBELN = ltrim(l.LGPLA, '0')
  where l.LGNUM = 'V2R' and l.LGTYP = 'V04' and l.WERKS in ('DH24', 'DW01', 'DK04')
    and l.SNAP_DATE = (select max(SNAP_DATE) from V2RETAIL.BRONZE.LQUA_SNAPSHOT)
    and try_to_number(ltrim(l.MATNR, '0')) in (select ARTICLE from art)
  group by 1, 2),
dox as (
  select d.ST_CD, try_to_number(ltrim(p.MATNR, '0')) ARTICLE, sum(try_to_number(p.LFIMG::varchar, 18, 3)) DO_Q,
    sum(iff(d.GI_DT is null, try_to_number(p.LFIMG::varchar, 18, 3), 0)) DO_PEN_Q
  from V2RETAIL.BRONZE.LIPS p join dlv d on d.VBELN = ltrim(p.VBELN, '0')
  where d.VSTEL in ('DH24', 'DW01', 'DK04') and d.LFART in ('ZGST', 'ZUB1') and ltrim(coalesce(p.UECHA, ''), '0') = ''
    and d.DO_DT > dateadd(day, -120, current_date)
    and try_to_number(ltrim(p.MATNR, '0')) in (select ARTICLE from art)
  group by 1, 2)
select s.ST_CD STORE_CODE, s.ST_NM, a.ARTICLE, a.MAJ_CAT,
  coalesce(k.ST_Q, 0) + coalesce(k.S14_Q, 0) + coalesce(c.CAP_Q, 0) + coalesce(k.S16_Q, 0) + coalesce(k.TR_Q, 0) TOTAL_STOCK_QTY,
  round(coalesce(k.ST_V, 0), 2) + round(coalesce(k.S14_V, 0), 2) + round(coalesce(c.CAP_V, 0), 2) + round(coalesce(k.S16_V, 0), 2)
    + round(coalesce(k.TR_V, 0), 2) TOTAL_STOCK_VALUE,
  coalesce(k.ST_Q, 0) STORE_STOCK_QTY, round(coalesce(k.ST_V, 0), 2) STORE_STOCK_VALUE,
  coalesce(k.TR_Q, 0) IN_TRANSIT_QTY, round(coalesce(k.TR_V, 0), 2) IN_TRANSIT_VALUE,
  coalesce(t.STO_Q, 0) STO_PEN_QTY, s.ST_OP_DT STORE_OPENING_DATE, s.RDC_CD STORE_LINKED_RDC, s.STATE STORE_STATE,
  coalesce(v.V04_Q, 0) V04_LOCATION_QTY, coalesce(d.DO_Q, 0) DO_QTY, coalesce(d.DO_PEN_Q, 0) DO_PENDING_QTY,
  -- for the ONE LINER dashboard only (not in the 17-column report)
  a.ARTICLE_DESC, s.ST_STAT STORE_STATUS, iff(TOTAL_STOCK_QTY > 0, s.ST_CD, null) STOCK_STORE,
  iff(coalesce(d.DO_PEN_Q, 0) > 0, s.ST_CD, null) DO_PEND_STORE,
  -- in both, at the end so the older columns keep their place
  coalesce(k.S14_Q, 0) SLOC_0014_QTY, round(coalesce(k.S14_V, 0), 2) SLOC_0014_VALUE,
  coalesce(c.CAP_Q, 0) CAPITALISED_QTY, round(coalesce(c.CAP_V, 0), 2) CAPITALISED_VALUE,
  coalesce(k.S16_Q, 0) SLOC_0016_QTY, round(coalesce(k.S16_V, 0), 2) SLOC_0016_VALUE
from st s cross join art a
left join stk k on k.ST_CD = s.ST_CD and k.ARTICLE = a.ARTICLE
left join cap c on c.ST_CD = s.ST_CD and c.ARTICLE = a.ARTICLE
left join sto t on t.ST_CD = s.ST_CD and t.ARTICLE = a.ARTICLE
left join v04 v on v.ST_CD = s.ST_CD and v.ARTICLE = a.ARTICLE
left join dox d on d.ST_CD = s.ST_CD and d.ARTICLE = a.ARTICLE
where s.ST_STAT = 'ACT' or coalesce(k.ST_Q, 0) <> 0 or coalesce(k.TR_Q, 0) <> 0 or coalesce(t.STO_Q, 0) <> 0
   or coalesce(v.V04_Q, 0) <> 0 or coalesce(d.DO_Q, 0) <> 0
   or coalesce(k.S14_Q, 0) <> 0 or coalesce(k.S16_Q, 0) <> 0 or coalesce(c.CAP_Q, 0) <> 0
