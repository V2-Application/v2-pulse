create or replace view V_MKT_MRST_GIFT_SALE_VS_STOCK_DAILY_FROMMIS_V2(
	DT,
	STORE_CODE,
	ARTICLE_NUMBER,
	GEN_ART_DESC,
	MAJ_CAT,
	SALE_Q,
	SALE_V,
	GM_V,
	DISCOUNT_V,
	STOCK_Q,
	STOCK_V,
	STORE_STOCK_Q,
	STORE_STOCK_V,
	TRANSIT_STOCK_Q,
	TRANSIT_STOCK_V,
	STO_PEN_Q,
	ST_OP_DT,
	RDC_CD,
	STATE,
	STORE_TD_SALE_V,
	STORE_MTD_SALE_V,
	STORE_LYMTD_SALE_V,
	STORE_SALE_PSF,
	STORE_GROWTH_PCT,
	V04_Q,
	STORE_GROWTH_FRAC,
	STORE_GROWTH_PCT_TXT,
	DO_Q,
	DO_PEN_Q
) COMMENT='V2Pulse Marketing MRST Gift Sale vs Stock (FROM MIS), store x article x day (04-Dec-2026). Stock = store stock + in-transit, from PULSE.V_MKT_MRST_GIFT_STOCK_DAILY_FROMMIS_V2 (MIS Total Store Stock + KPI 0013); FULL OUTER JOIN with sale. 09-Dec-2026 (user): + STO_PEN_Q = STO picking pending qty (PEN_QTY) from BRONZE.ZWM_PICKING_PEN_PRD_RFC_SF on DT = PUR_DATE (that table keeps only the latest day, so earlier days show 0); store = STORE, or the delivery (DEST_BIN) customer LIKP.KUNNR when STORE is blank; gift articles only. 09-Dec-2026 (user) + store columns: ST_OP_DT/RDC_CD/STATE from AKS_SILVER.SLV_MIS_STORE_MASTER; STORE_TD_SALE_V / STORE_MTD_SALE_V / STORE_LYMTD_SALE_V = store total sale (all products) from BRONZE.DAY_WISE_ST_VAR_SALE for the day / 1st of month to the day / same dates last year; STORE_SALE_PSF = MTD sale / store area (ACT_ST_AREA, else ST_AREA); STORE_GROWTH_PCT = (MTD - LYMTD) / LYMTD x 100 (blank when no LY sale; STORE_GROWTH_FRAC = same as a fraction for the dashboard % format, STORE_GROWTH_PCT_TXT = same with a % sign for the report); V04_Q = DC V04 bin qty (LQUA_SNAPSHOT LGNUM V2R LGTYP V04, DH24/DW01/DK04, bin = delivery -> LIKP.KUNNR store) of the article on SNAP_DATE = DT (snapshot keeps ~3 days). Before: Scripts/sf/mrst_gift_sto/view_before_20261209.sql and view_sto.sql. 15-Dec-2026 (user): + DO_Q = gift qty of SAP deliveries (LIKP/LIPS, type ZGST/ZUB1, from DH24/DW01/DK04, no batch sub-lines) created on DT for the store (ZSTODO_DATA.ZPLANT when the DO goes via a hub, else LIKP.KUNNR); DO_PEN_Q = qty of those DOs created in the 120 days up to DT whose goods issue (WADAT_IST) was not done by DT (a row for every pending day). Before: view_before_do_20261215.sql'
 as
with stock_agg as (
  select DT, STORE_CODE, ARTICLE_NUMBER, max(GEN_ART_DESC) GEN_ART_DESC, max(MAJ_CAT) MAJ_CAT,
         sum(STOCK_Q) STOCK_Q, sum(STOCK_V) STOCK_V,
         sum(iff(KPI='0013',0,STOCK_Q)) STORE_STOCK_Q, sum(iff(KPI='0013',0,STOCK_V)) STORE_STOCK_V,
         sum(iff(KPI='0013',STOCK_Q,0)) TRANSIT_STOCK_Q, sum(iff(KPI='0013',STOCK_V,0)) TRANSIT_STOCK_V
  from V2RETAIL.PULSE.V_MKT_MRST_GIFT_STOCK_DAILY_FROMMIS_V2 group by 1,2,3),
