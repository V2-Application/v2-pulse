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
--   Same formula as FinanceHUB sell-through (st-sync-sell-through, st-10, 29-Dec-2026), so a bill shows one 60-day
--   percent in both places. Per GRN x generic article (left 10 of MATNR):
--     units          = GRN lines BWART 101 / 102 of that document (S plus, H minus)
--     window         = GRN date to GRN date + 59, cut at the last sales date loaded
--     units_sold_60  = sales of the generic, all stores, inside the window
--     units_avail_60 = vendor receipts (BWART 101 / 102, PO 51 series, from 01-Jan-2024) from the first receipt to
--                      the window cut, less sales from the first receipt to the day before the GRN, never less
--                      than the receipts inside the window
--     ratio_60       = least(units_sold_60 / units_avail_60, 1), null when units_avail_60 is null or not above 0
--   GRN: UNITS_SOLD_60 = sum(units x ratio_60), ST_PCT_60 = that / sum(units); both null when an article has no
--   ratio_60 (band NO 60-DAY DATA YET). KPI_UNITS / KPI_SOLD_60 = the same without placeholder codes (generic with
--   6 digits or fewer after the leading zeros, non-merchandise, always 0 pct) and are what the report totals use.
--   Band: 60 days complete -> GREEN at 40 pct or more, else RED; under 60 days -> GREEN EARLY when already 40 pct
--   or more, else PENDING. Sales before 01-Apr-2025 are not in bronze (GRNs before: NO SALE DATA).
-- GOLD.CREDITORS_BILL_ST_DAY - the same 60-day percent per GRN for each day of the window (DAY_NO 1 = GRN date only,
--   60 = the full window), cut at the last sales date loaded. DAY_NO 60 or the last day loaded equals
--   CREDITORS_BILL_ST.ST_PCT_60 (checked 29-Dec on all 18,533 GRNs with a figure). The view reads the day of the bill
--   due date from it for ST_DUE_BAND (on track at due date, FinanceHUB target line).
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
alter table V2RETAIL.GOLD.CREDITORS_BILL_ST add column if not exists KPI_UNITS number(18,3);
alter table V2RETAIL.GOLD.CREDITORS_BILL_ST add column if not exists KPI_SOLD_60 number(18,3);

