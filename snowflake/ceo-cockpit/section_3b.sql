  -- 3b. INVENTORY pending at stores (APP + GM, store plants only):
  --     V01 = WM goods-receipt area not yet put away, quants older than 2 days by GR date (BRONZE.LQUA_SNAPSHOT of the next
  --     morning, keeps ~3 days), valued at the store's article rate; #0005 = SAP stock in SLoc 0005 (ET_STOCK_DATA);
  --     PRD = HUs in 0005 not yet opened (PULSE.V_WM_STORE_PRD_0005_HU, closing date = the day), HUs older than 2 days flagged
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, M9, FLAGS, ST_GRP)
    with sm as (select upper(trim(st_cd)) st, max(trim(st_typ)) typ,
                       case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                       when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    pr as (select ltrim(matnr, '0') m, max(seg) seg from V2RETAIL.GOLD.DIM_PRODUCT_V2 group by 1),
    stk as (select e.st_cd st, ltrim(e.matnr, '0') art, e.sloc, e.stk_qty q, e.stk_val v
            from V2RETAIL.SILVER.V_ET_STOCK_ENRICHED e join sm on sm.st = e.st_cd and sm.typ = 'STORE'
            where e.stock_date = :asof and e.seg in ('APP', 'GM')),
    rate as (select st, art, sum(v) / nullif(sum(q), 0) r from stk where q > 0 group by 1, 2),
    s5 as (select st, sum(q) q, sum(v) v from stk where sloc = '0005' group by 1),
    ld as (select max(snap_date) d from V2RETAIL.BRONZE.LQUA_SNAPSHOT where snap_date between :asof and dateadd(day, 1, :asof)),
    v1 as (select l.werks st, ltrim(l.matnr, '0') art, l.gesme q, datediff(day, try_to_date(l.wdatu, 'YYYYMMDD'), :asof) age
           from V2RETAIL.BRONZE.LQUA_SNAPSHOT l join ld on l.snap_date = ld.d join sm on sm.st = l.werks and sm.typ = 'STORE'
           join pr on pr.m = ltrim(l.matnr, '0') and pr.seg in ('APP', 'GM')
           where l.lgtyp = 'V01'),
    v1s as (select v1.st, sum(v1.q) q, sum(iff(v1.age > 2, v1.q, 0)) q2, sum(iff(v1.age > 2, v1.q * r.r, 0)) v2, max(v1.age) mx
            from v1 left join rate r on r.st = v1.st and r.art = v1.art group by 1),
    prd as (select store_code st, count(*) hus, sum(closing_qty) q, sum(value) v, count_if(aging_days > 2) hus2
            from V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU where closing_date = :asof and stock_type = 'IN HU' group by 1),
    k as (select st from v1s union select st from s5 union select st from prd)
    select :asof, 'STPND', 'TD', k.st, max(a.store_name), max(a.zone_code), max(a.region_code),
           max(v1s.q), max(v1s.q2), max(v1s.v2), max(s5.q), max(s5.v), max(prd.hus), max(prd.q), max(prd.hus2), max(prd.v),
           array_to_string(array_construct_compact(iff(max(v1s.q2) > 0, 'INV_STPD:V01GT2', null), iff(max(s5.q) <> 0, 'INV_STPD:S0005', null),
                                                   iff(max(prd.hus) > 0, 'INV_STPD:PRD', null)), ','), coalesce(max(sm.g), 'OTHER')
    from k left join v1s on v1s.st = k.st left join s5 on s5.st = k.st left join prd on prd.st = k.st
    left join sm on sm.st = k.st left join V2RETAIL.GOLD.MIS_STORE_ATTR a on a.store_code = k.st group by k.st;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, ST_GRP)
    with d as (select d.*, iff(x.k = 'ALL', 'ALL', d.ST_GRP) g from V2RETAIL.PULSE.CEO_CKPT_DRILL d, (select 'ALL' k union all select 'BY') x
               where d.AS_OF = :asof and d.ENT_TYPE = 'STPND' and (x.k = 'ALL' or d.ST_GRP in ('OLD', 'NEW', 'UPC')))
    -- V01: N stores, VAL value > 2 days, QTY pcs > 2 days, BGT = all V01 pcs
    select :asof, 'INV_STPD', 'V01GT2', 'TD', count_if(M2 > 0), sum(M3), sum(M2), sum(M1), null, g from d group by g
    union all select :asof, 'INV_STPD', 'S0005', 'TD', count_if(M4 <> 0), sum(M5), sum(M4), null, null, g from d group by g
    -- PRD: N HUs, VAL value, QTY pcs, PCT = HUs older than 2 days
    union all select :asof, 'INV_STPD', 'PRD', 'TD', sum(M6), sum(M9), sum(M7), null, sum(M8), g from d group by g;
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'inv_store_pending', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'inv_store_pending', 'FAILED', :e);
  end;

