create or replace view V2RETAIL.PULSE.V_SCM_HOURLY_SCANNING copy grants (
	DATE,
	DC,
	CARD_ID,
	PICKER_NAME,
	DESIGNATION,
	AGEING,
	BENCHMARK,
	HOURLY_BENCHMARK,
	OLD_NEW,
	PICKING_START_TIME,
	END_TIME,
	BGT_QTY_1000,
	ACT_QTY_1000,
	PCT_1000,
	BGT_QTY_1100,
	ACT_QTY_1100,
	PCT_1100,
	BGT_QTY_1200,
	ACT_QTY_1200,
	PCT_1200,
	BGT_QTY_1240,
	ACT_QTY_1240,
	PCT_1240,
	BGT_QTY_1400,
	ACT_QTY_1400,
	PCT_1400,
	BGT_QTY_1500,
	ACT_QTY_1500,
	PCT_1500,
	BGT_QTY_1600,
	ACT_QTY_1600,
	PCT_1600,
	BGT_QTY_1700,
	ACT_QTY_1700,
	PCT_1700,
	ACT_QTY_1800,
	ACT_QTY_DAY,
	PCT_DAY,
	DEST_PLANTS,
	SCAN_LINES,
	REMARKS
) COMMENT='Hourly scanning per picker (SAP ZWM_HU_BIN): cumulative scanned qty at 10:00 .. 18:00 and day total vs benchmark by ageing, per DC (DH24 / DW01) and day.'
 as
with dmap as (select DEST_BIN as vbeln, max(PLANT) as dc from V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC group by 1),
lmap as (select VBELN as vbeln, max(WERKS) as dc from V2RETAIL.BRONZE.LIPS where VBELN in (select distinct VBELN from V2RETAIL.BRONZE.ZWM_HU_BIN_RFC) group by 1),   -- 17-Dec-2026: DC fallback from the delivery (LIPS) when not in picking-pending and the login is numeric
s as (
  select to_date(h.ERDAT, 'YYYYMMDD') as scan_date,
         coalesce(m.dc, case when upper(trim(h.HHT_USER)) like 'DC%' then 'DH24' when upper(trim(h.HHT_USER)) like any ('CT%', 'KO%') then 'DW01' end, l.dc, 'UNKNOWN') as dc,   
         iff(regexp_like(trim(h.HHT_USER), '^[0-9]+$'), ltrim(trim(h.HHT_USER), '0'), upper(trim(h.HHT_USER))) as picker,
         h.UZEIT as t, try_to_number(h.MENGE, 18, 3) as q, h.WERKS as werks
  from V2RETAIL.BRONZE.ZWM_HU_BIN_RFC h
  left join dmap m on m.vbeln = h.VBELN
  left join lmap l on l.vbeln = h.VBELN
  where try_to_date(h.ERDAT, 'YYYYMMDD') is not null),
a as (
  select scan_date, dc, picker, min(t) as t0, max(t) as t1, count(distinct werks) as plants, count(*) as scans,
         sum(iff(t <= '100059', q, 0)) as a10, sum(iff(t <= '110059', q, 0)) as a11, sum(iff(t <= '120059', q, 0)) as a12,
         sum(iff(t <= '124059', q, 0)) as a1240, sum(iff(t <= '140059', q, 0)) as a14, sum(iff(t <= '150059', q, 0)) as a15,
         sum(iff(t <= '160059', q, 0)) as a16, sum(iff(t <= '170059', q, 0)) as a17, sum(iff(t <= '180059', q, 0)) as a18,
         sum(q) as aday
  from s group by 1, 2, 3),
e as (
  select upper(trim(m."Ecode")) as ecode, max(m."FULL NAME") as name, max(g."DesignationName") as desig, max(m."DOJ")::date as doj
  from V2RETAIL.BRONZE.HRMS_EMP_MASTER m
  left join V2RETAIL.BRONZE.HRMS_DESIGNATION_MASTER g on g."DesignationId" = m."DesignationId"
  group by 1),
b as (
  select a.*, e.name, e.desig, e.ecode is not null as in_hrms,
         iff(e.doj >= '2015-01-01', datediff(day, e.doj, a.scan_date), null) as ageing
  from a left join e on e.ecode = a.picker),
c as (
  select b.*, case when ageing is null then null when ageing <= 15 then 1000 when ageing <= 30 then 2000 else 3000 end as bm from b)
select scan_date as DATE, dc as DC, picker as CARD_ID, coalesce(name, '-') as PICKER_NAME, coalesce(desig, '-') as DESIGNATION,
       ageing as AGEING, bm as BENCHMARK, bm / 8 as HOURLY_BENCHMARK,
       case when ageing is null then null when ageing <= 15 then 'NEW' else 'OLD' end as OLD_NEW,
       substr(t0, 1, 2) || ':' || substr(t0, 3, 2) as PICKING_START_TIME, substr(t1, 1, 2) || ':' || substr(t1, 3, 2) as END_TIME,
       bm / 8 * 2 as BGT_QTY_1000, a10 as ACT_QTY_1000, div0(a10, bm / 8 * 2) as PCT_1000,
       bm / 8 * 3 as BGT_QTY_1100, a11 as ACT_QTY_1100, div0(a11, bm / 8 * 3) as PCT_1100,
       bm / 8 * 4 as BGT_QTY_1200, a12 as ACT_QTY_1200, div0(a12, bm / 8 * 4) as PCT_1200,
       bm / 8 * 4.5 as BGT_QTY_1240, a1240 as ACT_QTY_1240, div0(a1240, bm / 8 * 4.5) as PCT_1240,
       bm / 8 * 5 as BGT_QTY_1400, a14 as ACT_QTY_1400, div0(a14, bm / 8 * 5) as PCT_1400,
       bm / 8 * 6 as BGT_QTY_1500, a15 as ACT_QTY_1500, div0(a15, bm / 8 * 6) as PCT_1500,
       bm / 8 * 7 as BGT_QTY_1600, a16 as ACT_QTY_1600, div0(a16, bm / 8 * 7) as PCT_1600,
       bm as BGT_QTY_1700, a17 as ACT_QTY_1700, div0(a17, bm) as PCT_1700,
       a18 as ACT_QTY_1800, aday as ACT_QTY_DAY, div0(aday, bm) as PCT_DAY,
       plants as DEST_PLANTS, scans as SCAN_LINES,
       iff(in_hrms, null, 'UNKNOWN ID (not in HRMS: device / shared login?)') as REMARKS
from c;