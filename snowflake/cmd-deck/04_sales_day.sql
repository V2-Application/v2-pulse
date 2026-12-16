-- CMD Deck, Sales (stores) and Sales (category): one row per day x store x major category x article season, from the SAP billing
-- lines. Same line rules as SILVER.VW_FACT_SALES_STORE_DAY_NET_SRC (merchandise prefixes 1110-1313 + scrap 1710 / 1720, returns
-- negative), so a store-day here equals GOLD.MIS_STORE_DAY. Used instead of SILVER.HERO_SALE_DAILY because that one has no gross
-- margin for Apr-Jun 2025 and Oct 2025 - Jan 2026 (no GP growth possible) and no article season.
-- Division / sub-division / major category / season = the article's CURRENT master values, so renamed categories compare with themselves.
create transient table if not exists V2RETAIL.PULSE.CMD_SALES_DAY (
  D date not null, ST_CD varchar(10) not null, DIV varchar(20), SUB_DIV varchar(30), MAJ_CAT varchar(25), SSN varchar(10),
  SALE_V number(18, 2), GM_V number(18, 2), SALE_Q number(18, 3)
) cluster by (D);
grant select on table V2RETAIL.PULSE.CMD_SALES_DAY to role PULSE_SVC_ROLE;

-- FULL_BUILD = true: everything from 1-Apr-2025 (picks up article master changes); false: the last 45 days (late bills).
create or replace procedure V2RETAIL.PULSE.SP_CMD_SALES_DAY_BUILD(FULL_BUILD boolean)
returns varchar
language sql
execute as owner
as
$$
declare
  f date;
  n int;
begin
  f := iff(:FULL_BUILD, '2025-04-01'::date, dateadd(day, -45, current_date()));
  create or replace temporary table V2RETAIL.PULSE.CMD_SALES_DAY_STG as
  with pm as (select ltrim(ARTICLE_NUMBER, '0') a, max(DIVISION) dv, max(SUB_DIVISION) sd, max(MAJOR_CATEGORY_DESCRIPTION) mc, max(SSN) ssn
              from V2RETAIL.SILVER.VW_PRODUCT_MASTER group by 1),
  l as (select try_to_date(left(replace(nullif(trim(p.FKDAT_ANA), '00000000'), '-', ''), 8), 'YYYYMMDD') d, p.WERKS st, ltrim(p.MATNR, '0') a,
               iff(coalesce(p.SHKZG, '') = 'X', -1, 1) sg, abs(V2RETAIL.SILVER.SAP_NUM(p.NETWR)) nv, abs(V2RETAIL.SILVER.SAP_NUM(p.WAVWR)) wv,
               abs(V2RETAIL.SILVER.SAP_NUM(p.FKIMG)) q, try_to_number(left(ltrim(p.MATNR, '0'), 4)) pre
        from V2RETAIL.BRONZE.VBRP p
        where p.FKART_ANA = 'FP' and coalesce(p.SHKZG, '') in ('', 'X') and p.FKDAT_ANA is not null and p.FKDAT_ANA not in ('', '00000000')),
  g as (select d, st, a, sum(sg * nv) s, sum(sg * (nv - wv)) gm, sum(iff(pre in (1710, 1720), 0, sg * q)) q
        from l where d between :f and current_date() and (pre between 1110 and 1313 or pre in (1710, 1720)) group by 1, 2, 3)
  select g.d, g.st, coalesce(nullif(trim(pm.dv), ''), '(NONE)') dv, coalesce(nullif(trim(pm.sd), ''), '(NONE)') sd,
         coalesce(nullif(trim(pm.mc), ''), '(NONE)') mc, coalesce(nullif(nullif(trim(pm.ssn), ''), 'NA'), 'NONE') ssn, sum(g.s) s, sum(g.gm) gm, sum(g.q) q
  from g left join pm on pm.a = g.a group by 1, 2, 3, 4, 5, 6 order by 1;
  n := (select count(*) from V2RETAIL.PULSE.CMD_SALES_DAY_STG);
  if (n = 0) then
    return 'CMD sales day: no billing lines found, table left as it was';
  end if;
  begin transaction;
  delete from V2RETAIL.PULSE.CMD_SALES_DAY where D >= :f;
  insert into V2RETAIL.PULSE.CMD_SALES_DAY (D, ST_CD, DIV, SUB_DIV, MAJ_CAT, SSN, SALE_V, GM_V, SALE_Q)
    select d, st, dv, sd, mc, ssn, s, gm, q from V2RETAIL.PULSE.CMD_SALES_DAY_STG;
  commit;
  return 'CMD sales day from ' || f || ': ' || n || ' rows';
exception when other then
  rollback;
  raise;
end;
$$;

-- One row per store: zone, state, opening date, closed flag, this-year / last-year area (MIS RXL file areas, else the store master).
create or replace view V2RETAIL.PULSE.V_CMD_STORE comment='CMD Deck: one row per store with zone, state, opening date, closed flag and this-year / last-year area (MIS RXL file areas, else the store master; each falls back to the other when blank).' as
select a.STORE_CODE ST_CD, coalesce(a.STORE_NAME, a.STORE_CODE) STORE_NAME, coalesce(nullif(trim(a.ZONE_CODE), ''), 'UNMAPPED') ZONE,
  coalesce(nullif(trim(a.STATE), ''), 'UNMAPPED') STATE, a.OPENING_DATE, iff(coalesce(d.STORE_STATUS, '') = 'IN-ACT', 1, 0) CLOSED,
  coalesce(nullif(iff(la.STORE_CODE is not null, la.MIS_AREA_SQFT, a.AREA_SQFT), 0), la.LY_AREA_SQFT, 0) AREA_SQFT,
  coalesce(nullif(la.LY_AREA_SQFT, 0), iff(la.STORE_CODE is not null, la.MIS_AREA_SQFT, a.AREA_SQFT), 0) LY_AREA_SQFT
from V2RETAIL.GOLD.MIS_STORE_ATTR a
left join (select STORE_CODE, max(STORE_STATUS) STORE_STATUS from V2RETAIL.SILVER.DIM_STORE_MIS group by 1) d on d.STORE_CODE = a.STORE_CODE
left join V2RETAIL.PULSE.RHD_STORE_LY_AREA la on la.STORE_CODE = a.STORE_CODE;
grant select on view V2RETAIL.PULSE.V_CMD_STORE to role PULSE_SVC_ROLE;
