
    -- PSF by state (GOLD.MIS_STORE_ATTR.STATE): state sale / selling area / days x 30, for all stores and each store status.
    -- Drill ENT_TYPE 'STATE': M1 sale, M2 area, M3 PSF / month, M4 stores, M5 budget, M6 achievement, M7 GM, M8 GM %.
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS, ST_GRP)
    with a as (select store_code, max(nullif(trim(state), '')) state from V2RETAIL.GOLD.MIS_STORE_ATTR group by 1),
    d as (select d.PERIOD, coalesce(a.state, '(no state)') state, iff(k.k = 'ALL', 'ALL', d.ST_GRP) g, d.M1 sale, d.M2 bgt, d.M9 sale_b, d.M4 gm, d.M8 area,
                 decode(d.PERIOD, 'TD', 1, 'L7D', 7, 'MTD', day(:asof), datediff(day, :fys, :asof) + 1) nd
          from V2RETAIL.PULSE.CEO_CKPT_DRILL d left join a on a.store_code = d.ENT_CODE, (select 'ALL' k union all select 'BY') k
          where d.AS_OF = :asof and d.ENT_TYPE = 'STORE' and (k.k = 'ALL' or d.ST_GRP in ('OLD', 'NEW', 'UPC'))),
    s as (select PERIOD, g, state, sum(sale) sale, sum(area) area, sum(iff(area > 0, sale, 0)) / nullif(sum(area), 0) / max(nd) * 30 psf,
                 count(*) n, sum(bgt) bgt, sum(sale_b) / nullif(sum(bgt), 0) ach, sum(gm) gm, sum(gm) / nullif(sum(sale), 0) gmp
          from d group by 1, 2, 3)
    select :asof, 'STATE', PERIOD, state, state, null, null, sale, area, psf, n, bgt, ach, gm, gmp,
           case when psf is null then '' when psf < 500 then 'PSF_STATE:B1' when psf <= 800 then 'PSF_STATE:B2' when psf <= 1000 then 'PSF_STATE:B3'
                when psf <= 1300 then 'PSF_STATE:B4' else 'PSF_STATE:B5' end, g
    from s;

    -- one cell per period x status: N states, PCT company PSF, NOTE = lowest and highest state
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, PCT, NOTE, ST_GRP)
    select :asof, 'SALE_PSF', 'STATE', PERIOD, count(*), sum(M1), sum(M2), sum(iff(M2 > 0, M1, 0)) / nullif(sum(M2), 0)
             / max(decode(PERIOD, 'TD', 1, 'L7D', 7, 'MTD', day(:asof), datediff(day, :fys, :asof) + 1)) * 30,
           'Lowest ' || min_by(ENT_CODE, iff(M3 is null, 1e12, M3)) || ' ₹' || round(min(M3)) || ' · highest ' || max_by(ENT_CODE, iff(M3 is null, -1, M3)) || ' ₹' || round(max(M3)),
           ST_GRP
    from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'STATE' and M3 is not null group by PERIOD, ST_GRP;