create table if not exists V2RETAIL.GOLD.CREDITORS_BILL_ST_DAY (
  GRN varchar, GRN_YEAR varchar, DAY_NO number(3,0), ST_PCT number(9,2), REFRESHED_AT timestamp_ntz);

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
    (GRN, GRN_YEAR, GRN_DATE, ARTICLES, UNITS_RECEIVED, UNITS_SOLD_60, ST_DAYS, ST_PCT_60, ST_BAND, SALES_TO,
     REFRESHED_AT, KPI_UNITS, KPI_SOLD_60)
    with
      gs as (select distinct ltrim(MAT_DOC, '0') grn, trim(MAT_DOC_YEAR) fy from V2RETAIL.GOLD.CREDITORS_OPEN_ITEM
             where nullif(trim(MAT_DOC), '') is not null and nullif(trim(MAT_DOC_YEAR), '') is not null
             union
             select SRC_GRN, SRC_GRN_YEAR from V2RETAIL.GOLD.CREDITORS_KA_SOURCE where SRC_GRN is not null and SRC_GRN_YEAR is not null),
      gl as (select ltrim(m.MBLNR, '0') grn, m.MJAHR fy, left(m.MATNR, 10) gen,
                    min(to_date(m.BUDAT, 'YYYYMMDD')) gdt, sum(iff(m.SHKZG = 'S', 1, -1) * m.MENGE) q
             from V2RETAIL.BRONZE.MATDOC m join gs on ltrim(m.MBLNR, '0') = gs.grn and m.MJAHR = gs.fy
             where m.BWART in ('101', '102')
             group by 1, 2, 3
             having sum(iff(m.SHKZG = 'S', 1, -1) * m.MENGE) <> 0),
      gens as (select distinct gen from gl),
      gd as (select grn, fy, min(gdt) d0 from gl group by 1, 2),
      gm as (select gl.gen, min(gd.d0) d0 from gl join gd on gd.grn = gl.grn and gd.fy = gl.fy group by 1),
      rd as (select left(m.MATNR, 10) gen, to_date(m.BUDAT, 'YYYYMMDD') d, sum(iff(m.SHKZG = 'S', 1, -1) * m.MENGE) q
             from V2RETAIL.BRONZE.MATDOC m
             where m.BWART in ('101', '102') and m.EBELN like '51%' and m.BUDAT >= '20240101'
               and left(m.MATNR, 10) in (select gen from gens)
             group by 1, 2),
      rc as (select gen, min(d) f, sum(q) rq from rd group by 1),
      sd as (select s.GEN_ART_NUMBER gen, s.DT d, sum(s.SALE_Q) q
             from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE s
             join gm on gm.gen = s.GEN_ART_NUMBER
             left join rc on rc.gen = gm.gen
             where s.DT >= least(coalesce(rc.f, gm.d0), gm.d0)
             group by 1, 2),
      sn as (select max(DT) s from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE where DT >= dateadd(day, -14, current_date())),
      w as (select gl.grn, gl.fy, gl.gen, gl.q, gd.d0, dateadd(day, 59, gd.d0) we,
                   least(dateadd(day, 59, gd.d0), sn.s) wc, sn.s snap
            from gl join gd on gd.grn = gl.grn and gd.fy = gl.fy cross join sn),
      ws as (select w.grn, w.fy, w.gen,
                    sum(iff(sd.d >= w.d0, sd.q, 0)) sold60,
                    sum(iff(sd.d < w.d0 and sd.d >= rc.f, sd.q, 0)) sold_pre
             from w join sd on sd.gen = w.gen and sd.d <= w.wc
             left join rc on rc.gen = w.gen
             group by 1, 2, 3),
      wr as (select w.grn, w.fy, w.gen, sum(rd.q) rq_cut, sum(iff(rd.d >= w.d0, rd.q, 0)) rq_in
             from w join rd on rd.gen = w.gen and rd.d <= w.wc
             group by 1, 2, 3),
      wa as (select w.grn, w.fy, w.gen, w.q, w.d0, w.snap,
                    iff(w.wc < w.d0, 0, coalesce(ws.sold60, 0)) sold60,
                    iff(w.wc < w.d0, null,
                        greatest(coalesce(wr.rq_cut, 0) - coalesce(ws.sold_pre, 0), coalesce(wr.rq_in, 0))) avail
             from w
             left join ws on ws.grn = w.grn and ws.fy = w.fy and ws.gen = w.gen
             left join wr on wr.grn = w.grn and wr.fy = w.fy and wr.gen = w.gen),
      t as (select grn, fy, min(d0) gdate, max(snap) sales_to, count(*) arts, sum(q) units,
                   sum(q * iff(avail > 0, greatest(least(sold60 / avail, 1), 0), null)) sold60,
                   sum(iff(length(ltrim(gen, '0')) <= 6, 0, q)) kpi_units,
                   sum(iff(length(ltrim(gen, '0')) <= 6, 0, q * iff(avail > 0, greatest(least(sold60 / avail, 1), 0), null))) kpi_sold60,
                   count_if(not (avail > 0) or avail is null) no60,
                   least(60, greatest(datediff(day, min(d0), max(snap)) + 1, 0)) st_days
            from wa group by 1, 2)
    select grn as GRN, fy as GRN_YEAR, gdate as GRN_DATE, arts as ARTICLES, units as UNITS_RECEIVED,
           iff(no60 = 0, sold60, null) as UNITS_SOLD_60, st_days as ST_DAYS,
           iff(no60 = 0, round(100 * sold60 / nullif(units, 0), 2), null) as ST_PCT_60,
           case when coalesce(units, 0) <= 0 then 'NO GRN QTY'
                when gdate < '2025-04-01' then 'NO SALE DATA'
                when no60 > 0 then 'NO 60-DAY DATA YET'
                when st_days >= 60 and sold60 >= 0.4 * units then 'GREEN (>= 40% IN 60 DAYS)'
                when st_days >= 60 then 'RED (< 40% IN 60 DAYS)'
                when sold60 >= 0.4 * units then 'GREEN EARLY (>= 40% BEFORE DAY 60)'
                else 'PENDING (UNDER 60 DAYS, BELOW 40%)' end as ST_BAND,
           sales_to as SALES_TO, current_timestamp()::timestamp_ntz as REFRESHED_AT,
           iff(no60 = 0, kpi_units, null) as KPI_UNITS, iff(no60 = 0, kpi_sold60, null) as KPI_SOLD_60
    from t
  ;
  insert overwrite into V2RETAIL.GOLD.CREDITORS_BILL_ST_DAY (GRN, GRN_YEAR, DAY_NO, ST_PCT, REFRESHED_AT)
    with
      gs as (select distinct ltrim(MAT_DOC, '0') grn, trim(MAT_DOC_YEAR) fy from V2RETAIL.GOLD.CREDITORS_OPEN_ITEM
             where nullif(trim(MAT_DOC), '') is not null and nullif(trim(MAT_DOC_YEAR), '') is not null
             union
             select SRC_GRN, SRC_GRN_YEAR from V2RETAIL.GOLD.CREDITORS_KA_SOURCE where SRC_GRN is not null and SRC_GRN_YEAR is not null),
      gl as (select ltrim(m.MBLNR, '0') grn, m.MJAHR fy, left(m.MATNR, 10) gen,
                    min(to_date(m.BUDAT, 'YYYYMMDD')) gdt, sum(iff(m.SHKZG = 'S', 1, -1) * m.MENGE) q
             from V2RETAIL.BRONZE.MATDOC m join gs on ltrim(m.MBLNR, '0') = gs.grn and m.MJAHR = gs.fy
             where m.BWART in ('101', '102')
             group by 1, 2, 3
             having sum(iff(m.SHKZG = 'S', 1, -1) * m.MENGE) <> 0),
      gens as (select distinct gen from gl),
      gd as (select grn, fy, min(gdt) d0 from gl group by 1, 2),
      gm as (select gl.gen, min(gd.d0) d0 from gl join gd on gd.grn = gl.grn and gd.fy = gl.fy group by 1),
      rd as (select left(m.MATNR, 10) gen, to_date(m.BUDAT, 'YYYYMMDD') d, sum(iff(m.SHKZG = 'S', 1, -1) * m.MENGE) q
             from V2RETAIL.BRONZE.MATDOC m
             where m.BWART in ('101', '102') and m.EBELN like '51%' and m.BUDAT >= '20240101'
               and left(m.MATNR, 10) in (select gen from gens)
             group by 1, 2),
      rc as (select gen, min(d) f, sum(q) rq from rd group by 1),
      sd as (select s.GEN_ART_NUMBER gen, s.DT d, sum(s.SALE_Q) q
             from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE s
             join gm on gm.gen = s.GEN_ART_NUMBER
             left join rc on rc.gen = gm.gen
             where s.DT >= least(coalesce(rc.f, gm.d0), gm.d0)
             group by 1, 2),
      sn as (select max(DT) s from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE where DT >= dateadd(day, -14, current_date())),
      k as (select row_number() over (order by seq4()) - 1 k from table(generator(rowcount => 60))),
      sp as (select gl.grn, gl.fy, gl.gen, gl.q, gd.d0, k.k, dateadd(day, k.k, gd.d0) dd
             from gl join gd on gd.grn = gl.grn and gd.fy = gl.fy cross join k cross join sn
             where dateadd(day, k.k, gd.d0) <= sn.s),
      pre as (select w0.grn, w0.fy, w0.gen,
                     (select coalesce(sum(sd.q), 0) from sd join rc on rc.gen = sd.gen where sd.gen = w0.gen and sd.d >= rc.f and sd.d < w0.d0) sold_pre,
                     (select coalesce(sum(rd.q), 0) from rd where rd.gen = w0.gen and rd.d < w0.d0) rq_before
              from (select gl.grn, gl.fy, gl.gen, gd.d0 from gl join gd on gd.grn = gl.grn and gd.fy = gl.fy) w0),
      dy as (select sp.grn, sp.fy, sp.gen, sp.q, sp.k,
                    sum(coalesce(sd.q, 0)) over (partition by sp.grn, sp.fy, sp.gen order by sp.k) cum_s,
                    sum(coalesce(rd.q, 0)) over (partition by sp.grn, sp.fy, sp.gen order by sp.k) cum_r
             from sp
             left join sd on sd.gen = sp.gen and sd.d = sp.dd
             left join rd on rd.gen = sp.gen and rd.d = sp.dd),
      da as (select dy.grn, dy.fy, dy.k, dy.q,
                    greatest(pre.rq_before + dy.cum_r - pre.sold_pre, dy.cum_r) avail, dy.cum_s
             from dy join pre on pre.grn = dy.grn and pre.fy = dy.fy and pre.gen = dy.gen)
    select grn as GRN, fy as GRN_YEAR, k + 1 as DAY_NO,
           iff(count_if(not (avail > 0) or avail is null) = 0,
               round(100 * sum(q * iff(avail > 0, greatest(least(cum_s / avail, 1), 0), null)) / nullif(sum(q), 0), 2), null) as ST_PCT,
           current_timestamp()::timestamp_ntz as REFRESHED_AT
    from da group by grn, fy, k
  ;
  return 'ka_source ' || (select count(*) from V2RETAIL.GOLD.CREDITORS_KA_SOURCE)
      || ', bill_st ' || (select count(*) from V2RETAIL.GOLD.CREDITORS_BILL_ST)
      || ', bill_st_day ' || (select count(*) from V2RETAIL.GOLD.CREDITORS_BILL_ST_DAY);
end;
$$;

create or replace task V2RETAIL.GOLD.TASK_REFRESH_CREDITORS_KA_ST
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 30 6,10 * * * Asia/Kolkata'
  comment = 'Dhyanu: V2Pulse CREDITORS REPORT - KA source RE + 60-day sale-through (snowflake/fin-creditors in v2-pulse)'
  as call V2RETAIL.GOLD.SP_REFRESH_CREDITORS_KA_ST();

alter task V2RETAIL.GOLD.TASK_REFRESH_CREDITORS_KA_ST resume;
