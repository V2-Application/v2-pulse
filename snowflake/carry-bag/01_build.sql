create or replace procedure V2RETAIL.SILVER.SP_CARRY_BAG_CONS_BUILD()
returns varchar
language sql
execute as caller
as
$$
-- Carry Bag Consumption (V2Pulse): every SAP carry-bag consumption line since 1-Apr-2025.
-- Source: BRONZE.MATDOC (S/4 material documents). A carry-bag consumption is a 201 goods issue whose header
-- text (BKTXT) is CARRY-BAG-CON, written by the finance-portal pipeline (user POWERBI), the Axapta SALE_POST
-- job or by hand. 202 reversals of those documents are netted (negative qty and value).
-- Qty and value are exact per article line (DMBTR); the business date is BUDAT (= the date in XBLNR).
declare n integer default 0;
begin
  create table if not exists V2RETAIL.SILVER.CARRY_BAG_CONS_LINE (
    MBLNR varchar, MJAHR varchar, ZEILE varchar, BWART varchar, BUS_DATE date, STORE_CODE varchar, LGORT varchar,
    MATNR varchar, ART_DESC varchar, BAG_TYPE varchar, QTY number(18,3), VAL number(18,2),
    USNAM varchar, POSTED_BY varchar, ENTRY_DATE date, BUILT_AT timestamp_ltz);

  insert overwrite into V2RETAIL.SILVER.CARRY_BAG_CONS_LINE
  with base as (
    select MBLNR, MJAHR, ZEILE, BWART, WERKS, LGORT, MATNR, MENGE, DMBTR, BUDAT, CPUDT, USNAM
    from V2RETAIL.BRONZE.MATDOC
    where RECORD_TYPE = 'MDOC' and BWART in ('201', '202') and BUDAT >= '20250401'
      and upper(BKTXT) like '%CARRY%BAG%'
  ), rev as (       -- reversals of carry-bag documents whose own header text was not copied
    select m.MBLNR, m.MJAHR, m.ZEILE, m.BWART, m.WERKS, m.LGORT, m.MATNR, m.MENGE, m.DMBTR, m.BUDAT, m.CPUDT, m.USNAM
    from V2RETAIL.BRONZE.MATDOC m
    where m.RECORD_TYPE = 'MDOC' and m.BWART = '202' and m.BUDAT >= '20250401'
      and m.SMBLN in (select MBLNR from base where BWART = '201')
      and not exists (select 1 from base b where b.MBLNR = m.MBLNR and b.MJAHR = m.MJAHR and b.ZEILE = m.ZEILE)
  ), l as (
    select * from base union all select * from rev
  ), mk as (
    select MATNR, max(MAKTX) MAKTX from V2RETAIL.BRONZE.MAKT
    where MATNR in (select distinct MATNR from l) group by MATNR
  )
  select l.MBLNR, l.MJAHR, l.ZEILE, l.BWART, to_date(l.BUDAT, 'YYYYMMDD'), upper(trim(l.WERKS)), l.LGORT,
         l.MATNR, coalesce(mk.MAKTX, l.MATNR),
         case when upper(mk.MAKTX) like '%NONWOVEN%' or upper(mk.MAKTX) like '%NON WOVEN%' or upper(mk.MAKTX) like '%NON-WOVEN%' then 'Non-woven bag'
              when upper(mk.MAKTX) like '%PAPER%' or upper(mk.MAKTX) like '%V2PRNT%' or upper(mk.MAKTX) like '%V2TWST%' then 'Paper bag'
              else 'Other' end,
         iff(l.BWART = '202', -1, 1) * l.MENGE, iff(l.BWART = '202', -1, 1) * l.DMBTR,
         l.USNAM,
         case l.USNAM when 'POWERBI' then 'Finance portal (automatic)' when 'SALE_POST' then 'Axapta sale post'
              else 'Manual (' || coalesce(l.USNAM, '?') || ')' end,
         try_to_date(l.CPUDT, 'YYYYMMDD'), current_timestamp()
  from l left join mk on mk.MATNR = l.MATNR;

  -- Bags issued at the till (Axapta POS), kept as history. PULSE.AX_SAP_CBAG_GAP (built daily by PULSE.SP_AX_SAP_GAP_BUILD,
  -- another author) holds only a rolling 90 days, so each run replaces its window here and keeps older days.
  -- Only carry-bag categories: that table's 'PAID BAG' bucket also catches stationery, toys and bottles (MAJCAT ST_/SI_/HH_...).
  create table if not exists V2RETAIL.SILVER.CARRY_BAG_AX_DAY (
    BUS_DATE date, STORE_CODE varchar, MATNR varchar, ART_DESC varchar, MAJCAT varchar,
    AX_QTY number(18,3), SAP_SALE_QTY number(18,3), SRC_BUILT_AT timestamp_ntz, COPIED_AT timestamp_ltz);
  let lo date := (select min(TRANSDATE) from V2RETAIL.PULSE.AX_SAP_CBAG_GAP);
  let src_rows integer := (select count(*) from V2RETAIL.PULSE.AX_SAP_CBAG_GAP);
  if (lo is not null and src_rows > 1000) then
    delete from V2RETAIL.SILVER.CARRY_BAG_AX_DAY where BUS_DATE >= :lo;
    insert into V2RETAIL.SILVER.CARRY_BAG_AX_DAY
    select TRANSDATE, upper(trim(STORE)), ltrim(ARTICLE, '0'), max(ART_DESC), max(MAJCAT),
           sum(AX_QTY), sum(SAP_SALE_QTY), max(BUILT_AT), current_timestamp()
    from V2RETAIL.PULSE.AX_SAP_CBAG_GAP
    where MAJCAT like 'CO_%BAG%'
    group by 1, 2, 3;
  end if;

  -- Store x day x article: SAP consumption (MATDOC) beside bags issued at the till (Axapta). Till data exists from the first
  -- copied day (AX_FROM); before it the gap columns are null, not zero.
  create table if not exists V2RETAIL.SILVER.CARRY_BAG_CONS_DAY (
    BUS_DATE date, STORE_CODE varchar, MATNR varchar, ART_DESC varchar, BAG_TYPE varchar,
    SAP_QTY number(18,3), SAP_VAL number(18,2), SAP_LINES integer, DOCS varchar, POSTED_BY varchar, SLOCS varchar,
    AX_COVERED boolean, AX_QTY number(18,3), SAP_SALE_QTY number(18,3), BUILT_AT timestamp_ltz);
  insert overwrite into V2RETAIL.SILVER.CARRY_BAG_CONS_DAY
  with s as (
    select BUS_DATE, STORE_CODE, ltrim(MATNR, '0') MATNR, max(ART_DESC) ART_DESC, sum(QTY) QTY, sum(VAL) VAL, count(*) LINES,
           listagg(distinct MBLNR, ', ') within group (order by MBLNR) DOCS,
           listagg(distinct POSTED_BY, ', ') POSTED_BY, listagg(distinct LGORT, ', ') SLOCS
    from V2RETAIL.SILVER.CARRY_BAG_CONS_LINE group by 1, 2, 3
  ), a as (
    select * from V2RETAIL.SILVER.CARRY_BAG_AX_DAY
  ), c as (
    select min(BUS_DATE) AX_FROM from V2RETAIL.SILVER.CARRY_BAG_AX_DAY
  ), j as (
    select coalesce(s.BUS_DATE, a.BUS_DATE) D, coalesce(s.STORE_CODE, a.STORE_CODE) ST, coalesce(s.MATNR, a.MATNR) ART,
           coalesce(s.ART_DESC, a.ART_DESC) DESCR, s.QTY, s.VAL, s.LINES, s.DOCS, s.POSTED_BY, s.SLOCS, a.AX_QTY, a.SAP_SALE_QTY
    from s full outer join a on a.BUS_DATE = s.BUS_DATE and a.STORE_CODE = s.STORE_CODE and a.MATNR = s.MATNR
  )
  select j.D, j.ST, j.ART, j.DESCR,
         case when upper(j.DESCR) like '%NONWOVEN%' or upper(j.DESCR) like '%NON WOVEN%' or upper(j.DESCR) like '%NON-WOVEN%' then 'Non-woven bag'
              when upper(j.DESCR) like '%PAPER%' or upper(j.DESCR) like '%V2PRNT%' or upper(j.DESCR) like '%V2TWST%' then 'Paper bag'
              when upper(j.DESCR) like '%FABRIC%' then 'Fabric bag (paid)'
              else 'Other' end,
         j.QTY, j.VAL, j.LINES, j.DOCS, j.POSTED_BY, j.SLOCS,
         coalesce(j.D >= c.AX_FROM, false), j.AX_QTY, j.SAP_SALE_QTY, current_timestamp()
  from j cross join c;

  select count(*) into :n from V2RETAIL.SILVER.CARRY_BAG_CONS_DAY;
  return 'CARRY_BAG_CONS_DAY rows: ' || n || ' (AX source rows ' || src_rows || ', from ' || coalesce(lo::varchar, 'none') || ')';
end;
$$
