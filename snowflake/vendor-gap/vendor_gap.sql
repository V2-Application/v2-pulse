-- Vendor gap (V2Pulse Gap Reports > Vendor): vendor x major category scorecard and PR vs vendor orders.
-- Sources: BRONZE.EKKO/EKPO/EKET/EKBE (merchandise POs ZMNB + ZMNT), ZMC_MASTER (hierarchy), LFA1 (names),
-- ZVEND_CAPACITY (monthly production capacity), GOLD.PRPO_OTB (PR by major category x delivery month).
-- Run: runsql.py vendor_gap.sql  (creates the config, the build procedure, the PULSE views and the daily task).

create table if not exists V2RETAIL.SILVER.VND_GAP_CONFIG (
  ID number default 1,
  TOP_CUM_SHARE   number(5,2) default 0.80,   -- Pareto: vendors making the first 80% of a category's value are "top"
  DEPEND_SHARE    number(5,2) default 0.50,   -- one vendor holding >= 50% of a category's value = dependency
  FILL_MIN        number(5,2) default 0.85,   -- GRC / PO qty on lines already due
  OTD_MIN         number(5,2) default 0.70,   -- qty received by delivery date + grace / qty due
  OTD_GRACE_DAYS  number      default 7,
  MIN_DUE_QTY     number      default 500,    -- ignore fill / OTD tests below this due qty
  CAP_UTIL_MAX    number(5,2) default 1.00,   -- open load in a month above monthly capacity
  COST_IDX_MAX    number(5,2) default 1.15,   -- cost / pc above the category average by 15%
  COST_MIN_QTY    number      default 1000,
  FRAG_MIN_POS    number      default 6,      -- many small POs: at least 6 POs ...
  FRAG_MAX_AVG_Q  number      default 300,    -- ... averaging under 300 pcs
  NEW_DAYS        number      default 90,     -- first ever PO in the category within 90 days
  NEW_MIN_VAL     number      default 1000000,-- ... worth Rs 10 lakh or more
  DORMANT_DAYS    number      default 90,     -- top vendor with no PO in the category for 90 days
  OVERDUE_DAYS    number      default 30,     -- open qty more than 30 days past delivery date
  OVERDUE_SHARE   number(5,2) default 0.20,   -- ... and that is 20%+ of the vendor's open qty
  PR_OPEN_SHARE   number(5,2) default 0.20,   -- PR still not ordered (current + next 2 months)
  PR_OVER_SHARE   number(5,2) default 1.10    -- vendors scheduled above 110% of PR
);
insert into V2RETAIL.SILVER.VND_GAP_CONFIG (ID) select 1 where not exists (select 1 from V2RETAIL.SILVER.VND_GAP_CONFIG);

