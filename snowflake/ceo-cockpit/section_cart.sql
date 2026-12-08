  -- 2c. C-ARTICLE sale (articles on the C-article clearance list BRONZE.BUDGET_C_ART_DATA, variant level; APP + GM sale from
  --     BRONZE.DAY_WISE_ST_VAR_SALE). Division rows per status (CARTDIV); store rows with the store's C-article stock in SLoc 0001
  --     on the as-of day and days of cover (CARTST); cell CART_SALE/ALL per period x status.
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, M9, FLAGS, ST_GRP)
    with per as (select 'TD' p, :asof f, :asof t union all select 'L7D', dateadd(day, -6, :asof), :asof
                 union all select 'MTD', :ms, :asof union all select 'YTD', :fys, :asof),
    sg as (select upper(trim(st_cd)) st, case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                  when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    ca as (select distinct to_varchar(article_cd::number) art from V2RETAIL.BRONZE.BUDGET_C_ART_DATA),
    pr as (select ltrim(matnr, '0') m, max(div) dv from V2RETAIL.GOLD.DIM_PRODUCT_V2 group by 1),
    s0 as (select upper(trim(s.st_cd)) st, s.dt, coalesce(pr.dv, 'UNMAPPED') dv, ca.art is not null is_c,
                  sum(s.sale_v) v, sum(s.sale_q) q, sum(s.gm_v) gm
           from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE s left join ca on ca.art = ltrim(s.article_number::varchar, '0')
           left join pr on pr.m = ltrim(s.article_number::varchar, '0')
           where s.dt between :fys and :asof and s.seg in ('APP', 'GM') group by 1, 2, 3, 4),
    st as (select per.p, s0.st, s0.dv, sum(iff(is_c, v, 0)) cv, sum(iff(is_c, q, 0)) cq, sum(iff(is_c, gm, 0)) cgm, sum(v) tv,
                  max(datediff(day, per.f, per.t) + 1) nd
           from s0 join per on s0.dt between per.f and per.t group by 1, 2, 3),
    cs as (select e.st_cd st, sum(e.stk_val) v, sum(e.stk_qty) q from V2RETAIL.PULSE.V_CEO_DW_STOCK e join ca on ca.art = e.matnr
           where e.stock_date = :asof and e.sloc = '0001' and e.seg in ('APP', 'GM') group by 1),
    a as (select upper(trim(store_code)) st, max(store_name) nm, max(zone_code) z, max(region_code) r from V2RETAIL.GOLD.MIS_STORE_ATTR group by 1),
    stores as (select p, st, sum(cv) cv, sum(cq) cq, sum(cgm) cgm, sum(tv) tv, max(nd) nd from st group by 1, 2),
    divs as (select iff(fan.k = 'ALL', 'ALL', coalesce(sg.g, 'OTHER')) g, st.p, st.dv, sum(cv) cv, sum(cq) cq, sum(cgm) cgm, sum(tv) tv
             from st left join sg on sg.st = st.st, (select 'ALL' k union all select 'BY') fan
             where fan.k = 'ALL' or sg.g in ('OLD', 'NEW', 'UPC') group by 1, 2, 3)
    -- store rows: M1 C sale, M2 C pcs, M3 C GM, M4 store's total sale, M5 C share, M6 C GM %, M7 C stock (0001) value, M8 C stock pcs,
    -- M9 days of cover = C stock value / (C sale per day of the period)
    select :asof, 'CARTST', s.p, s.st, a.nm, a.z, a.r, s.cv, s.cq, s.cgm, s.tv, s.cv / nullif(s.tv, 0), s.cgm / nullif(s.cv, 0),
           cs.v, cs.q, cs.v / nullif(s.cv / s.nd, 0), iff(s.cv > 0, 'CART_SALE:ST', ''), coalesce(sg.g, 'OTHER')
    from stores s left join cs on cs.st = s.st left join a on a.st = s.st left join sg on sg.st = s.st
    where s.cv <> 0 or cs.v <> 0
    union all
    -- division rows: M1 C sale, M2 C pcs, M3 C GM, M4 division's total sale, M5 C share, M6 C GM %
    select :asof, 'CARTDIV', p, dv, dv, null, null, cv, cq, cgm, tv, cv / nullif(tv, 0), cgm / nullif(cv, 0), null, null, null, 'CART_SALE:DIV', g
    from divs where cv <> 0;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, ST_GRP)
    -- VAL C sale, QTY C pcs, BGT C GM, PCT share of all sale, N stores selling C-articles
    select :asof, 'CART_SALE', 'ALL', PERIOD, sum(n), sum(cv), sum(cq), sum(cgm), sum(cv) / nullif(sum(tv), 0), ST_GRP
    from (select PERIOD, ST_GRP, 0 n, M1 cv, M2 cq, M3 cgm, M4 tv from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'CARTDIV'
          union all
          select d.PERIOD, iff(k.k = 'ALL', 'ALL', d.ST_GRP), iff(d.M1 > 0, 1, 0), 0, 0, 0, 0
          from V2RETAIL.PULSE.CEO_CKPT_DRILL d, (select 'ALL' k union all select 'BY') k
          where d.AS_OF = :asof and d.ENT_TYPE = 'CARTST' and (k.k = 'ALL' or d.ST_GRP in ('OLD', 'NEW', 'UPC')))
    group by PERIOD, ST_GRP;
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'c_article', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'c_article', 'FAILED', :e);
  end;