base as (
select coalesce(s.DT,k.DT) DT, coalesce(s.STORE_CODE,k.STORE_CODE) STORE_CODE, coalesce(s.ARTICLE_NUMBER,k.ARTICLE_NUMBER) ARTICLE_NUMBER,
  coalesce(s.GEN_ART_DESC,k.GEN_ART_DESC) GEN_ART_DESC, coalesce(s.MAJ_CAT,k.MAJ_CAT) MAJ_CAT,
  coalesce(s.SALE_Q,0) SALE_Q, coalesce(s.SALE_V,0) SALE_V, coalesce(s.GM_V,0) GM_V, coalesce(s.DISCOUNT_V,0) DISCOUNT_V,
  coalesce(k.STOCK_Q,0) STOCK_Q, coalesce(k.STOCK_V,0) STOCK_V,
  coalesce(k.STORE_STOCK_Q,0) STORE_STOCK_Q, coalesce(k.STORE_STOCK_V,0) STORE_STOCK_V,
  coalesce(k.TRANSIT_STOCK_Q,0) TRANSIT_STOCK_Q, coalesce(k.TRANSIT_STOCK_V,0) TRANSIT_STOCK_V
from V2RETAIL.CUSTOM_MKT_RPTS.MRST_GIFT_SALE_DAILY_FROMMIS s
full outer join stock_agg k on s.DT=k.DT and s.STORE_CODE=k.STORE_CODE and s.ARTICLE_NUMBER=k.ARTICLE_NUMBER),
art as (select ARTICLE_NUMBER, max(GEN_ART_DESC) GEN_ART_DESC, max(MAJ_CAT) MAJ_CAT from base where DT >= dateadd(day,-120,current_date) group by 1),
sto as (
  select p.PUR_DATE DT, coalesce(nullif(trim(p.STORE),''),ltrim(k.KUNNR,'0'))::varchar(20) STORE_CODE, try_to_number(ltrim(p.MATERIAL,'0')) ARTICLE_NUMBER,
    sum(p.PEN_QTY) STO_PEN_Q
  from V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC_SF p
  left join (select VBELN, max(KUNNR) KUNNR from V2RETAIL.BRONZE.LIKP group by 1) k on ltrim(k.VBELN,'0')=ltrim(p.DEST_BIN,'0')
  where try_to_number(ltrim(p.MATERIAL,'0')) in (select ARTICLE_NUMBER from art)
  group by 1,2,3),
sd as (select ST_CD, DT, sum(SALE_V) TD from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE group by 1,2),
sm as (select ST_CD, DT, TD, sum(TD) over (partition by ST_CD, date_trunc('month',DT) order by DT rows between unbounded preceding and current row) MTD from sd),
ly as (select s.ST_CD, s.DT, sum(l.TD) LYMTD from sm s join sd l on l.ST_CD=s.ST_CD
         and l.DT between date_trunc('month',dateadd(year,-1,s.DT)) and dateadd(year,-1,s.DT) group by 1,2),