create or replace procedure V2RETAIL.SILVER.SP_VND_GAP_BUILD()
returns varchar
language sql
execute as owner
as
$$
begin
  -- 1. Anchor date and the period bridge (rolling windows + Apr-Mar FY, FY quarter and month).
  create or replace table V2RETAIL.SILVER.VND_GAP_PERIOD as
  with a as (
    select convert_timezone('Asia/Kolkata', current_timestamp())::date AS_OF
  ), b as (
    select AS_OF,
           iff(month(AS_OF) >= 4, date_from_parts(year(AS_OF), 4, 1), date_from_parts(year(AS_OF) - 1, 4, 1)) FY_START
    from a
  ), c as (
    select AS_OF, FY_START, dateadd(month, 3 * floor(datediff(month, FY_START, AS_OF) / 3), FY_START) Q_START,
           date_trunc(month, AS_OF) M_START
    from b
  )
  , x as (
    select 1 PERIOD_SORT, 'L12M' PERIOD_CODE, 'Last 12 months' PERIOD_NAME, dateadd(day, 1, dateadd(month, -12, AS_OF)) P_START, AS_OF P_END, AS_OF from c
    union all select 2, 'L6M', 'Last 6 months', dateadd(day, 1, dateadd(month, -6, AS_OF)), AS_OF, AS_OF from c
    union all select 3, 'L3M', 'Last 3 months', dateadd(day, 1, dateadd(month, -3, AS_OF)), AS_OF, AS_OF from c
    union all select 4, 'FYTD', 'This FY to date', FY_START, AS_OF, AS_OF from c
    union all select 5, 'LFY', 'Last FY', dateadd(year, -1, FY_START), dateadd(day, -1, FY_START), AS_OF from c
    union all select 6, 'TQ', 'This quarter', Q_START, AS_OF, AS_OF from c
    union all select 7, 'LQ', 'Last quarter', dateadd(month, -3, Q_START), dateadd(day, -1, Q_START), AS_OF from c
    union all select 8, 'TM', 'This month', M_START, AS_OF, AS_OF from c
    union all select 9, 'LM', 'Last month', dateadd(month, -1, M_START), dateadd(day, -1, M_START), AS_OF from c
  )
  select x.*, to_char(P_START, 'DD-Mon-YY') || ' to ' || to_char(P_END, 'DD-Mon-YY') PERIOD_RANGE,
         datediff(month, date_trunc(month, P_START), date_trunc(month, P_END)) + 1 N_MONTHS
  from x;

  -- 2. Merchandise PO lines since Apr of the previous FY (+ one more year for "first PO in category").
  --    Dates: BEDAT is YYYYMMDD; EKET.EINDT and EKBE.BUDAT mix YYYYMMDD and ISO, so parse by shape (try_to_date on a
  --    bare 8-digit string would read it as epoch seconds).
  create or replace table V2RETAIL.SILVER.VND_GAP_PO_LINE as
  with prm as (select any_value(AS_OF) AS_OF, dateadd(year, -2, min(iff(PERIOD_CODE = 'LFY', P_START, null))) HIST_START
              from V2RETAIL.SILVER.VND_GAP_PERIOD),
  cfg as (select * from V2RETAIL.SILVER.VND_GAP_CONFIG where ID = 1),
  k as (
    select EBELN, ltrim(LIFNR, '0') VND, BSART, try_to_date(BEDAT, 'YYYYMMDD') DOC_DT
    from V2RETAIL.BRONZE.EKKO, prm
    where BSART in ('ZMNB', 'ZMNT') and coalesce(LOEKZ, '') = '' and BEDAT >= to_char(prm.HIST_START, 'YYYYMMDD')
  ),
  p as (
    select p.EBELN, ltrim(p.EBELP, '0') EBELP, p.WERKS, p.MATKL, p.MEINS,
           try_to_decimal(p.MENGE, 18, 3) QTY, try_to_decimal(p.NETWR, 18, 2) VAL, iff(p.ELIKZ = 'X', 1, 0) CLOSED_F
    from V2RETAIL.BRONZE.EKPO p join k on k.EBELN = p.EBELN
    where coalesce(p.LOEKZ, '') = ''
  ),
  s as (
    select e.EBELN, ltrim(e.EBELP, '0') EBELP,
           min(iff(e.EINDT like '____-__-__%', try_to_date(left(e.EINDT, 10), 'YYYY-MM-DD'), try_to_date(left(e.EINDT, 8), 'YYYYMMDD'))) DEL_DT
    from V2RETAIL.BRONZE.EKET e join k on k.EBELN = e.EBELN
    group by 1, 2
  ),
  g0 as (
    select b.EBELN, ltrim(b.EBELP, '0') EBELP, b.BWART,
           iff(b.SHKZG = 'H', -1, 1) * try_to_decimal(b.MENGE, 18, 3) Q,
           iff(b.SHKZG = 'H', -1, 1) * try_to_decimal(b.DMBTR, 18, 2) V,
           iff(b.BUDAT like '____-__-__%', try_to_date(left(b.BUDAT, 10), 'YYYY-MM-DD'), try_to_date(left(b.BUDAT, 8), 'YYYYMMDD')) GR_DT
    from V2RETAIL.BRONZE.EKBE b join k on k.EBELN = b.EBELN
    where b.VGABE = '1'
  ),
  g1 as (
    select g0.*, iff(g0.GR_DT <= dateadd(day, cfg.OTD_GRACE_DAYS, s.DEL_DT), g0.Q, 0) ONTIME_Q
    from g0 cross join cfg left join s on s.EBELN = g0.EBELN and s.EBELP = g0.EBELP
  ),
  g as (
    select EBELN, EBELP, sum(Q) GRC_QTY, sum(V) GRC_VAL,
           min(iff(BWART = '101', GR_DT, null)) FIRST_GRC_DT, max(GR_DT) LAST_GRC_DT, sum(ONTIME_Q) GRC_ONTIME_QTY
    from g1
    group by 1, 2
  ),
  z as (select MATKL, SEG, DIVISION, SUB_DIVISION, MAJ_CAT from V2RETAIL.BRONZE.ZMC_MASTER)
  select k.EBELN, p.EBELP, k.VND, k.BSART, k.DOC_DT, p.WERKS,
         case when p.WERKS = 'DH24' then 'DH24 - FRK RDC'
              when p.WERKS = 'DW01' then 'DW01 - KOL DC'
              when p.WERKS in ('DK04', 'DH26') or p.WERKS like 'D%' then 'Other DC'
              else 'Direct to store / HO' end PLANT_GRP,
         p.MATKL, coalesce(z.SEG, '(no MC)') SEG, coalesce(z.DIVISION, '(no MC)') as DIV,
         coalesce(z.SUB_DIVISION, '(no MC)') SUB_DIV, coalesce(z.MAJ_CAT, '(no MC) ' || p.MATKL) MAJ_CAT,
         p.MEINS, iff(p.MEINS = 'EA', 1, 0) EA_F, p.QTY, p.VAL, p.CLOSED_F, s.DEL_DT,
         coalesce(g.GRC_QTY, 0) GRC_QTY, coalesce(g.GRC_VAL, 0) GRC_VAL, g.FIRST_GRC_DT, g.LAST_GRC_DT,
         coalesce(g.GRC_ONTIME_QTY, 0) GRC_ONTIME_QTY,
         iff(p.CLOSED_F = 1, 0, greatest(p.QTY - coalesce(g.GRC_QTY, 0), 0)) OPEN_QTY,
         iff(s.DEL_DT <= prm.AS_OF, 1, 0) DUE_F
  from p join k on k.EBELN = p.EBELN
  left join s on s.EBELN = p.EBELN and s.EBELP = p.EBELP
  left join g on g.EBELN = p.EBELN and g.EBELP = p.EBELP
  left join z on z.MATKL = p.MATKL
  cross join prm
  where coalesce(p.QTY, 0) > 0;

  -- 3. Vendor master: name/city (LFA1) + capacity (SAP ZVEND_CAPACITY, pieces per month).
  create or replace table V2RETAIL.SILVER.VND_GAP_VENDOR as
  with l as (
    select ltrim(LIFNR, '0') VND, NAME1, ORT01 from V2RETAIL.BRONZE.LFA1
    qualify row_number() over (partition by ltrim(LIFNR, '0') order by NAME1 nulls last) = 1
  ),
  c as (
    select ltrim(LIFNR, '0') VND, NAME1, ORT01, upper(nullif(trim(VEND_TYPE), '')) VEND_TYPE,
           try_to_decimal(MONTH_PRD_CAP, 18, 0) CAP, try_to_decimal(TTL_TOVR_V2_Q, 18, 0) V2_Q, nullif(trim(MOQ), '') MOQ
    from V2RETAIL.BRONZE.ZVEND_CAPACITY
    qualify row_number() over (partition by ltrim(LIFNR, '0') order by ERDAT desc nulls last) = 1
  ),
  v as (select distinct VND from V2RETAIL.SILVER.VND_GAP_PO_LINE)
  select v.VND, coalesce(l.NAME1, c.NAME1, v.VND) VND_NM, coalesce(l.ORT01, c.ORT01) VND_CITY, c.VEND_TYPE,
         iff(c.CAP > 0, c.CAP, null) CAP_MONTH, iff(c.V2_Q > 0, c.V2_Q, null) CAP_V2, c.MOQ,
         case when c.VND is null then 'Not on file'
              when coalesce(c.CAP, 0) <= 0 then 'No capacity entered'
              when c.V2_Q > c.CAP then 'Check: V2 qty above capacity'
              else 'On file' end CAP_STATUS
  from v left join l on l.VND = v.VND left join c on c.VND = v.VND;

  -- 4. Vendor production load by delivery month (pieces, all categories and plants).
  create or replace table V2RETAIL.SILVER.VND_GAP_LOAD as
  select VND, date_trunc(month, DEL_DT) DEL_MONTH, sum(QTY) SCHED_QTY, sum(OPEN_QTY) OPEN_QTY
  from V2RETAIL.SILVER.VND_GAP_PO_LINE
  where EA_F = 1 and DEL_DT is not null
  group by 1, 2;

  -- 5. Vendor x major category x period x plant group (+ 'All plants'), with ranks, capacity and gap flags.
  create or replace table V2RETAIL.SILVER.VND_GAP_VND_MJ as
  with per as (select * from V2RETAIL.SILVER.VND_GAP_PERIOD),
  cfg as (select * from V2RETAIL.SILVER.VND_GAP_CONFIG where ID = 1),
  anc as (select any_value(AS_OF) AS_OF from per),
  hist as (   -- whole history: first / last PO of the vendor in the category
    select VND, MAJ_CAT, min(DOC_DT) FIRST_PO_MJ, max(DOC_DT) LAST_PO_MJ
    from V2RETAIL.SILVER.VND_GAP_PO_LINE group by 1, 2
  ),
  mjh as (    -- last PO in the category from any vendor (a seasonal category with no recent PO is not 'dormant')
    select MAJ_CAT, max(DOC_DT) MJ_LAST_PO from V2RETAIL.SILVER.VND_GAP_PO_LINE group by 1
  ),
  base as (
    select per.PERIOD_CODE, l.VND, l.SEG, l.DIV, l.SUB_DIV, l.MAJ_CAT, l.PLANT_GRP, l.WERKS, l.EBELN,
           l.DOC_DT, l.QTY, l.VAL, l.EA_F, l.DUE_F, l.GRC_QTY, l.GRC_VAL, l.GRC_ONTIME_QTY, l.OPEN_QTY, l.DEL_DT,
           l.FIRST_GRC_DT, dateadd(day, -cfg.OVERDUE_DAYS, per.AS_OF) OVERDUE_CUT
    from V2RETAIL.SILVER.VND_GAP_PO_LINE l
    join per on l.DOC_DT between per.P_START and per.P_END
    cross join cfg
  ),
  agg as (
    select PERIOD_CODE, VND, SEG, DIV, SUB_DIV, MAJ_CAT, coalesce(PLANT_GRP, 'All plants') PLANT_GRP,
           listagg(distinct WERKS, ', ') within group (order by WERKS) PLANTS,
           count(distinct EBELN) PO_CNT, count(*) PO_LINES,
           count(distinct date_trunc(month, DOC_DT)) MONTHS_ORDERED,
           min(DOC_DT) FIRST_PO_DT, max(DOC_DT) LAST_PO_DT,
           sum(QTY) PO_QTY, sum(VAL) PO_VAL, sum(iff(EA_F = 1, QTY, 0)) PO_QTY_EA, sum(iff(EA_F = 1, VAL, 0)) PO_VAL_EA,
           sum(GRC_QTY) GRC_QTY, sum(GRC_VAL) GRC_VAL,
           sum(iff(DUE_F = 1, QTY, 0)) DUE_QTY,
           sum(iff(DUE_F = 1, least(GRC_QTY, QTY), 0)) DUE_GRC_QTY,
           sum(iff(DUE_F = 1, least(GRC_ONTIME_QTY, QTY), 0)) DUE_ONTIME_QTY,
           sum(OPEN_QTY) OPEN_QTY, sum(VAL * OPEN_QTY / nullif(QTY, 0)) OPEN_VAL,
           sum(iff(DEL_DT < OVERDUE_CUT, OPEN_QTY, 0)) OVERDUE_QTY,
           avg(iff(FIRST_GRC_DT is not null, datediff(day, DOC_DT, FIRST_GRC_DT), null)) LEAD_DAYS
    from base
    group by grouping sets ((PERIOD_CODE, VND, SEG, DIV, SUB_DIV, MAJ_CAT, PLANT_GRP), (PERIOD_CODE, VND, SEG, DIV, SUB_DIV, MAJ_CAT))
  ),
  ranked as (
    select a.*,
           sum(PO_VAL) over (partition by PERIOD_CODE, PLANT_GRP, MAJ_CAT) MJ_VAL,
           count(*) over (partition by PERIOD_CODE, PLANT_GRP, MAJ_CAT) MJ_VND_CNT,
           sum(PO_VAL_EA) over (partition by PERIOD_CODE, PLANT_GRP, MAJ_CAT)
             / nullif(sum(PO_QTY_EA) over (partition by PERIOD_CODE, PLANT_GRP, MAJ_CAT), 0) MJ_COST_PC,
           row_number() over (partition by PERIOD_CODE, PLANT_GRP, MAJ_CAT order by PO_VAL desc, VND) MJ_RANK,
           sum(PO_VAL) over (partition by PERIOD_CODE, PLANT_GRP, MAJ_CAT order by PO_VAL desc, VND
                             rows between unbounded preceding and current row) MJ_CUM_VAL,
           sum(PO_VAL) over (partition by PERIOD_CODE, PLANT_GRP, VND) VND_TTL_VAL,
           count(*) over (partition by PERIOD_CODE, PLANT_GRP, VND) VND_MJ_CNT,
           row_number() over (partition by PERIOD_CODE, PLANT_GRP order by PO_VAL desc, VND, MAJ_CAT) ROW_RANK_ALL
    from agg a
  ),
  vload as (  -- vendor load in each period's delivery months, and the forward (current + next 2 months) peak
    select per.PERIOD_CODE, d.VND, avg(d.SCHED_QTY) AVG_MONTH_LOAD, max(d.SCHED_QTY) PEAK_MONTH_LOAD
    from V2RETAIL.SILVER.VND_GAP_LOAD d
    join per on d.DEL_MONTH between date_trunc(month, per.P_START) and date_trunc(month, per.P_END)
    group by 1, 2
  ),
  fwd as (
    select VND, max(LOAD_Q) FWD_PEAK_QTY, max_by(DEL_MONTH, LOAD_Q) FWD_PEAK_MONTH
    from (
      select d.VND, greatest(d.DEL_MONTH, date_trunc(month, anc.AS_OF)) DEL_MONTH, sum(d.OPEN_QTY) LOAD_Q
      from V2RETAIL.SILVER.VND_GAP_LOAD d, anc
      where d.DEL_MONTH <= dateadd(month, 2, date_trunc(month, anc.AS_OF))   -- backlog lands in the current month
      group by 1, 2
    )
    group by 1
  )
  select r.PERIOD_CODE, per.PERIOD_NAME, per.PERIOD_RANGE, per.PERIOD_SORT, per.AS_OF,
         r.PLANT_GRP, r.PLANTS, r.SEG, r.DIV, r.SUB_DIV, r.MAJ_CAT,
         r.VND, v.VND_NM, v.VND_CITY, v.VEND_TYPE,
         r.PO_CNT, r.PO_LINES, r.MONTHS_ORDERED, r.FIRST_PO_DT, r.LAST_PO_DT,
         r.PO_QTY, r.PO_VAL, r.PO_VAL / nullif(r.PO_CNT, 0) AVG_PO_VAL, r.PO_QTY / nullif(r.PO_CNT, 0) AVG_PO_QTY,
         r.PO_CNT / nullif(per.N_MONTHS, 0) POS_PER_MONTH,
         r.GRC_QTY, r.GRC_VAL, r.DUE_QTY, r.DUE_GRC_QTY,
         r.DUE_GRC_QTY / nullif(r.DUE_QTY, 0) FILL_RATE, r.DUE_ONTIME_QTY / nullif(r.DUE_QTY, 0) OTD_RATE,
         r.OPEN_QTY, r.OPEN_VAL, r.OVERDUE_QTY, r.LEAD_DAYS,
         r.PO_VAL_EA / nullif(r.PO_QTY_EA, 0) COST_PC, r.MJ_COST_PC,
         (r.PO_VAL_EA / nullif(r.PO_QTY_EA, 0)) / nullif(r.MJ_COST_PC, 0) COST_IDX,
         r.MJ_VAL, r.MJ_VND_CNT, r.MJ_RANK, r.PO_VAL / nullif(r.MJ_VAL, 0) MJ_SHARE,
         r.MJ_CUM_VAL / nullif(r.MJ_VAL, 0) MJ_CUM_SHARE, r.VND_TTL_VAL, r.VND_MJ_CNT,
         h.FIRST_PO_MJ, h.LAST_PO_MJ, datediff(day, h.LAST_PO_MJ, per.AS_OF) DAYS_SINCE_LAST_PO,
         v.CAP_MONTH, v.CAP_V2, v.MOQ, v.CAP_STATUS,
         vl.AVG_MONTH_LOAD, vl.PEAK_MONTH_LOAD, vl.PEAK_MONTH_LOAD / nullif(v.CAP_MONTH, 0) PEAK_UTIL,
         f.FWD_PEAK_QTY, to_char(f.FWD_PEAK_MONTH, 'Mon-YY') FWD_PEAK_MONTH, f.FWD_PEAK_QTY / nullif(v.CAP_MONTH, 0) FWD_UTIL,
         -- gap flags (thresholds in SILVER.VND_GAP_CONFIG)
         iff(r.MJ_CUM_VAL - r.PO_VAL < c.TOP_CUM_SHARE * r.MJ_VAL, 1, 0) TOP_F,
         iff(r.MJ_RANK = 1 and r.PO_VAL >= c.DEPEND_SHARE * r.MJ_VAL, 1, 0) DEPEND_F,
         -- capacity tests only for merchandise made to order (APP / GM); NT fixtures and consumables have no capacity master
         iff(r.SEG in ('APP', 'GM') and greatest(coalesce(f.FWD_PEAK_QTY, 0), coalesce(vl.PEAK_MONTH_LOAD, 0)) > c.CAP_UTIL_MAX * v.CAP_MONTH, 1, 0) OVERCAP_F,
         iff(r.SEG in ('APP', 'GM') and v.CAP_STATUS <> 'On file' and r.MJ_CUM_VAL - r.PO_VAL < c.TOP_CUM_SHARE * r.MJ_VAL, 1, 0) NOCAP_F,
         iff(r.DUE_QTY >= c.MIN_DUE_QTY and r.DUE_GRC_QTY < c.FILL_MIN * r.DUE_QTY, 1, 0) LOWFILL_F,
         iff(r.DUE_QTY >= c.MIN_DUE_QTY and r.DUE_ONTIME_QTY < c.OTD_MIN * r.DUE_QTY, 1, 0) LATE_F,
         iff(r.OVERDUE_QTY > 0 and r.OVERDUE_QTY >= c.OVERDUE_SHARE * r.OPEN_QTY, 1, 0) OVERDUE_F,
         iff(r.PO_QTY_EA >= c.COST_MIN_QTY and r.MJ_VND_CNT >= 3
             and r.PO_VAL_EA / nullif(r.PO_QTY_EA, 0) > c.COST_IDX_MAX * r.MJ_COST_PC, 1, 0) COST_F,
         iff(r.PO_CNT >= c.FRAG_MIN_POS and r.PO_QTY / r.PO_CNT < c.FRAG_MAX_AVG_Q, 1, 0) FRAG_F,
         iff(h.FIRST_PO_MJ >= dateadd(day, -c.NEW_DAYS, per.AS_OF) and r.PO_VAL >= c.NEW_MIN_VAL, 1, 0) NEW_F,
         iff(r.PERIOD_CODE in ('L12M', 'LFY') and r.MJ_RANK <= 5 and r.PO_VAL >= 0.10 * r.MJ_VAL   -- a top-5 vendor with 10%+ share
             and h.LAST_PO_MJ < dateadd(day, -c.DORMANT_DAYS, per.AS_OF)
             and mjh.MJ_LAST_PO >= dateadd(day, -c.DORMANT_DAYS, per.AS_OF), 1, 0) DORMANT_F,
         r.ROW_RANK_ALL
  from ranked r
  join per on per.PERIOD_CODE = r.PERIOD_CODE
  cross join cfg c
  left join V2RETAIL.SILVER.VND_GAP_VENDOR v on v.VND = r.VND
  left join hist h on h.VND = r.VND and h.MAJ_CAT = r.MAJ_CAT
  left join mjh on mjh.MAJ_CAT = r.MAJ_CAT
  left join vload vl on vl.PERIOD_CODE = r.PERIOD_CODE and vl.VND = r.VND
  left join fwd f on f.VND = r.VND;

  -- 6. PR vs vendor orders: major category x delivery month (current + 5), one PR row + one row per vendor.
  create or replace table V2RETAIL.SILVER.VND_GAP_PR as
  with cfg as (select * from V2RETAIL.SILVER.VND_GAP_CONFIG where ID = 1),
  pr as (
    select DIV, SUB_DIV, MAJ_CAT, MONTH_START, MONTH_LABEL, MONTH_IDX, BUDGET PR_QTY, PO PRPO_OPEN_PO, GRC PRPO_GRC,
           OTB_POS, OTB_NEG, LAST_REFRESHED
    from V2RETAIL.GOLD.PRPO_OTB where MONTH_IDX between 0 and 5
  ),
  po as (
    select MAJ_CAT, MONTH_START, VND, coalesce(PLANT_GRP, 'All plants') PLANT_GRP,
           count(distinct EBELN) PO_CNT, sum(QTY) SCHED_QTY, sum(OPEN_QTY) OPEN_QTY, sum(GRC_QTY) GRC_QTY, sum(VAL) PO_VAL
    from (select l.*, date_trunc(month, l.DEL_DT) MONTH_START from V2RETAIL.SILVER.VND_GAP_PO_LINE l where l.EA_F = 1)
    where MONTH_START in (select MONTH_START from pr)
    group by grouping sets ((MAJ_CAT, MONTH_START, VND, PLANT_GRP), (MAJ_CAT, MONTH_START, VND))
  ),
  pom as (
    select po.*, sum(SCHED_QTY) over (partition by MAJ_CAT, MONTH_START, PLANT_GRP) MJ_SCHED_QTY,
           count(*) over (partition by MAJ_CAT, MONTH_START, PLANT_GRP) MJ_VND_CNT,
           row_number() over (partition by MAJ_CAT, MONTH_START, PLANT_GRP order by SCHED_QTY desc, VND) MJ_RANK
    from po
  ),
  alls as (select MAJ_CAT, MONTH_START, MJ_SCHED_QTY, MJ_VND_CNT from pom where PLANT_GRP = 'All plants' and MJ_RANK = 1),
  ld as (select VND, DEL_MONTH, SCHED_QTY, OPEN_QTY from V2RETAIL.SILVER.VND_GAP_LOAD)
  select 'PR' ROW_KIND, pr.DIV, pr.SUB_DIV, pr.MAJ_CAT, pr.MONTH_START, pr.MONTH_LABEL, pr.MONTH_IDX,
         'All plants' PLANT_GRP, null VND, '(category PR)' VND_NM, null VND_CITY,
         pr.PR_QTY, pr.PRPO_GRC, pr.PRPO_OPEN_PO, pr.OTB_POS, pr.OTB_NEG,
         a.MJ_SCHED_QTY SCHED_QTY, null OPEN_QTY, null GRC_QTY, null PO_CNT, null PO_VAL,
         a.MJ_VND_CNT VND_CNT, null VND_SHARE_OF_MJ, a.MJ_SCHED_QTY / nullif(pr.PR_QTY, 0) SCHED_VS_PR,
         null VND_MONTH_LOAD, null CAP_MONTH, null CAP_STATUS, null MONTH_UTIL,
         iff(pr.MONTH_IDX <= 2 and pr.PR_QTY > 0 and pr.OTB_POS >= c.PR_OPEN_SHARE * pr.PR_QTY, 1, 0) PR_OPEN_F,
         iff(pr.OTB_NEG < 0, 1, 0) PR_OVER_F,
         iff(pr.MONTH_IDX <= 2 and pr.PR_QTY > 0 and coalesce(a.MJ_VND_CNT, 0) = 0, 1, 0) NO_VENDOR_F,
         0 CONC_F, 0 OVERCAP_F, 0 NOCAP_F, pr.LAST_REFRESHED
  from pr cross join cfg c
  left join alls a on a.MAJ_CAT = pr.MAJ_CAT and a.MONTH_START = pr.MONTH_START
  union all
  select 'PO', pr.DIV, pr.SUB_DIV, pr.MAJ_CAT, pr.MONTH_START, pr.MONTH_LABEL, pr.MONTH_IDX,
         m.PLANT_GRP, m.VND, v.VND_NM, v.VND_CITY,
         pr.PR_QTY, null, null, null, null,
         m.SCHED_QTY, m.OPEN_QTY, m.GRC_QTY, m.PO_CNT, m.PO_VAL,
         m.MJ_VND_CNT, m.SCHED_QTY / nullif(m.MJ_SCHED_QTY, 0), m.SCHED_QTY / nullif(pr.PR_QTY, 0),
         ld.SCHED_QTY, v.CAP_MONTH, v.CAP_STATUS, ld.SCHED_QTY / nullif(v.CAP_MONTH, 0),
         0, iff(pr.OTB_NEG < 0, 1, 0), 0,   -- same 'bought beyond PR' verdict as the category row / Negative OTB tab
         iff(m.MJ_VND_CNT >= 1 and m.SCHED_QTY >= c.DEPEND_SHARE * m.MJ_SCHED_QTY and m.MJ_RANK = 1, 1, 0),
         iff(ld.SCHED_QTY > c.CAP_UTIL_MAX * v.CAP_MONTH, 1, 0),
         iff(v.CAP_STATUS <> 'On file', 1, 0), pr.LAST_REFRESHED
  from pom m
  join pr on pr.MAJ_CAT = m.MAJ_CAT and pr.MONTH_START = m.MONTH_START
  cross join cfg c
  left join V2RETAIL.SILVER.VND_GAP_VENDOR v on v.VND = m.VND
  left join ld on ld.VND = m.VND and ld.DEL_MONTH = m.MONTH_START;

  create or replace table V2RETAIL.SILVER.VND_GAP_BUILD_LOG as
  select current_timestamp() BUILT_AT, (select count(*) from V2RETAIL.SILVER.VND_GAP_PO_LINE) PO_LINES,
         (select count(*) from V2RETAIL.SILVER.VND_GAP_VND_MJ) VND_MJ_ROWS, (select count(*) from V2RETAIL.SILVER.VND_GAP_PR) PR_ROWS;
  return 'ok';
end;
$$;
