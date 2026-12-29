-- CREDITORS REPORT (V2Pulse fin_creditors), 29-Dec-2026 (Dhyanu): source RE of a tagged KA, and 60-day sale-through.
-- User: "using those re for now 1 re can we find the po no and all things that we are doing the re rows" and
-- "show the sale through percentage as 60 days with 40% threshold".
-- Run as DHYANU_SVC / PROGRAMMER_DEV_ROLE with sf_admin.py --run (statements end with a semicolon; the procedure body
-- sits between dollar quotes). Idempotent: safe to re-run. Then 01_v_fin_creditors.sql (the view reads both tables).
--
-- GOLD.CREDITORS_KA_SOURCE - one row per KA document seen in GOLD.CREDITORS_OPEN_ITEM (all kept snapshots).
--   What the KA cleared: BRONZE.BSAK items whose clearing document (AUGBL + AUGGJ) is the KA, same vendor. A cleared
--   item that is itself a plain KA (a balance tagged again) is followed down, up to 10 levels. RE_COUNT = distinct REs
--   found. Only when RE_COUNT = 1 the source RE is resolved: BKPF.AWKEY = MIRO no + year, XBLNR / BLDAT = vendor
--   invoice no / date; EKBE (VGABE 2, the MIRO) = PO (EBELN) and GRN (LFBNR / LFGJA); gate entry = ZGENHD EDOCNO
--   for that PO + invoice no when exactly one, else the PO only gate entry when exactly one, else blank.
--   Checked 29-Dec on the 7,718 open RE rows: MIRO, PO and material doc equal the SAP report on every row; gate
--   entry rule equal on 4,859 of 4,866. Financier payer accounts (M1 203083, Kredx 203374 / 203954, ABCL 203907,
--   Ujjivan 204030, SMFG 204172) are left out.
-- GOLD.CREDITORS_BILL_ST - one row per GRN (material document) of an open item or of a KA source RE.
--   Units received = the GRN 101 lines (MATDOC RECORD_TYPE MDOC; MDOC_CP is a copy) less 102 reversals of it.
--   Units sold in 60 days, pooled per article: the article sold-to-received ratio up to GRN date + 59 days (all vendor
--   receipts since 01-Apr-2025, 101 less 102 / 122; sales of all stores from BRONZE.DAY_WISE_ST_VAR_SALE since
--   01-Apr-2025), at most 1, times this GRN units of the article. Two GRNs of the same articles get the same ratio, so
--   sales are not counted twice (first-in-first-out gave the later GRN 0, e.g. GANPATI 5010842694 after 31-Oct).
--   ST % = sold / received. Band: 60 days complete -> GREEN at 40% or more, else RED; under 60 days -> GREEN EARLY
--   when already 40% or more, else PENDING. Sales before 01-Apr-2025 are not in bronze (GRNs before: NO SALE DATA).
-- Task: 06:30 and 10:30 IST, after the 05:50 creditors load (CREDITORS_GOLD_DAILY) and the night bronze load.

create table if not exists V2RETAIL.GOLD.CREDITORS_KA_SOURCE (
  VENDOR varchar, KA_DOC varchar, KA_YEAR varchar, RE_COUNT number(9,0),
  SRC_RE varchar, SRC_RE_YEAR varchar, SRC_RE_LEVEL number(3,0),
  SRC_MIRO varchar, SRC_MIRO_YEAR varchar, SRC_PO varchar, SRC_GRN varchar, SRC_GRN_YEAR varchar,
  SRC_INV_NO varchar, SRC_INV_DATE date, SRC_GATE_ENTRY varchar, REFRESHED_AT timestamp_ntz);

create table if not exists V2RETAIL.GOLD.CREDITORS_BILL_ST (
  GRN varchar, GRN_YEAR varchar, GRN_DATE date, ARTICLES number(9,0), UNITS_RECEIVED number(18,3),
  UNITS_SOLD_60 number(18,3), ST_DAYS number(3,0), ST_PCT_60 number(9,2), ST_BAND varchar, SALES_TO date,
  REFRESHED_AT timestamp_ntz);

create or replace procedure V2RETAIL.GOLD.SP_REFRESH_CREDITORS_KA_ST()
  returns varchar
  language sql
  execute as owner
