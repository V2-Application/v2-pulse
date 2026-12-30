-- Vendor Wise Booking Vs Paid (Ram Sir's report; FinanceHUB Ledger Reconciliation > Booking vs Paid) for V2Pulse.
-- Owner: Dhyanu (finance). Run as DHYANU_SVC / PROGRAMMER_DEV_ROLE, warehouse COMPUTE_WH (run_sql.py executes one
-- statement per double-semicolon block).
--
-- Same rules as FinanceHUB's Summary / TD MTD tabs (supabase/functions/_shared/ledger-summary.ts), chosen by the user
-- on 24-Dec-2026 ("bill date + clearing date"):
--   BOOKING      doc types RE / RF / KR          counted on the bill date (BLDAT)          value DMBTR
--   PAYMENT      ZP / KZ, debit (S), cleared     counted on the clearing date (AUGDT)      value DMBTR
--   CREDIT MEMO  KG                              counted on the bill date                  value DMBTR
--   ADJUSTMENT   KA / XK                         counted on the clearing date (open: bill date)   value signed (credit +)
--   As of day D an item counts only if its bill date <= D (as FinanceHUB): the day it counts on is
--   EVENT_DATE = GREATEST(base date, bill date); TD needs base date = EVENT_DATE, MTD the same month, YTD base date in the FY.
--   CL (closing) as of D = items with bill date <= D, open or cleared after D (credit +). OP = CL on the day before 1-Apr.
--   TD = day D, MTD = 1st of D's month to D, YTD = 1-Apr to D.
--   DETAIL lists each line on the day it is counted on (EVENT_DATE = base date: bill date, or clearing date for
--   payments / cleared adjustments), so today's detail totals equal today's TD / MTD / YTD exactly. (17 adjustment
--   lines in FY 26-27 were cleared before their bill date and before 1-Apr: FinanceHUB leaves them out of YTD, so does this.)
-- LAST_REFRESHED is written on today's rows only, so a refresh leaves earlier days' rows unchanged and Pulse Mart
-- (which re-copies a date whose rows changed) does not reload all 2 M rows every 2 hours.
-- Refresh: task GOLD.TASK_REFRESH_FIN_VND_BVP, every 2 hours 08:15-22:15 IST (BRONZE BSIK/BSAK sync intraday).
-- Data: V2RETAIL.CRM_BRONZE.VW_BSIK_OPEN + VW_BSAK_CLEARED (BRONZE BSIK / BSAK, company 1100), the views FinanceHUB reads.
-- Not here (FinanceHUB-only data): Cr Days, Site Name, Cl Val-VDR (the vendor's uploaded ledger balance).

create table if not exists V2RETAIL.GOLD.FIN_VND_BVP_DAILY (
  AS_OF DATE, VENDOR_CODE VARCHAR, VENDOR_NAME VARCHAR, VENDOR_CITY VARCHAR,
  OP_COUNT NUMBER(18,0), OP_VAL NUMBER(18,2), CL_COUNT NUMBER(18,0), CL_VAL NUMBER(18,2),
  TD_BK_COUNT NUMBER(18,0), TD_BK_VAL NUMBER(18,2), MTD_BK_COUNT NUMBER(18,0), MTD_BK_VAL NUMBER(18,2),
  YTD_BK_COUNT NUMBER(18,0), YTD_BK_VAL NUMBER(18,2),
  TD_PAY_COUNT NUMBER(18,0), TD_PAY_VAL NUMBER(18,2), MTD_PAY_COUNT NUMBER(18,0), MTD_PAY_VAL NUMBER(18,2),
  YTD_PAY_COUNT NUMBER(18,0), YTD_PAY_VAL NUMBER(18,2),
  TD_CN_COUNT NUMBER(18,0), TD_CN_VAL NUMBER(18,2), MTD_CN_COUNT NUMBER(18,0), MTD_CN_VAL NUMBER(18,2),
  YTD_CN_COUNT NUMBER(18,0), YTD_CN_VAL NUMBER(18,2),
  TD_ADJ_COUNT NUMBER(18,0), TD_ADJ_VAL NUMBER(18,2), MTD_ADJ_COUNT NUMBER(18,0), MTD_ADJ_VAL NUMBER(18,2),
  YTD_ADJ_COUNT NUMBER(18,0), YTD_ADJ_VAL NUMBER(18,2),
  LAST_REFRESHED VARCHAR
);;

create table if not exists V2RETAIL.GOLD.FIN_VND_BVP_DETAIL (
  EVENT_DATE DATE, VENDOR_CODE VARCHAR, VENDOR_NAME VARCHAR, VENDOR_CITY VARCHAR, CLASS VARCHAR,
  DOC_NO VARCHAR, FISCAL_YEAR VARCHAR, LINE_NO VARCHAR, DOC_TYPE VARCHAR, BILL_REF VARCHAR,
  BILL_DATE DATE, POSTING_DATE DATE, CLEARING_DATE DATE, CLEARING_DOC VARCHAR, STATUS VARCHAR,
  BOOKING_COUNT NUMBER(18,0), BOOKING_VAL NUMBER(18,2), PAYMENT_VAL NUMBER(18,2), CN_VAL NUMBER(18,2), ADJ_VAL NUMBER(18,2),
  LAST_REFRESHED VARCHAR
);;

create or replace procedure V2RETAIL.GOLD.SP_REFRESH_FIN_VND_BVP()
returns varchar
language sql
execute as owner
as
$$
declare
  asof date;
  fys  date;
  ts   varchar;
  n_daily number;
  n_detail number;
begin
  asof := convert_timezone('Asia/Kolkata', current_timestamp())::date;
  fys  := iff(month(asof) >= 4, date_from_parts(year(asof), 4, 1), date_from_parts(year(asof) - 1, 4, 1));
  ts   := to_varchar(convert_timezone('Asia/Kolkata', current_timestamp()), 'DD-Mon-YYYY HH24:MI') || ' IST';

  create or replace temporary table TMP_BVP_CLS as
  with items as (
    select belnr, gjahr, buzei, vendor_code, doc_type, bill_ref, doc_date, posting_date,
           null::date as clearing_date, null::varchar as clearing_doc, amount, dc, 'OPEN' as status
      from V2RETAIL.CRM_BRONZE.VW_BSIK_OPEN where doc_date is not null
    union all
    select belnr, gjahr, buzei, vendor_code, doc_type, bill_ref, doc_date, posting_date,
           clearing_date, clearing_doc, amount, dc, 'CLEARED'
      from V2RETAIL.CRM_BRONZE.VW_BSAK_CLEARED where doc_date is not null
  ),
  c1 as (
    select i.*, iff(dc = 'H', amount, -amount) as signed_amount,
           case when doc_type in ('RE', 'RF', 'KR') then 'BOOKING'
                when doc_type in ('ZP', 'KZ') and clearing_date is not null and dc = 'S' then 'PAYMENT'
                when doc_type in ('KA', 'XK') then 'ADJUSTMENT'
                when doc_type = 'KG' then 'CREDIT MEMO' end as cls
      from items i
  )
  select c1.*,
         case cls when 'PAYMENT' then clearing_date when 'ADJUSTMENT' then coalesce(clearing_date, doc_date)
                  else doc_date end as base_date,
         greatest(base_date, doc_date) as ev_date,
         iff(cls = 'ADJUSTMENT', signed_amount, amount) as val
    from c1;

  insert overwrite into V2RETAIL.GOLD.FIN_VND_BVP_DETAIL
  with lfa as (
    select lpad(trim(lifnr), 10, '0') as vendor_code, max(name1) as vendor_name, max(ort01) as vendor_city
      from V2RETAIL.BRONZE.LFA1 group by 1
  )
  select c.base_date, ltrim(c.vendor_code, '0'), l.vendor_name, l.vendor_city, c.cls,
         c.belnr, c.gjahr, c.buzei, c.doc_type, c.bill_ref, c.doc_date, c.posting_date, c.clearing_date, c.clearing_doc, c.status,
         iff(c.cls = 'BOOKING', 1, null), iff(c.cls = 'BOOKING', c.val, null), iff(c.cls = 'PAYMENT', c.val, null),
         iff(c.cls = 'CREDIT MEMO', c.val, null), iff(c.cls = 'ADJUSTMENT', c.val, null),
         iff(c.base_date = :asof, :ts, null)
    from TMP_BVP_CLS c left join lfa l on l.vendor_code = c.vendor_code
   where c.cls is not null and c.base_date >= :fys and c.ev_date <= :asof;
  select count(*) into :n_detail from V2RETAIL.GOLD.FIN_VND_BVP_DETAIL;  -- sqlrowcount counts overwritten rows too

  insert overwrite into V2RETAIL.GOLD.FIN_VND_BVP_DAILY
  with cl_ev as (
    select vendor_code, doc_date as d, signed_amount as v, 1 as c from TMP_BVP_CLS
     where clearing_date is null or clearing_date > doc_date
    union all
    select vendor_code, clearing_date, -signed_amount, -1 from TMP_BVP_CLS where clearing_date > doc_date
  ),
  op as (select vendor_code, sum(c) as op_c, sum(v) as op_v from cl_ev where d < :fys group by 1),
  cl_day as (select vendor_code, d, sum(c) as c, sum(v) as v from cl_ev where d between :fys and :asof group by 1, 2),
  fl as (
    select vendor_code, ev_date as d, cls, val,
           base_date = ev_date as f_td,
           date_trunc('month', base_date) = date_trunc('month', ev_date) as f_mtd,
           base_date >= :fys as f_ytd
      from TMP_BVP_CLS where cls is not null and ev_date between :fys and :asof
  ),
  fl_day as (
    select vendor_code, d,
      count_if(cls = 'BOOKING' and f_td) td_bk_c, sum(iff(cls = 'BOOKING' and f_td, val, 0)) td_bk_v,
      count_if(cls = 'BOOKING' and f_mtd) m_bk_c, sum(iff(cls = 'BOOKING' and f_mtd, val, 0)) m_bk_v,
      count_if(cls = 'BOOKING' and f_ytd) y_bk_c, sum(iff(cls = 'BOOKING' and f_ytd, val, 0)) y_bk_v,
      count_if(cls = 'PAYMENT' and f_td) td_pay_c, sum(iff(cls = 'PAYMENT' and f_td, val, 0)) td_pay_v,
      count_if(cls = 'PAYMENT' and f_mtd) m_pay_c, sum(iff(cls = 'PAYMENT' and f_mtd, val, 0)) m_pay_v,
      count_if(cls = 'PAYMENT' and f_ytd) y_pay_c, sum(iff(cls = 'PAYMENT' and f_ytd, val, 0)) y_pay_v,
      count_if(cls = 'CREDIT MEMO' and f_td) td_cn_c, sum(iff(cls = 'CREDIT MEMO' and f_td, val, 0)) td_cn_v,
      count_if(cls = 'CREDIT MEMO' and f_mtd) m_cn_c, sum(iff(cls = 'CREDIT MEMO' and f_mtd, val, 0)) m_cn_v,
      count_if(cls = 'CREDIT MEMO' and f_ytd) y_cn_c, sum(iff(cls = 'CREDIT MEMO' and f_ytd, val, 0)) y_cn_v,
      count_if(cls = 'ADJUSTMENT' and f_td) td_adj_c, sum(iff(cls = 'ADJUSTMENT' and f_td, val, 0)) td_adj_v,
      count_if(cls = 'ADJUSTMENT' and f_mtd) m_adj_c, sum(iff(cls = 'ADJUSTMENT' and f_mtd, val, 0)) m_adj_v,
      count_if(cls = 'ADJUSTMENT' and f_ytd) y_adj_c, sum(iff(cls = 'ADJUSTMENT' and f_ytd, val, 0)) y_adj_v
    from fl group by 1, 2
  ),
  vendors as (
    select vendor_code from op where op_c <> 0 or op_v <> 0
    union select vendor_code from cl_day
    union select vendor_code from fl_day
  ),
  cal as (
    select d from (select dateadd('day', seq4(), :fys) as d from table(generator(rowcount => 400))) where d <= :asof
  ),
  grid as (
    select v.vendor_code, cal.d,
      coalesce(o.op_c, 0) as op_c, coalesce(o.op_v, 0) as op_v,
      coalesce(o.op_c, 0) + sum(coalesce(cd.c, 0)) over (partition by v.vendor_code order by cal.d rows unbounded preceding) as cl_c,
      coalesce(o.op_v, 0) + sum(coalesce(cd.v, 0)) over (partition by v.vendor_code order by cal.d rows unbounded preceding) as cl_v,
      coalesce(f.td_bk_c, 0) td_bk_c, coalesce(f.td_bk_v, 0) td_bk_v,
      sum(coalesce(f.m_bk_c, 0)) over (partition by v.vendor_code, date_trunc('month', cal.d) order by cal.d rows unbounded preceding) m_bk_c,
      sum(coalesce(f.m_bk_v, 0)) over (partition by v.vendor_code, date_trunc('month', cal.d) order by cal.d rows unbounded preceding) m_bk_v,
      sum(coalesce(f.y_bk_c, 0)) over (partition by v.vendor_code order by cal.d rows unbounded preceding) y_bk_c,
      sum(coalesce(f.y_bk_v, 0)) over (partition by v.vendor_code order by cal.d rows unbounded preceding) y_bk_v,
      coalesce(f.td_pay_c, 0) td_pay_c, coalesce(f.td_pay_v, 0) td_pay_v,
      sum(coalesce(f.m_pay_c, 0)) over (partition by v.vendor_code, date_trunc('month', cal.d) order by cal.d rows unbounded preceding) m_pay_c,
      sum(coalesce(f.m_pay_v, 0)) over (partition by v.vendor_code, date_trunc('month', cal.d) order by cal.d rows unbounded preceding) m_pay_v,
      sum(coalesce(f.y_pay_c, 0)) over (partition by v.vendor_code order by cal.d rows unbounded preceding) y_pay_c,
      sum(coalesce(f.y_pay_v, 0)) over (partition by v.vendor_code order by cal.d rows unbounded preceding) y_pay_v,
      coalesce(f.td_cn_c, 0) td_cn_c, coalesce(f.td_cn_v, 0) td_cn_v,
      sum(coalesce(f.m_cn_c, 0)) over (partition by v.vendor_code, date_trunc('month', cal.d) order by cal.d rows unbounded preceding) m_cn_c,
      sum(coalesce(f.m_cn_v, 0)) over (partition by v.vendor_code, date_trunc('month', cal.d) order by cal.d rows unbounded preceding) m_cn_v,
      sum(coalesce(f.y_cn_c, 0)) over (partition by v.vendor_code order by cal.d rows unbounded preceding) y_cn_c,
      sum(coalesce(f.y_cn_v, 0)) over (partition by v.vendor_code order by cal.d rows unbounded preceding) y_cn_v,
      coalesce(f.td_adj_c, 0) td_adj_c, coalesce(f.td_adj_v, 0) td_adj_v,
      sum(coalesce(f.m_adj_c, 0)) over (partition by v.vendor_code, date_trunc('month', cal.d) order by cal.d rows unbounded preceding) m_adj_c,
      sum(coalesce(f.m_adj_v, 0)) over (partition by v.vendor_code, date_trunc('month', cal.d) order by cal.d rows unbounded preceding) m_adj_v,
      sum(coalesce(f.y_adj_c, 0)) over (partition by v.vendor_code order by cal.d rows unbounded preceding) y_adj_c,
      sum(coalesce(f.y_adj_v, 0)) over (partition by v.vendor_code order by cal.d rows unbounded preceding) y_adj_v
    from vendors v cross join cal
    left join op o on o.vendor_code = v.vendor_code
    left join cl_day cd on cd.vendor_code = v.vendor_code and cd.d = cal.d
    left join fl_day f on f.vendor_code = v.vendor_code and f.d = cal.d
  ),
  lfa as (
    select lpad(trim(lifnr), 10, '0') as vendor_code, max(name1) as vendor_name, max(ort01) as vendor_city
      from V2RETAIL.BRONZE.LFA1 group by 1
  )
  select g.d, ltrim(g.vendor_code, '0'), l.vendor_name, l.vendor_city,
         g.op_c, g.op_v, g.cl_c, g.cl_v,
         g.td_bk_c, g.td_bk_v, g.m_bk_c, g.m_bk_v, g.y_bk_c, g.y_bk_v,
         g.td_pay_c, g.td_pay_v, g.m_pay_c, g.m_pay_v, g.y_pay_c, g.y_pay_v,
         g.td_cn_c, g.td_cn_v, g.m_cn_c, g.m_cn_v, g.y_cn_c, g.y_cn_v,
         g.td_adj_c, g.td_adj_v, g.m_adj_c, g.m_adj_v, g.y_adj_c, g.y_adj_v, iff(g.d = :asof, :ts, null)
    from grid g left join lfa l on l.vendor_code = g.vendor_code
   where g.op_c <> 0 or g.op_v <> 0 or g.cl_c <> 0 or g.cl_v <> 0
      or g.y_bk_c <> 0 or g.y_pay_c <> 0 or g.y_cn_c <> 0 or g.y_adj_c <> 0 or g.y_adj_v <> 0;
  select count(*) into :n_daily from V2RETAIL.GOLD.FIN_VND_BVP_DAILY;

  drop table if exists TMP_BVP_CLS;
  return 'FIN_VND_BVP as of ' || asof || ': daily ' || n_daily || ', detail ' || n_detail;
end;
$$;;

-- One view for V2Pulse (a report reads one dataset): KIND SUMMARY = a vendor-day of FIN_VND_BVP_DAILY (DATE = as of),
-- KIND DETAIL = a vendor line of FIN_VND_BVP_DETAIL (BVP_DATE = the day it is counted on). Each page filters on KIND.
drop view if exists V2RETAIL.PULSE.V_FIN_VND_BVP_DAILY;;
drop view if exists V2RETAIL.PULSE.V_FIN_VND_BVP_DETAIL;;
create or replace view V2RETAIL.PULSE.V_FIN_VND_BVP copy grants as
select 'SUMMARY' as KIND, AS_OF as BVP_DATE, VENDOR_CODE, VENDOR_NAME, VENDOR_CITY,
       null::varchar as CLASS, null::varchar as DOC_NO, null::varchar as FISCAL_YEAR, null::varchar as LINE_NO,
       null::varchar as DOC_TYPE, null::varchar as BILL_REF, null::date as BILL_DATE, null::date as POSTING_DATE,
       null::date as CLEARING_DATE, null::varchar as CLEARING_DOC, null::varchar as STATUS,
       OP_COUNT, OP_VAL, CL_COUNT, CL_VAL,
       TD_BK_COUNT, TD_BK_VAL, MTD_BK_COUNT, MTD_BK_VAL, YTD_BK_COUNT, YTD_BK_VAL,
       TD_PAY_COUNT, TD_PAY_VAL, MTD_PAY_COUNT, MTD_PAY_VAL, YTD_PAY_COUNT, YTD_PAY_VAL,
       TD_CN_COUNT, TD_CN_VAL, MTD_CN_COUNT, MTD_CN_VAL, YTD_CN_COUNT, YTD_CN_VAL,
       TD_ADJ_COUNT, TD_ADJ_VAL, MTD_ADJ_COUNT, MTD_ADJ_VAL, YTD_ADJ_COUNT, YTD_ADJ_VAL,
       null::number(18,0) as BOOKING_COUNT, null::number(18,2) as BOOKING_VAL, null::number(18,2) as PAYMENT_VAL,
       null::number(18,0) as CN_COUNT, null::number(18,2) as CN_VAL, null::number(18,0) as ADJ_COUNT,
       null::number(18,2) as ADJ_VAL, LAST_REFRESHED
  from V2RETAIL.GOLD.FIN_VND_BVP_DAILY
union all
select 'DETAIL', EVENT_DATE, VENDOR_CODE, VENDOR_NAME, VENDOR_CITY,
       CLASS, DOC_NO, FISCAL_YEAR, LINE_NO, DOC_TYPE, BILL_REF, BILL_DATE, POSTING_DATE, CLEARING_DATE, CLEARING_DOC, STATUS,
       null, null, null, null,
       null, null, null, null, null, null,
       null, null, null, null, null, null,
       null, null, null, null, null, null,
       null, null, null, null, null, null,
       BOOKING_COUNT, BOOKING_VAL, PAYMENT_VAL, iff(CLASS = 'CREDIT MEMO', 1, null), CN_VAL,
       iff(CLASS = 'ADJUSTMENT', 1, null), ADJ_VAL, LAST_REFRESHED
  from V2RETAIL.GOLD.FIN_VND_BVP_DETAIL;;
grant select on view V2RETAIL.PULSE.V_FIN_VND_BVP to role PULSE_SVC_ROLE;;

create or replace task V2RETAIL.GOLD.TASK_REFRESH_FIN_VND_BVP
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 15 8-22/2 * * * Asia/Kolkata'
  comment = 'Dhyanu: V2Pulse Vendor Wise Booking Vs Paid (GOLD.FIN_VND_BVP_DAILY / _DETAIL)'
as call V2RETAIL.GOLD.SP_REFRESH_FIN_VND_BVP();;
alter task V2RETAIL.GOLD.TASK_REFRESH_FIN_VND_BVP resume;;
