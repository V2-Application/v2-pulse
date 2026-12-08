  -- 2b. SEASON: sale and contribution by season (BRONZE.DAY_WISE_ST_VAR_SALE, article season = GOLD.DIM_PRODUCT_V2.SSN, APP + GM),
  --     and stock by season (ET_STOCK, APP + GM). Built for all locations / stores ('ALL') and once per store status;
  --     drill rows are season x division.
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS, ST_GRP)
    with per as (select 'TD' p, :asof f, :asof t union all select 'L7D', dateadd(day, -6, :asof), :asof
                 union all select 'MTD', :ms, :asof union all select 'YTD', :fys, :asof),
    sg as (select upper(trim(st_cd)) st, case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                  when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    pr as (select ltrim(matnr, '0') m, coalesce(max(nullif(trim(ssn), '')), 'NA') ssn, max(div) dv from V2RETAIL.GOLD.DIM_PRODUCT_V2 group by 1),
    s0 as (select coalesce(sg.g, 'OTHER') g, s.dt, coalesce(pr.ssn, 'NA') ssn, coalesce(pr.dv, 'UNMAPPED') dv,
                  sum(s.sale_v) sale, sum(s.sale_q) q, sum(s.gm_v) gm
           from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE s left join pr on pr.m = ltrim(s.article_number::varchar, '0')
           left join sg on sg.st = upper(trim(s.st_cd))
           where s.dt between :fys and :asof and s.seg in ('APP', 'GM') group by 1, 2, 3, 4),
    s1 as (select iff(fan.k = 'ALL', 'ALL', s0.g) g, per.p, s0.ssn, s0.dv, sum(sale) sale, sum(q) q, sum(gm) gm
           from s0 join per on s0.dt between per.f and per.t, (select 'ALL' k union all select 'BY') fan
           where fan.k = 'ALL' or s0.g in ('OLD', 'NEW', 'UPC') group by 1, 2, 3, 4)
    select :asof, 'SSNDIV', p, ssn, dv, ssn, dv, sale, q, sale / nullif(sum(sale) over (partition by g, p, ssn), 0),
           gm, gm / nullif(sale, 0), sale / nullif(sum(sale) over (partition by g, p), 0), null, null, 'SALE_SSN:' || ssn, g
    from s1;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, ST_GRP)
    with z as (select ST_GRP g, PERIOD, ENT_CODE ssn, sum(M1) sale, sum(M2) q, sum(M4) gm
               from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'SSNDIV' group by 1, 2, 3)
    -- VAL sale, QTY pcs, BGT = GM, PCT = share of the period's sale
    select :asof, 'SALE_SSN', ssn, PERIOD, null, sale, q, gm, sale / nullif(sum(sale) over (partition by g, PERIOD), 0), g from z
    union all select :asof, 'SALE_SSN', 'ALL', PERIOD, count(*), sum(sale), sum(q), sum(gm), 1, g from z group by g, PERIOD;
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'sale_season', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'sale_season', 'FAILED', :e);
  end;

  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS, ST_GRP)
    with sm as (select upper(trim(st_cd)) st, max(trim(st_typ)) typ,
                       case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                       when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    pr as (select ltrim(matnr, '0') m, coalesce(max(nullif(trim(ssn), '')), 'NA') ssn, max(div) dv from V2RETAIL.GOLD.DIM_PRODUCT_V2 group by 1),
    e0 as (select iff(sm.typ = 'STORE', sm.g, 'NONSTORE') g, coalesce(pr.ssn, 'NA') ssn, coalesce(pr.dv, 'UNMAPPED') dv,
                  sum(iff(sm.typ = 'STORE', e.stk_val, 0)) sv, sum(e.stk_val) v, sum(e.stk_qty) q
           from V2RETAIL.SILVER.V_ET_STOCK_ENRICHED e left join pr on pr.m = ltrim(e.matnr, '0') left join sm on sm.st = e.st_cd
           where e.stock_date = :asof and e.seg in ('APP', 'GM') group by 1, 2, 3),
    -- 'ALL' = every location (stores, RDCs, hubs); a store status = only that status's stores
    e1 as (select iff(fan.k = 'ALL', 'ALL', e0.g) g, ssn, dv, sum(v) v, sum(q) q, sum(sv) sv
           from e0, (select 'ALL' k union all select 'BY') fan where fan.k = 'ALL' or e0.g in ('OLD', 'NEW', 'UPC') group by 1, 2, 3)
    select :asof, 'SSNSTK', 'TD', ssn, dv, ssn, dv, v, q, v / nullif(sum(v) over (partition by g, ssn), 0), sv,
           v / nullif(sum(v) over (partition by g), 0), null, null, null, 'INV_SSN:' || ssn, g
    from e1;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, ST_GRP)
    with z as (select ST_GRP g, ENT_CODE ssn, sum(M1) v, sum(M2) q, sum(M4) sv
               from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'SSNSTK' group by 1, 2)
    -- VAL stock value, QTY pcs, BGT = of which at stores, PCT = share of stock
    select :asof, 'INV_SSN', ssn, 'TD', null, v, q, sv, v / nullif(sum(v) over (partition by g), 0), g from z
    union all select :asof, 'INV_SSN', 'ALL', 'TD', count(*), sum(v), sum(q), sum(sv), 1, g from z group by g;
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'stock_season', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'stock_season', 'FAILED', :e);
  end;