as
$$
begin
  insert overwrite into V2RETAIL.GOLD.CREDITORS_KA_SOURCE
    with recursive
      fin as (select column1 v from values ('203083'), ('203374'), ('203954'), ('203907'), ('204030'), ('204172')),
      k as (select distinct ltrim(VENDOR, '0') ven, ltrim(DOC_NO, '0') doc, FISC_YEAR::varchar fy
            from V2RETAIL.GOLD.CREDITORS_OPEN_ITEM
            where DOC_TYPE = 'KA' and ltrim(VENDOR, '0') not in (select v from fin)),
      e as (select distinct ltrim(LIFNR, '0') ven, ltrim(AUGBL, '0') augbl, AUGGJ auggj, ltrim(BELNR, '0') belnr, GJAHR gjahr,
                   BLART blart, coalesce(UMSKZ, '') umskz
            from V2RETAIL.BRONZE.BSAK
            where BUKRS = '1100' and ltrim(LIFNR, '0') in (select ven from k) and BELNR <> AUGBL),
      r (ven, ka, kfy, belnr, gjahr, blart, umskz, lvl) as (
            select k.ven, k.doc, k.fy, e.belnr, e.gjahr, e.blart, e.umskz, 1
            from k join e on e.ven = k.ven and e.augbl = k.doc and e.auggj = k.fy
            union all
            select r.ven, r.ka, r.kfy, e.belnr, e.gjahr, e.blart, e.umskz, r.lvl + 1
            from r join e on e.ven = r.ven and e.augbl = r.belnr and e.auggj = r.gjahr
            where r.blart = 'KA' and r.umskz = '' and r.lvl < 10),
      c as (select ven, ka, kfy, count(distinct iff(blart = 'RE', belnr || '/' || gjahr, null)) re_count,
                   max(iff(blart = 'RE', belnr, null)) re, max(iff(blart = 'RE', gjahr, null)) re_fy,
                   min(iff(blart = 'RE', lvl, null)) re_lvl
            from r group by 1, 2, 3),
      b as (select ltrim(bk.BELNR, '0') doc, bk.GJAHR fy, max(left(bk.AWKEY, 10)) miro, max(substr(bk.AWKEY, 11, 4)) miro_fy,
                   max(nullif(trim(bk.XBLNR), '')) inv, max(try_to_date(bk.BLDAT, 'YYYYMMDD')) inv_dt
            from V2RETAIL.BRONZE.BKPF bk
            join c on c.re_count = 1 and ltrim(bk.BELNR, '0') = c.re and bk.GJAHR = c.re_fy
            where bk.BUKRS = '1100' group by 1, 2),
      x as (select ek.BELNR, ek.GJAHR, max(nullif(ltrim(ek.EBELN, '0'), '')) po, max(nullif(ltrim(ek.LFBNR, '0'), '')) grn,
                   max(nullif(ek.LFGJA, '')) grn_fy
            from V2RETAIL.BRONZE.EKBE ek join b on ek.BELNR = b.miro and ek.GJAHR = b.miro_fy
            where ek.VGABE = '2' group by 1, 2),
      gi as (select ltrim(VPONO, '0') po, upper(trim(INVNO)) inv, min(EDOCNO) ge, count(distinct EDOCNO) n
             from V2RETAIL.BRONZE.ZGENHD where coalesce(DELET, '') = '' group by 1, 2),
      gp as (select ltrim(VPONO, '0') po, min(EDOCNO) ge, count(distinct EDOCNO) n
             from V2RETAIL.BRONZE.ZGENHD where coalesce(DELET, '') = '' group by 1)
    select c.ven as VENDOR, c.ka as KA_DOC, c.kfy as KA_YEAR, c.re_count as RE_COUNT,
           iff(c.re_count = 1, c.re, null) as SRC_RE, iff(c.re_count = 1, c.re_fy, null) as SRC_RE_YEAR,
           iff(c.re_count = 1, c.re_lvl, null) as SRC_RE_LEVEL,
           b.miro as SRC_MIRO, b.miro_fy as SRC_MIRO_YEAR, x.po as SRC_PO, x.grn as SRC_GRN, x.grn_fy as SRC_GRN_YEAR,
           b.inv as SRC_INV_NO, b.inv_dt as SRC_INV_DATE,
           case when gi.n = 1 then gi.ge when gp.n = 1 then gp.ge end as SRC_GATE_ENTRY,
           current_timestamp()::timestamp_ntz as REFRESHED_AT
    from c
    left join b on c.re_count = 1 and b.doc = c.re and b.fy = c.re_fy
    left join x on x.BELNR = b.miro and x.GJAHR = b.miro_fy
    left join gi on gi.po = x.po and gi.inv = upper(b.inv)
    left join gp on gp.po = x.po
  ;
  insert overwrite into V2RETAIL.GOLD.CREDITORS_BILL_ST
    with
      gs as (select distinct ltrim(MAT_DOC, '0') grn, trim(MAT_DOC_YEAR) fy from V2RETAIL.GOLD.CREDITORS_OPEN_ITEM
             where nullif(trim(MAT_DOC), '') is not null and nullif(trim(MAT_DOC_YEAR), '') is not null
             union
             select SRC_GRN, SRC_GRN_YEAR from V2RETAIL.GOLD.CREDITORS_KA_SOURCE where SRC_GRN is not null and SRC_GRN_YEAR is not null),
      g as (select ltrim(m.MBLNR, '0') grn, m.MJAHR fy, try_to_number(m.MATNR) art, sum(m.MENGE) qty,
                   min(to_date(m.BUDAT, 'YYYYMMDD')) gdate
            from V2RETAIL.BRONZE.MATDOC m join gs on ltrim(m.MBLNR, '0') = gs.grn and m.MJAHR = gs.fy
            where m.RECORD_TYPE = 'MDOC' and m.BWART = '101' and m.BUDAT >= '20250301' group by 1, 2, 3),
      rv as (select ltrim(m.SMBLN, '0') grn, try_to_number(m.MATNR) art, sum(m.MENGE) qty
             from V2RETAIL.BRONZE.MATDOC m
             where m.RECORD_TYPE = 'MDOC' and m.BWART = '102' and m.BUDAT >= '20250301'
               and ltrim(m.SMBLN, '0') in (select grn from g) group by 1, 2),
      w as (select grn, fy, min(gdate) gdate from g group by 1, 2),
      mx as (select max(DT) d from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE where DT >= dateadd(day, -15, current_date())),
      arts as (select distinct art from g),
      rc as (select try_to_number(m.MATNR) art, to_date(m.BUDAT, 'YYYYMMDD') d, sum(iff(m.SHKZG = 'H', -1, 1) * m.MENGE) q
             from V2RETAIL.BRONZE.MATDOC m
             where m.RECORD_TYPE = 'MDOC' and m.BWART in ('101', '102', '122') and m.BUDAT >= '20250401'
               and nullif(trim(m.LIFNR), '') is not null and try_to_number(m.MATNR) in (select art from arts) group by 1, 2),
      sa as (select ARTICLE_NUMBER art, DT, sum(SALE_Q) q from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE
             where DT >= '2025-04-01' and ARTICLE_NUMBER in (select art from arts) group by 1, 2),
      cr as (select g.grn, g.fy, g.art, sum(rc.q) cum_recv
             from g join w on w.grn = g.grn and w.fy = g.fy
             join rc on rc.art = g.art and rc.d <= dateadd(day, 59, w.gdate)
             group by 1, 2, 3),
      cs as (select g.grn, g.fy, g.art, sum(sa.q) cum_sold
             from g join w on w.grn = g.grn and w.fy = g.fy
             join sa on sa.art = g.art and sa.DT <= dateadd(day, 59, w.gdate)
             group by 1, 2, 3),
      a as (select g.grn, g.fy, w.gdate, g.art, greatest(g.qty - coalesce(rv.qty, 0), 0) recv,
                   least(1, greatest(coalesce(cs.cum_sold, 0), 0) / nullif(greatest(coalesce(cr.cum_recv, 0), g.qty - coalesce(rv.qty, 0)), 0)) ratio
            from g join w on w.grn = g.grn and w.fy = g.fy
            left join rv on rv.grn = g.grn and rv.art = g.art
            left join cr on cr.grn = g.grn and cr.fy = g.fy and cr.art = g.art
            left join cs on cs.grn = g.grn and cs.fy = g.fy and cs.art = g.art),
      t as (select a.grn, a.fy, a.gdate, count_if(a.recv > 0) arts, sum(a.recv) units, sum(a.recv * coalesce(a.ratio, 0)) sold60,
                   least(60, greatest(datediff(day, a.gdate, mx.d) + 1, 0)) st_days, mx.d sales_to
            from a, mx group by a.grn, a.fy, a.gdate, mx.d)
    select grn as GRN, fy as GRN_YEAR, gdate as GRN_DATE, arts as ARTICLES, units as UNITS_RECEIVED, sold60 as UNITS_SOLD_60,
           st_days as ST_DAYS, round(100 * sold60 / nullif(units, 0), 2) as ST_PCT_60,
           case when coalesce(units, 0) = 0 then 'NO GRN QTY'
                when gdate < '2025-04-01' then 'NO SALE DATA'
                when st_days >= 60 and sold60 >= 0.4 * units then 'GREEN (>= 40% IN 60 DAYS)'
                when st_days >= 60 then 'RED (< 40% IN 60 DAYS)'
                when sold60 >= 0.4 * units then 'GREEN EARLY (>= 40% BEFORE DAY 60)'
                else 'PENDING (UNDER 60 DAYS, BELOW 40%)' end as ST_BAND,
           sales_to as SALES_TO, current_timestamp()::timestamp_ntz as REFRESHED_AT
    from t
  ;
  return 'ka_source ' || (select count(*) from V2RETAIL.GOLD.CREDITORS_KA_SOURCE)
      || ', bill_st ' || (select count(*) from V2RETAIL.GOLD.CREDITORS_BILL_ST);
end;
$$;

create or replace task V2RETAIL.GOLD.TASK_REFRESH_CREDITORS_KA_ST
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 30 6,10 * * * Asia/Kolkata'
  comment = 'Dhyanu: V2Pulse CREDITORS REPORT - KA source RE + 60-day sale-through (snowflake/fin-creditors in v2-pulse)'
  as call V2RETAIL.GOLD.SP_REFRESH_CREDITORS_KA_ST();

alter task V2RETAIL.GOLD.TASK_REFRESH_CREDITORS_KA_ST resume;
