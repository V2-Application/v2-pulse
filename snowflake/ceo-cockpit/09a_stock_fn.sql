create or replace function V2RETAIL.PULSE.CEO_STOCK(ASOF date)
returns table (ST_CD varchar, GRP varchar, SLOC varchar, ART varchar, QTY float, VAL float)
comment = 'CEO Cockpit stock basis (= CEO Command Centre net inventory / MR-ST-MJ-TTL-SCM stock report): APP + GM stock from BRONZE.DAY_WISE_ST_VAR_STOCK (user choice 2026-11-12). Stores all SLocs; RDCs DH24/DW01/DK04 without SLoc 0044 and minus the WM interim area V04 of DH24 / DW01 (tag V2R_V04, returned as negative rows with SLOC = ''V04''; DK04 has no WM data, as in the Command Centre); hubs except DB01; other plants left out.'
as
$$
with sm as (select upper(trim(st_cd)) st_cd, max(trim(st_typ)) st_typ from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
d as (select d.ST_CD st_cd, d.KPI kpi, d.SRC src, ltrim(d.ARTICLE_NUMBER::varchar, '0') art, d.STOCK_Q q, d.STOCK_V v,
             case when d.ST_CD in ('DH24', 'DW01', 'DK04') then 'DC' when sm.st_typ = 'STORE' then 'STORES'
                  when sm.st_typ = 'HUB' and d.ST_CD <> 'DB01' then 'HUBS' end grp
      from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK d left join sm on sm.st_cd = d.ST_CD
      where d.DT = ASOF and d.SEG in ('APP', 'GM'))
select st_cd, grp, kpi, art, q::float, v::float from d
where src = 'ET_STOCK_DATA' and grp is not null and not (grp = 'DC' and kpi = '0044')
union all
select st_cd, 'DC', 'V04', art, (-q)::float, (-v)::float from d
where kpi = 'V2R_V04' and st_cd in ('DH24', 'DW01')
$$
