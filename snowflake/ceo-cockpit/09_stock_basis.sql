create or replace function V2RETAIL.PULSE.CEO_STOCK(ASOF date)
returns table (ST_CD varchar, GRP varchar, SLOC varchar, ART varchar, QTY float, VAL float)
comment = 'CEO Cockpit stock basis (= CEO Command Centre net inventory / MR-ST-MJ-TTL-SCM stock report, chosen by the user 2026-11-12): APP + GM SAP stock (ET_STOCK); stores all SLocs; RDCs DH24/DW01/DK04 without SLoc 0044 and minus the WM interim area V04 (latest LQUA history snapshot of the day, valued at the RDC 0001 article rate, returned as negative rows with SLOC = ''V04''); hubs except DB01; other plants left out.'
as
$$
with sm as (select upper(trim(st_cd)) st_cd, max(trim(st_typ)) st_typ from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
e as (select e.st_cd, e.sloc, ltrim(e.matnr, '0') art, e.stk_qty q, e.stk_val v,
             case when e.st_cd in ('DH24', 'DW01', 'DK04') then 'DC' when sm.st_typ = 'STORE' then 'STORES'
                  when sm.st_typ = 'HUB' and e.st_cd <> 'DB01' then 'HUBS' end grp
      from V2RETAIL.SILVER.V_ET_STOCK_ENRICHED e left join sm on sm.st_cd = e.st_cd
      where e.stock_date = ASOF and e.seg in ('APP', 'GM')),
k as (select * from e where grp is not null and not (grp = 'DC' and sloc = '0044')),
rate as (select st_cd, art, sum(v) / nullif(sum(q), 0) r from e where grp = 'DC' and sloc = '0001' and q > 0 group by 1, 2),
lr as (select max(snap_ts) ts from V2RETAIL.GOLD.STOCK_SRC_LQUA_HIST where snap_date = ASOF),
v04 as (select l.werks st_cd, ltrim(l.art, '0') art, sum(l.gesme_q) q
        from V2RETAIL.GOLD.STOCK_SRC_LQUA_HIST l join lr on l.snap_ts = lr.ts
        where l.snap_date = ASOF and l.lgtyp = 'V04' and l.werks in ('DH24', 'DW01', 'DK04') group by 1, 2)
select st_cd, grp, sloc, art, q::float, v::float from k
union all
select v04.st_cd, 'DC', 'V04', v04.art, (-v04.q)::float, (-v04.q * r.r)::float from v04 join rate r on r.st_cd = v04.st_cd and r.art = v04.art
$$;
grant usage on function V2RETAIL.PULSE.CEO_STOCK(date) to role PULSE_SVC_ROLE;
select GRP, round(sum(VAL) / 1e7, 2) cr from table(V2RETAIL.PULSE.CEO_STOCK('2026-11-11'::date)) group by rollup(GRP) order by 1;
