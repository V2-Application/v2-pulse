-- Vendor Performance Report (V2Pulse B&M): PO-line delivery performance per vendor.
-- Same logic and column names as V2RETAIL.MIS_REPORTS.V_PO_DELIVERY_PERFORMANCE (EKKO + EKPO + EKET + EKBE), with two fixes:
--   1. EBELP is joined on LTRIM(EBELP,'0'): EKPO holds '00010' while older EKET/EKBE rows hold '10', so the source view finds no
--      receipt and no delivery date for almost every PO raised before Jun-2026 (they show as CLOSED NOT RECEIVED).
--   2. EKET.EINDT is parsed by shape: it mixes YYYYMMDD and ISO timestamps, and TRY_TO_DATE(EINDT,'YYYYMMDD') nulls the ISO rows.
-- Scope: external-vendor PO types only (stock transfers ZSTO/ZUB1/ZSTF... have one internal vendor), POs from 1-Apr-2024.
-- Materialised because the source view scans all of EKPO/EKET/EKBE on every read; rebuilt daily by SILVER.TASK_VND_PERF_DAILY.
use schema V2RETAIL.SILVER;

create or replace procedure V2RETAIL.SILVER.SP_VND_PERF_BUILD()
returns varchar
language sql
execute as owner
as
$$
begin
  create or replace table V2RETAIL.SILVER.VND_PERF_PO_LINE
    comment = 'Vendor Performance Report (V2Pulse B&M): PO-line delivery performance, external-vendor POs from FY24-25. Built by SILVER.SP_VND_PERF_BUILD().'
  as
  with k as (
    select EBELN, try_to_date(BEDAT, 'YYYYMMDD') PO_DOC_DATE, BSART, LIFNR, nullif(trim(EKGRP), '') EKGRP
    from V2RETAIL.BRONZE.EKKO
    where nvl(trim(LOEKZ), '') = '' and BSART in ('ZMNB', 'ZMNT', 'ZSER', 'ZFAB', 'ZSUB', 'ZACC', 'ZSFB')
      and try_to_date(BEDAT, 'YYYYMMDD') >= '2024-04-01'
  ), p as (
    select EBELN, ltrim(EBELP, '0') LN, EBELP, WERKS, SATNR, MATNR, TXZ01,
           try_to_decimal(MENGE, 18, 3) PO_QTY, try_to_decimal(NETWR, 18, 2) PO_VAL,
           try_to_decimal(NETPR, 18, 2) NETPR, nullif(try_to_decimal(PEINH, 18, 3), 0) PEINH,
           nvl(trim(ELIKZ), '') = 'X' DLV_COMPLETE
    from V2RETAIL.BRONZE.EKPO
    where nvl(trim(LOEKZ), '') = '' and nvl(trim(RETPO), '') = '' and EBELN in (select EBELN from k)
  ), s as (
    select EBELN, LN, min(D) PO_DELIVERY_DATE, max(D) LAST_SCHED_DATE
    from (select distinct EBELN, ltrim(EBELP, '0') LN, ETENR,
                 iff(EINDT like '____-__-__%', try_to_date(left(EINDT, 10)), try_to_date(EINDT, 'YYYYMMDD')) D
          from V2RETAIL.BRONZE.EKET where EBELN in (select EBELN from k))
    group by 1, 2
  ), g as (
    select EBELN, ltrim(EBELP, '0') LN,
           sum(iff(SHKZG = 'H', -1, 1) * try_to_decimal(MENGE, 18, 3)) GRC_QTY,
           sum(iff(SHKZG = 'H', -1, 1) * try_to_decimal(DMBTR, 18, 2)) GRC_VAL,
           min(try_to_date(left(BUDAT, 10))) FIRST_GRC_DATE,
           max(try_to_date(left(BUDAT, 10))) LAST_GRC_DATE,
           count(distinct GJAHR || BELNR) GRC_DOCS
    from V2RETAIL.BRONZE.EKBE where VGABE = '1' and EBELN in (select EBELN from k)
    group by 1, 2
  ), c as (   -- delivery-date changes from SAP change documents (CDPOS, since 30-Sep-2025): the line's original date and how often it moved
    select EBELN, ltrim(PO_LINE_NO, '0') LN, min(iff(CHANGE_NO = 1, OLD_DATE, null)) ORIG_DATE, count(*) DATE_CHANGES,
           count_if(CHANGE_SOURCE = 'SRM') SRM_CHANGES, max(CHANGED_AT_IST)::date LAST_DATE_CHANGE
    from V2RETAIL.SILVER.V_PO_DEL_DATE_CHANGE_LOG where EBELN in (select EBELN from k)
    group by 1, 2
  ), b as (
    select c.ORIG_DATE, nvl(c.DATE_CHANGES, 0) DATE_CHANGES, nvl(c.SRM_CHANGES, 0) SRM_CHANGES, c.LAST_DATE_CHANGE, k.PO_DOC_DATE, k.BSART PO_TYPE, ltrim(k.LIFNR, '0') VENDOR, v.NAME1 VENDOR_NAME, v.ORT01 VENDOR_CITY, k.EKGRP PUR_GROUP,
           p.WERKS SITE, p.EBELN PO_NUMBER, p.EBELP PO_LINE,
           nullif(ltrim(p.SATNR, '0'), '') GEN_ARTICLE, ltrim(p.MATNR, '0') VARIANT_ARTICLE, p.TXZ01 ARTICLE_DESC,
           s.PO_DELIVERY_DATE, s.LAST_SCHED_DATE, p.PO_QTY, p.PO_VAL, p.NETPR, p.PEINH, p.DLV_COMPLETE,
           nvl(g.GRC_QTY, 0) GRC_QTY, nvl(g.GRC_VAL, 0) GRC_VAL, g.FIRST_GRC_DATE, g.LAST_GRC_DATE, nvl(g.GRC_DOCS, 0) GRC_DOCS
    from p
    join k on k.EBELN = p.EBELN
    left join s on s.EBELN = p.EBELN and s.LN = p.LN
    left join g on g.EBELN = p.EBELN and g.LN = p.LN
    left join c on c.EBELN = p.EBELN and c.LN = p.LN
    left join (select ltrim(LIFNR, '0') LIFNR, max(trim(NAME1)) NAME1, max(trim(ORT01)) ORT01 from V2RETAIL.BRONZE.LFA1 group by 1) v
           on v.LIFNR = ltrim(k.LIFNR, '0')
  ), t as (select convert_timezone('Asia/Kolkata', current_timestamp())::date TODAY
  ), l as (
  select b.ORIG_DATE, b.DATE_CHANGES, b.SRM_CHANGES, b.LAST_DATE_CHANGE, b.PO_DOC_DATE, b.PO_TYPE, b.VENDOR, b.VENDOR_NAME, b.VENDOR_CITY, b.PUR_GROUP, b.SITE, b.PO_NUMBER, b.PO_LINE,
         b.GEN_ARTICLE, b.VARIANT_ARTICLE, b.ARTICLE_DESC,
         a.SEG, a.DIV DIVISION, a.SUB_DIV, a.MAJ_CAT,
         b.PO_DELIVERY_DATE, b.LAST_SCHED_DATE, b.PO_QTY, b.PO_VAL,
         b.FIRST_GRC_DATE, b.LAST_GRC_DATE, b.GRC_DOCS, b.GRC_QTY, b.GRC_VAL, b.DLV_COMPLETE,
         iff(b.DLV_COMPLETE, 0, greatest(b.PO_QTY - b.GRC_QTY, 0)) PEND_PO_QTY,
         round(iff(b.DLV_COMPLETE, 0, greatest(b.PO_QTY - b.GRC_QTY, 0)) * b.NETPR / nvl(b.PEINH, 1), 2) PEND_PO_VAL,
         round(100 * b.GRC_QTY / nullif(b.PO_QTY, 0), 1) FILL_RATE_PCT,
         case when b.GRC_QTY >= b.PO_QTY                 then 'FULLY RECEIVED'
              when b.DLV_COMPLETE and b.GRC_QTY > 0       then 'CLOSED SHORT'
              when b.DLV_COMPLETE                         then 'CLOSED NOT RECEIVED'
              when b.GRC_QTY > 0                          then 'PARTIALLY RECEIVED'
              else 'NOT RECEIVED' end DELIVERY_STATUS,
         case when b.GRC_QTY >= b.PO_QTY and b.LAST_GRC_DATE <= b.PO_DELIVERY_DATE then 'ON TIME'
              when b.GRC_QTY >= b.PO_QTY                                             then 'LATE'
              when b.DLV_COMPLETE                                                    then 'CLOSED'
              when b.PO_DELIVERY_DATE < t.TODAY                                      then 'OVERDUE'
              else 'NOT DUE' end ON_TIME_STATUS,
         case when b.GRC_QTY >= b.PO_QTY then datediff(day, b.PO_DELIVERY_DATE, b.LAST_GRC_DATE)
              when not b.DLV_COMPLETE then greatest(datediff(day, b.PO_DELIVERY_DATE, t.TODAY), 0)
         end DELAY_DAYS,
         datediff(day, b.PO_DOC_DATE, b.FIRST_GRC_DATE) LEAD_TIME_DAYS,
         t.TODAY AS_OF, current_timestamp() BUILT_AT
  from b cross join t
  left join V2RETAIL.SILVER.HERO_DIM_GENART a on a.GEN_ART_NUMBER::varchar = coalesce(b.GEN_ARTICLE, b.VARIANT_ARTICLE)
  ), f as (   -- performance flags. A line is DUE (rated) once its delivery date has passed or it is received / closed.
  select l.*,
         iff(PO_DELIVERY_DATE < AS_OF or DLV_COMPLETE or GRC_QTY >= PO_QTY, 1, 0) DUE_F,
         iff(ON_TIME_STATUS = 'ON TIME', 1, 0) OTIF_F,
         -- on-time delivery regardless of quantity: the last receipt came by the delivery date (lines with a receipt only)
         iff(GRC_QTY > 0 and (DLV_COMPLETE or GRC_QTY >= PO_QTY), iff(LAST_GRC_DATE <= PO_DELIVERY_DATE, 1, 0), null) OTD_F,
         -- the same against the original delivery date (before any change; same as current where the line never moved)
         nvl(ORIG_DATE, PO_DELIVERY_DATE) ORIG_DELIVERY_DATE,
         iff(GRC_QTY > 0 and (DLV_COMPLETE or GRC_QTY >= PO_QTY), iff(LAST_GRC_DATE <= nvl(ORIG_DATE, PO_DELIVERY_DATE), 1, 0), null) OTD_ORIG_F
  from l
  ), v as (   -- vendor grade over the last 12 months of delivery dates: score = (on-time delivery % + fill rate %) / 2 on due lines
  select VENDOR, sum(PO_VAL * OTD_F) / nullif(sum(iff(OTD_F is not null, PO_VAL, 0)), 0) V_OTD,
         sum(least(greatest(GRC_QTY, 0), PO_QTY)) / nullif(sum(PO_QTY), 0) V_FILL, count(*) V_LINES
  from f where DUE_F = 1 and PO_DELIVERY_DATE > dateadd(month, -12, AS_OF) group by 1
  )
  select f.*, round(100 * (nvl(v.V_OTD, 0) + least(nvl(v.V_FILL, 0), 1)) / 2, 1) VENDOR_SCORE,
         case when v.VENDOR is null or v.V_LINES < 20 then '9 · Not rated (under 20 due lines in 12 months)'
              when (nvl(v.V_OTD, 0) + least(nvl(v.V_FILL, 0), 1)) / 2 >= 0.90 then 'A · 90+'
              when (nvl(v.V_OTD, 0) + least(nvl(v.V_FILL, 0), 1)) / 2 >= 0.75 then 'B · 75-90'
              when (nvl(v.V_OTD, 0) + least(nvl(v.V_FILL, 0), 1)) / 2 >= 0.60 then 'C · 60-75'
              else 'D · under 60' end VENDOR_GRADE
  from f left join v on v.VENDOR = f.VENDOR;
  return 'VND_PERF_PO_LINE rows: ' || (select count(*) from V2RETAIL.SILVER.VND_PERF_PO_LINE);
end;
$$;

call V2RETAIL.SILVER.SP_VND_PERF_BUILD();
