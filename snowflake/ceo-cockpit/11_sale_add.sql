-- one-off backfill (LY of the FY start is needed for same-store growth): call V2RETAIL.PULSE.SP_CEO_CKPT_SALE_ADD('2025-04-01', current_date());
-- CEO Cockpit: sale that is on the till bill but outside the MIS merchandise sale (GOLD.MIS_STORE_DAY.SALE_V keeps only
-- article prefixes 1110-1313). Added to the cockpit's store sale only (user decision 2026-11-16); MIS / RXL stay merchandise-only.
--   SCRAP        = SAP billing lines (BRONZE.VBRP, FKART_ANA 'FP') outside 1110-1313: in practice 1710 store scrap, 1720 DC scrap
--   LOYALTY_CARD = loyalty card articles 1730000018/03/04 (Rs 200/500/1000). SAP never bills them (0 VBRP lines ever), so they
--                  come from the till: AXAPTA_SALESTRANS, live lines only (TRANSACTIONSTATUS = 0; status 1 = voided line, e.g.
--                  HK19 8-Nov-26 had a voided 173-card line), on posted bills (ENTRYSTATUS = 0). Value ex-GST, no cost (GM = sale).
-- Grain: store x day x kind, stores only (codes in GOLD.MIS_STORE_ATTR). Values ex-GST, like MIS SALE_V.

create table if not exists V2RETAIL.PULSE.CEO_CKPT_SALE_ADD (
  ST_CD varchar, DT date, KIND varchar, SALE_V number(18,2), GM_V number(18,2), SALE_Q number(18,3), REFRESHED_AT timestamp_ntz
) comment = 'CEO Cockpit: store-day sale outside the MIS merchandise sale - SCRAP (SAP VBRP non-1110..1313 articles) and LOYALTY_CARD (till lines, ex-GST). Added to MIS_STORE_DAY.SALE_V in the cockpit only. Maintained by PULSE.SP_CEO_CKPT_SALE_ADD.';

create or replace procedure V2RETAIL.PULSE.SP_CEO_CKPT_SALE_ADD(FROM_DT date, TO_DT date)
returns varchar
language sql
comment = 'Rebuilds PULSE.CEO_CKPT_SALE_ADD for FROM_DT..TO_DT. No transaction of its own, so SP_CEO_CKPT_BUILD can call it inside its transaction.'
execute as owner
as
$$
declare
  n1 int default 0;
  n2 int default 0;
begin
  delete from V2RETAIL.PULSE.CEO_CKPT_SALE_ADD where DT between :FROM_DT and :TO_DT;

  insert into V2RETAIL.PULSE.CEO_CKPT_SALE_ADD (ST_CD, DT, KIND, SALE_V, GM_V, SALE_Q, REFRESHED_AT)
  with st as (select distinct upper(trim(store_code)) st from V2RETAIL.GOLD.MIS_STORE_ATTR),
  l as (
    select upper(trim(p.WERKS)) st,
           try_to_date(left(replace(nullif(trim(p.FKDAT_ANA), '00000000'), '-', ''), 8), 'YYYYMMDD') dt,
           iff(coalesce(p.SHKZG, '') = 'X', -1, 1) sgn,
           abs(V2RETAIL.SILVER.SAP_NUM(p.NETWR)) netwr, abs(V2RETAIL.SILVER.SAP_NUM(p.WAVWR)) wavwr, abs(V2RETAIL.SILVER.SAP_NUM(p.FKIMG)) fkimg
    from V2RETAIL.BRONZE.VBRP p
    where p.FKART_ANA = 'FP' and coalesce(p.SHKZG, '') in ('', 'X')
      and p.FKDAT_ANA is not null and p.FKDAT_ANA not in ('', '00000000')
      -- exact complement of the MERCH flag in SILVER.VW_FACT_SALES_STORE_DAY_NET_SRC
      and not coalesce(try_to_number(left(ltrim(p.MATNR, '0'), 4)) between 1110 and 1313, false)
      and left(replace(p.FKDAT_ANA, '-', ''), 8) between to_char(:FROM_DT, 'YYYYMMDD') and to_char(:TO_DT, 'YYYYMMDD'))
  select l.st, l.dt, 'SCRAP', sum(sgn * netwr), sum(sgn * (netwr - wavwr)), sum(sgn * fkimg), current_timestamp()::timestamp_ntz
  from l join st on st.st = l.st
  where l.dt between :FROM_DT and :TO_DT
  group by 1, 2;
  n1 := sqlrowcount;

  insert into V2RETAIL.PULSE.CEO_CKPT_SALE_ADD (ST_CD, DT, KIND, SALE_V, GM_V, SALE_Q, REFRESHED_AT)
  with st as (select distinct upper(trim(store_code)) st from V2RETAIL.GOLD.MIS_STORE_ATTR),
  b as (select transactionid, upper(trim(store)) st, to_date(to_timestamp_ntz(businessdate, 9)) dt
        from V2RETAIL.CRM_BRONZE.AXAPTA_BILL_WISE_DATA
        where entrystatus = 0
          and businessdate >= date_part(epoch_nanosecond, :FROM_DT::timestamp_ntz)
          and businessdate < date_part(epoch_nanosecond, dateadd(day, 1, :TO_DT)::timestamp_ntz)),
  s as (select transactionid, upper(trim(store)) st, -qty q, -netamount v
        from V2RETAIL.CRM_BRONZE.AXAPTA_SALESTRANS
        where itemid in ('000000001730000018', '000000001730000003', '000000001730000004')
          and coalesce(transactionstatus, 0) = 0
          -- line business date may differ from the bill's by a day around midnight: read one day either side, date by the bill
          and businessdate >= date_part(epoch_nanosecond, dateadd(day, -1, :FROM_DT)::timestamp_ntz)
          and businessdate < date_part(epoch_nanosecond, dateadd(day, 2, :TO_DT)::timestamp_ntz))
  select b.st, b.dt, 'LOYALTY_CARD', sum(s.v), sum(s.v), sum(s.q), current_timestamp()::timestamp_ntz
  from s join b on b.transactionid = s.transactionid and b.st = s.st
  join st on st.st = b.st
  group by 1, 2;
  n2 := sqlrowcount;

  return 'CEO_CKPT_SALE_ADD ' || :FROM_DT || '..' || :TO_DT || ': scrap rows ' || n1 || ', card rows ' || n2;
end;
$$;