stm as (select ST_CD, max(ST_OP_DT) ST_OP_DT, max(nullif(RDC_CD,'NA')) RDC_CD, max(STATE) STATE,
          max(coalesce(nullif(ACT_ST_AREA,0),nullif(ST_AREA,0))) AREA from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
v04 as (select l.SNAP_DATE DT, ltrim(k.KUNNR,'0') STORE_CODE, try_to_number(ltrim(l.MATNR,'0')) ARTICLE_NUMBER, sum(l.GESME) V04_Q
          from V2RETAIL.BRONZE.LQUA_SNAPSHOT l join (select VBELN, max(KUNNR) KUNNR from V2RETAIL.BRONZE.LIKP group by 1) k on ltrim(k.VBELN,'0')=ltrim(l.LGPLA,'0')
          where l.LGNUM='V2R' and l.LGTYP='V04' and l.WERKS in ('DH24','DW01','DK04')
            and try_to_number(ltrim(l.MATNR,'0')) in (select ARTICLE_NUMBER from art) group by 1,2,3),
doz as (select ltrim(VBELN,'0') VBELN, max(ZPLANT) ZPLANT from V2RETAIL.BRONZE.ZSTODO_DATA where nullif(trim(ZPLANT),'') is not null group by 1),
dol as (
  select ltrim(k.VBELN,'0') VBELN, coalesce(z.ZPLANT, ltrim(k.KUNNR,'0'))::varchar(20) STORE_CODE, try_to_number(ltrim(p.MATNR,'0')) ARTICLE_NUMBER,
    coalesce(try_to_date(k.ERDAT,'YYYYMMDD'), try_to_date(left(k.ERDAT,10))) DO_DT,
    coalesce(try_to_date(k.WADAT_IST,'YYYYMMDD'), try_to_date(left(k.WADAT_IST,10))) GI_DT,
    max(k.WBSTK) WBSTK, sum(try_to_number(p.LFIMG,18,3)) DO_Q
  from V2RETAIL.BRONZE.LIPS p join V2RETAIL.BRONZE.LIKP k on k.VBELN = p.VBELN
  left join doz z on z.VBELN = ltrim(k.VBELN,'0')
  where k.VSTEL in ('DH24','DW01','DK04') and k.LFART in ('ZGST','ZUB1') and ltrim(coalesce(p.UECHA,''),'0') = ''
    and try_to_number(ltrim(p.MATNR,'0')) in (select ARTICLE_NUMBER from art)
  group by 1,2,3,4,5),
dod as (select DO_DT DT, STORE_CODE, ARTICLE_NUMBER, sum(DO_Q) DO_Q from dol group by 1,2,3),
dts as (select dateadd(day, -seq4() - 1, current_date) DT from table(generator(rowcount => 900))),
dop as (select d.DT, o.STORE_CODE, o.ARTICLE_NUMBER, sum(o.DO_Q) DO_PEN_Q from dol o
  join dts d on d.DT >= o.DO_DT and d.DT < dateadd(day, 120, o.DO_DT) and (o.GI_DT is null or d.DT < o.GI_DT)
  group by 1,2,3),
dox as (select coalesce(a.DT,b.DT) DT, coalesce(a.STORE_CODE,b.STORE_CODE) STORE_CODE, coalesce(a.ARTICLE_NUMBER,b.ARTICLE_NUMBER) ARTICLE_NUMBER,
  coalesce(a.DO_Q,0) DO_Q, coalesce(b.DO_PEN_Q,0) DO_PEN_Q
  from dod a full outer join dop b on a.DT=b.DT and a.STORE_CODE=b.STORE_CODE and a.ARTICLE_NUMBER=b.ARTICLE_NUMBER),
fin0 as (
select coalesce(b.DT,t.DT) DT, coalesce(b.STORE_CODE,t.STORE_CODE) STORE_CODE, coalesce(b.ARTICLE_NUMBER,t.ARTICLE_NUMBER) ARTICLE_NUMBER,
  coalesce(b.GEN_ART_DESC,a.GEN_ART_DESC) GEN_ART_DESC, coalesce(b.MAJ_CAT,a.MAJ_CAT) MAJ_CAT,
  coalesce(b.SALE_Q,0) SALE_Q, coalesce(b.SALE_V,0) SALE_V, coalesce(b.GM_V,0) GM_V, coalesce(b.DISCOUNT_V,0) DISCOUNT_V,
  coalesce(b.STOCK_Q,0) STOCK_Q, coalesce(b.STOCK_V,0) STOCK_V,
  coalesce(b.STORE_STOCK_Q,0) STORE_STOCK_Q, coalesce(b.STORE_STOCK_V,0) STORE_STOCK_V,
  coalesce(b.TRANSIT_STOCK_Q,0) TRANSIT_STOCK_Q, coalesce(b.TRANSIT_STOCK_V,0) TRANSIT_STOCK_V,
  coalesce(t.STO_PEN_Q,0) STO_PEN_Q
from base b
full outer join sto t on b.DT=t.DT and b.STORE_CODE=t.STORE_CODE and b.ARTICLE_NUMBER=t.ARTICLE_NUMBER
left join art a on a.ARTICLE_NUMBER=t.ARTICLE_NUMBER),
fin as (
select coalesce(f.DT,d.DT) DT, coalesce(f.STORE_CODE,d.STORE_CODE) STORE_CODE, coalesce(f.ARTICLE_NUMBER,d.ARTICLE_NUMBER) ARTICLE_NUMBER,
  coalesce(f.GEN_ART_DESC,a.GEN_ART_DESC) GEN_ART_DESC, coalesce(f.MAJ_CAT,a.MAJ_CAT) MAJ_CAT,
  coalesce(f.SALE_Q,0) SALE_Q, coalesce(f.SALE_V,0) SALE_V, coalesce(f.GM_V,0) GM_V, coalesce(f.DISCOUNT_V,0) DISCOUNT_V,
  coalesce(f.STOCK_Q,0) STOCK_Q, coalesce(f.STOCK_V,0) STOCK_V, coalesce(f.STORE_STOCK_Q,0) STORE_STOCK_Q, coalesce(f.STORE_STOCK_V,0) STORE_STOCK_V,
  coalesce(f.TRANSIT_STOCK_Q,0) TRANSIT_STOCK_Q, coalesce(f.TRANSIT_STOCK_V,0) TRANSIT_STOCK_V, coalesce(f.STO_PEN_Q,0) STO_PEN_Q,
  coalesce(d.DO_Q,0) DO_Q, coalesce(d.DO_PEN_Q,0) DO_PEN_Q
from fin0 f
full outer join dox d on f.DT=d.DT and f.STORE_CODE=d.STORE_CODE and f.ARTICLE_NUMBER=d.ARTICLE_NUMBER
left join art a on a.ARTICLE_NUMBER=d.ARTICLE_NUMBER)
select f.DT, f.STORE_CODE, f.ARTICLE_NUMBER, f.GEN_ART_DESC, f.MAJ_CAT, f.SALE_Q, f.SALE_V, f.GM_V, f.DISCOUNT_V, f.STOCK_Q, f.STOCK_V,
  f.STORE_STOCK_Q, f.STORE_STOCK_V, f.TRANSIT_STOCK_Q, f.TRANSIT_STOCK_V, f.STO_PEN_Q,
  m.ST_OP_DT, m.RDC_CD, m.STATE,
  coalesce(sm.TD,0) STORE_TD_SALE_V, sm.MTD STORE_MTD_SALE_V, ly.LYMTD STORE_LYMTD_SALE_V,
  round(sm.MTD / nullif(m.AREA,0), 2) STORE_SALE_PSF,
  round((sm.MTD - ly.LYMTD) / nullif(ly.LYMTD,0) * 100, 2) STORE_GROWTH_PCT,
  coalesce(v.V04_Q,0) V04_Q,
  (sm.MTD - ly.LYMTD) / nullif(ly.LYMTD,0) STORE_GROWTH_FRAC,
  iff(ly.LYMTD is null or ly.LYMTD=0, null, to_varchar(round((sm.MTD - ly.LYMTD) / ly.LYMTD * 100, 2), 'FM999990.00') || '%') STORE_GROWTH_PCT_TXT,
  f.DO_Q, f.DO_PEN_Q
from fin f
left join stm m on m.ST_CD=f.STORE_CODE
left join sm on sm.ST_CD=f.STORE_CODE and sm.DT=f.DT
left join ly on ly.ST_CD=f.STORE_CODE and ly.DT=f.DT
left join v04 v on v.DT=f.DT and v.STORE_CODE=f.STORE_CODE and v.ARTICLE_NUMBER=f.ARTICLE_NUMBER
-- 11-Dec-2026 (user): stores only - no RDC / DC / hub codes (DH24, DW01, DK04, DH27, DB05, DK02, ...): store master ST_TYP = 'STORE'
where f.STORE_CODE in (select ST_CD from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER where ST_TYP = 'STORE');