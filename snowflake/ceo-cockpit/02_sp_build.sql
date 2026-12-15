CREATE OR REPLACE PROCEDURE V2RETAIL.PULSE.SP_CEO_CKPT_BUILD(ASOF_IN DATE DEFAULT NULL)
RETURNS VARCHAR
LANGUAGE SQL
COMMENT = 'CEO Cockpit (V2Pulse > CEO Office): builds PULSE.CEO_CKPT_CELL / _DRILL for one as-of day (default yesterday IST). Sections whose source keeps no history (in-transit, OTB, floor pending) are built only for yesterday.'
EXECUTE AS OWNER
AS
$$
declare
  today_asof date default dateadd(day, -1, convert_timezone('Asia/Kolkata', current_timestamp())::date);
  asof date;
  live boolean;
  ms date;
  fys date;
  lms date;
  m date;
  have int;
  mn varchar;
  tname varchar;
  ok int default 0;
  bad int default 0;
  e varchar;
  smax date;
  scut date;
begin
  asof := coalesce(:ASOF_IN, :today_asof);
  live := (asof = today_asof);
  ms := date_trunc('month', :asof);
  fys := iff(month(:asof) >= 4, date_from_parts(year(:asof), 4, 1), date_from_parts(year(:asof) - 1, 4, 1));
  lms := dateadd(month, -1, :ms);

  -- one transaction: the page keeps reading the previous figures until the whole rebuild commits (a reader during the
  -- 2-minute build used to get blank rows, and Pulse cached them for 15 minutes)
  begin transaction;

  -- a past-date rebuild only replaces the sections that can be rebuilt as of that date
  delete from V2RETAIL.PULSE.CEO_CKPT_CELL where AS_OF = :asof
    and (:live or ROW_CODE in ('SALE_ST','SALE_SD','SALE_PSF','MRG_ST','MRG_SD','GPPSF_SD','SALE_SSN','INV_SSN','CART_SALE','LOY','INV_CO','INV_STSL','INV_STPD','INV_FR','INV_RDC','INV_HUB','ALLOC','PO','GRC','FUND_OD','EXP_RENT','EXP_POW',
                          'CFG','LYS','TOPMC','STR','STHRU','STORES','TREND','TRENDM','ATTN'));
  delete from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof
    and (:live or ENT_TYPE in ('STORE','STATE','SUBDIV','DIV','SSNDIV','SSNSTK','CARTDIV','CARTST','LOYST','STSTK','STPND','STFR','RDC','HUB','ALCDIV','PODIV','GRCDIV','FUNDOD','EXP'));
  delete from V2RETAIL.PULSE.CEO_CKPT_RUN where AS_OF = :asof;

  -- 0. category share of each store's month plan (to split the store-day budget to sub-divisions)
  m := fys;
  while (m <= ms) do
    have := (select count(*) from V2RETAIL.PULSE.CEO_CKPT_MC_SHARE where MONTH = :m);
    if (have = 0 or m = ms) then
      mn := decode(month(:m), 1,'JAN', 2,'FEB', 3,'MAR', 4,'APR', 5,'MAY', 6,'JUNE', 7,'JULY', 8,'AUG', 9,'SEP', 10,'OCT', 11,'NOV', 12,'DEC');
      tname := 'V2RETAIL.BRONZE.BUDGET_SALE_BGT_ST_MAJ_CAT_SALE_V_PLAN_' || mn;
      begin
        delete from V2RETAIL.PULSE.CEO_CKPT_MC_SHARE where MONTH = :m;
        insert into V2RETAIL.PULSE.CEO_CKPT_MC_SHARE (MONTH, ST_CD, MAJ_CAT, SHARE)
        with r as (select st_cd, maj_cat_cd, object_construct(*) o from identifier(:tname)),
        v as (select upper(trim(r.st_cd)) st, r.maj_cat_cd mc, sum(try_to_double(f.value::string)) b
              from r, lateral flatten(input => r.o) f
              where try_to_date(f.key) between :m and last_day(:m) group by 1, 2)
        select :m, st, mc, b / nullif(sum(b) over (partition by st), 0) from v where b > 0;
      exception when other then
        e := sqlerrm;
        insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'mc_share ' || :mn, 'FAILED', :e);
      end;
      -- the NOV..MAR plan tables still hold last year's dates: those months take the team plan of GOLD.AUTO_SALE_FINAL
      have := (select count(*) from V2RETAIL.PULSE.CEO_CKPT_MC_SHARE where MONTH = :m);
      if (have = 0) then
        insert into V2RETAIL.PULSE.CEO_CKPT_MC_SHARE (MONTH, ST_CD, MAJ_CAT, SHARE)
        with v as (select upper(trim(store_code)) st, maj_cat mc, sum(team_final_v) b from V2RETAIL.GOLD.AUTO_SALE_FINAL
                   where month_date = :m group by 1, 2)
        select :m, st, mc, b / nullif(sum(b) over (partition by st), 0) from v where b > 0;
      end if;
      -- company-wide mix ('*'): used for a store that has no split of its own that month
      insert into V2RETAIL.PULSE.CEO_CKPT_MC_SHARE (MONTH, ST_CD, MAJ_CAT, SHARE)
      with v as (select MAJ_CAT mc, sum(SHARE) b from V2RETAIL.PULSE.CEO_CKPT_MC_SHARE where MONTH = :m and ST_CD <> '*' group by 1)
      select :m, '*', mc, b / nullif(sum(b) over (), 0) from v;
    end if;
    m := dateadd(month, 1, :m);
  end while;

  -- 0b. store-day budget for the year: GOLD.MIS_STORE_DAY.BUDGET_DAY_V covers only the 345 stores of the annual plan, so a store
  --     with no MIS budget in a month takes its team plan (GOLD.AUTO_SALE_FINAL, Sep-26 onward) spread flat over the month's days
  begin
    delete from V2RETAIL.PULSE.CEO_CKPT_BGT_DAY where DT between :fys and last_day(:ms);
    insert into V2RETAIL.PULSE.CEO_CKPT_BGT_DAY (ST_CD, DT, BGT, SRC)
    with mis as (select upper(trim(store_code)) st, sales_date dt, sum(budget_day_v) b from V2RETAIL.GOLD.MIS_STORE_DAY
                 where sales_date between :fys and last_day(:ms) and budget_day_v > 0 group by 1, 2),
    mm as (select distinct st, date_trunc('month', dt) mo from mis),
    days as (select dateadd(day, seq4(), :fys) dt from table(generator(rowcount => 400))),
    au as (select upper(trim(store_code)) st, month_date mo, sum(team_final_v) b from V2RETAIL.GOLD.AUTO_SALE_FINAL
           where month_date between :fys and :ms group by 1, 2)
    select st, dt, b, 'MIS' from mis
    union all
    select au.st, d.dt, au.b / day(last_day(au.mo)), 'TEAM_PLAN' from au join days d on date_trunc('month', d.dt) = au.mo
    where au.b > 0 and d.dt <= last_day(:ms) and not exists (select 1 from mm where mm.st = au.st and mm.mo = au.mo);
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'budget_day', 'FAILED', :e);
  end;

  -- 1. SALE / MARGIN by store: achievement, PSF bands, GM% against the 30% margin target (flag < 70% of it = 21%, > 130% = 39%) (store-day budget = GOLD.MIS_STORE_DAY.BUDGET_DAY_V)
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS, ST_GRP, M9, M10, M11, M12)
    with per as (select 'TD' p, :asof f, :asof t union all select 'L7D', dateadd(day, -6, :asof), :asof
                 union all select 'MTD', :ms, :asof union all select 'YTD', :fys, :asof),
    sg as (select upper(trim(st_cd)) st, case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                  when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    sd0 as (select upper(trim(store_code)) st, sales_date dt, sum(sale_v) sale_v, sum(gm_v) gm_v, sum(ss_sale_v) ss, sum(ss_ly_sale_v) ssly
            from V2RETAIL.GOLD.MIS_STORE_DAY
            where sales_date between :fys and :asof group by 1, 2),
    bd0 as (select ST_CD st, DT dt, sum(BGT) bgt from V2RETAIL.PULSE.CEO_CKPT_BGT_DAY where DT between :fys and :asof group by 1, 2),
    d as (select coalesce(sd0.st, bd0.st) st, coalesce(sd0.dt, bd0.dt) dt, nvl(sd0.sale_v, 0) sale_v, nvl(sd0.gm_v, 0) gm_v, nvl(bd0.bgt, 0) bgt,
                 nvl(sd0.ss, 0) ss, nvl(sd0.ssly, 0) ssly
          from sd0 full join bd0 on bd0.st = sd0.st and bd0.dt = sd0.dt),
    x as (select per.p, d.st, sum(d.sale_v) sale, sum(d.gm_v) gm, sum(d.bgt) bgt, sum(iff(d.bgt > 0, d.sale_v, 0)) sale_b, sum(d.ss) ss, sum(d.ssly) ssly,
                 max(datediff(day, per.f, per.t) + 1) nd, count(distinct iff(d.sale_v > 0, d.dt, null)) td,
                 count(distinct iff(d.ss > 0, d.dt, null)) ssd, count(distinct iff(d.ssly > 0, d.dt, null)) ssld
          from per join d on d.dt between per.f and per.t group by 1, 2),
    a as (select store_code, max(store_name) store_name, max(zone_code) zone_code, max(region_code) region_code, max(area_sqft) area
          from V2RETAIL.GOLD.MIS_STORE_ATTR group by 1),
    -- same-store base (2026-12-07): a store counts only when it traded every day of the period this year AND last year,
    -- so closed, partial-period and renovating stores drop out (YTD base 280 -> 161 stores on 4-Dec)
    y as (select x.*, iff(x.ssd = x.nd and x.ssld = x.nd, x.ss, 0) ss_e, iff(x.ssd = x.nd and x.ssld = x.nd, x.ssly, 0) ssly_e,
                 a.store_name, a.zone_code, a.region_code, nullif(a.area, 0) area,
                 x.sale_b / nullif(x.bgt, 0) ach, x.gm / nullif(x.sale, 0) gmp,
                 x.sale / nullif(a.area, 0) / nullif(x.td, 0) * 30 psf, x.gm / nullif(a.area, 0) / nullif(x.td, 0) gppsf
          from x left join a on a.store_code = x.st where x.sale > 0)
    select :asof, 'STORE', p, y.st, store_name, zone_code, region_code, sale, bgt, ach, gm, gmp, psf, gppsf, area,
      array_to_string(array_construct_compact(
        iff(ach < 0.7, 'SALE_ST:LT70', null), iff(ach > 1.3, 'SALE_ST:GT130', null), iff(nvl(bgt, 0) = 0, 'SALE_ST:NOBGT', null),
        iff(ss_e > 0 and ssly_e > 0, iff(ss_e >= ssly_e, 'SALE_ST:SSGUP', 'SALE_ST:SSGDN'), null),
        case when psf is null then null when psf < 500 then 'SALE_PSF:B1' when psf <= 800 then 'SALE_PSF:B2'
             when psf <= 1000 then 'SALE_PSF:B3' when psf <= 1300 then 'SALE_PSF:B4' else 'SALE_PSF:B5' end,
        iff(gmp < 0.21, 'MRG_ST:LT70', null), iff(gmp > 0.39, 'MRG_ST:GT130', null)), ','), coalesce(sg.g, 'OTHER'), sale_b, td, ss_e, ssly_e
    from y left join sg on sg.st = upper(trim(y.st));

    -- flagged cells (for all stores and per store status): sale rows carry sale / budget / achievement, margin rows GM / GM%,
    -- PSF rows sale / monthly PSF
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, ST_GRP)
    with f as (select split_part(t.value, ':', 1) rc, split_part(t.value, ':', 2) cc, d.PERIOD, d.M1, d.M2, d.M4, d.M8, d.M9, d.M10,
                      decode(d.PERIOD, 'TD', 1, 'L7D', 7, 'MTD', day(:asof), datediff(day, :fys, :asof) + 1) nd,
                      iff(k.k = 'ALL', 'ALL', d.ST_GRP) g
               from V2RETAIL.PULSE.CEO_CKPT_DRILL d, lateral split_to_table(d.FLAGS, ',') t,
                    (select 'ALL' k union all select 'BY') k
               where d.AS_OF = :asof and d.ENT_TYPE = 'STORE' and t.value <> '' and t.value not like 'SALE_ST:SSG%' and (k.k = 'ALL' or d.ST_GRP in ('OLD', 'NEW', 'UPC')))
    select :asof, rc, cc, PERIOD, count(*),
           iff(rc = 'MRG_ST', sum(M4), sum(M1)), iff(rc = 'SALE_PSF', sum(M8), null), iff(rc = 'SALE_ST', sum(M2), null),
           case rc when 'SALE_ST' then sum(M9) / nullif(sum(M2), 0) when 'MRG_ST' then sum(M4) / nullif(sum(M1), 0)
                   else sum(iff(M8 > 0, M1, 0)) / nullif(sum(M8 * M10), 0) * 30 end, g
    from f group by rc, cc, PERIOD, g;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, ST_GRP)
    with z as (select PERIOD, iff(k.k = 'ALL', 'ALL', d.ST_GRP) g, count(*) n, sum(M1) sale, sum(M2) bgt, sum(M4) gm, sum(M9) sale_b,
                      sum(iff(M8 > 0, M1, 0)) sale_a, sum(M8) area, sum(M8 * M10) area_days,
                      decode(PERIOD, 'TD', 1, 'L7D', 7, 'MTD', day(:asof), datediff(day, :fys, :asof) + 1) nd
               from V2RETAIL.PULSE.CEO_CKPT_DRILL d, (select 'ALL' k union all select 'BY') k
               where AS_OF = :asof and ENT_TYPE = 'STORE' and (k.k = 'ALL' or d.ST_GRP in ('OLD', 'NEW', 'UPC')) group by 1, 2)
    select :asof, 'SALE_ST', 'ALL', PERIOD, n, sale, null, bgt, sale_b / nullif(bgt, 0), g from z
    union all select :asof, 'SALE_PSF', 'ALL', PERIOD, n, sale, area, null, sale_a / nullif(area_days, 0) * 30, g from z
    union all select :asof, 'MRG_ST', 'ALL', PERIOD, n, gm, null, null, gm / nullif(sale, 0), g from z;
    ok := ok + 1;

    -- same-store growth across stores (a store counts when it has this-year and last-year same-store sale in the period):
    -- N growing stores, QTY degrowing stores, VAL SS sale, BGT SS LY, PCT growth, NOTE best / worst store
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, NOTE, ST_GRP)
    with d as (select d.*, iff(k.k = 'ALL', 'ALL', d.ST_GRP) g, d.M11 / d.M12 - 1 gr
               from V2RETAIL.PULSE.CEO_CKPT_DRILL d, (select 'ALL' k union all select 'BY') k
               where d.AS_OF = :asof and d.ENT_TYPE = 'STORE' and d.M11 > 0 and d.M12 > 0 and (k.k = 'ALL' or d.ST_GRP in ('OLD', 'NEW', 'UPC')))
    select :asof, 'SALE_ST', 'SSG', PERIOD, count_if(gr >= 0), sum(M11), count_if(gr < 0), sum(M12), sum(M11) / nullif(sum(M12), 0) - 1,
           'Best ' || max_by(ENT_CODE || ' ' || coalesce(ENT_NAME, ''), gr) || ' ' || to_varchar(round(max(gr) * 100, 1)) || '% · worst '
             || min_by(ENT_CODE || ' ' || coalesce(ENT_NAME, ''), gr) || ' ' || to_varchar(round(min(gr) * 100, 1)) || '%', g
    from d group by PERIOD, g;

    -- PSF by state (GOLD.MIS_STORE_ATTR.STATE): state sale / sum(store area x the store's trading days) x 30, for all stores and each store status.
    -- Drill ENT_TYPE 'STATE': M1 sale, M2 area, M3 PSF / month, M4 stores, M5 budget, M6 achievement, M7 GM, M8 GM %.
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS, ST_GRP, M9, M10, M11, M12)
    with a as (select store_code, max(nullif(trim(state), '')) state from V2RETAIL.GOLD.MIS_STORE_ATTR group by 1),
    d as (select d.PERIOD, coalesce(a.state, '(no state)') state, iff(k.k = 'ALL', 'ALL', d.ST_GRP) g, d.M1 sale, d.M2 bgt, d.M9 sale_b, d.M4 gm, d.M8 area, d.M10 td, d.M11 ss, d.M12 ssly,
                 decode(d.PERIOD, 'TD', 1, 'L7D', 7, 'MTD', day(:asof), datediff(day, :fys, :asof) + 1) nd
          from V2RETAIL.PULSE.CEO_CKPT_DRILL d left join a on a.store_code = d.ENT_CODE, (select 'ALL' k union all select 'BY') k
          where d.AS_OF = :asof and d.ENT_TYPE = 'STORE' and (k.k = 'ALL' or d.ST_GRP in ('OLD', 'NEW', 'UPC'))),
    s as (select PERIOD, g, state, sum(sale) sale, sum(area) area, sum(iff(area > 0, sale, 0)) / nullif(sum(area * td), 0) * 30 psf, sum(area * td) area_days,
                 count(*) n, sum(bgt) bgt, sum(sale_b) / nullif(sum(bgt), 0) ach, sum(gm) gm, sum(gm) / nullif(sum(sale), 0) gmp,
                 -- like-for-like: a store counts only when it has both this-year and last-year same-store sale in the period
                 sum(iff(ss > 0 and ssly > 0, ss, 0)) ss, sum(iff(ss > 0 and ssly > 0, ssly, 0)) ssly,
                 sum(iff(ss > 0 and ssly > 0, ss, 0)) / nullif(sum(iff(ss > 0 and ssly > 0, ssly, 0)), 0) - 1 ssg
          from d group by 1, 2, 3)
    select :asof, 'STATE', PERIOD, state, state, null, null, sale, area, psf, n, bgt, ach, gm, gmp,
           array_to_string(array_construct_compact(
             case when psf is null then null when psf < 500 then 'PSF_STATE:B1' when psf <= 800 then 'PSF_STATE:B2' when psf <= 1000 then 'PSF_STATE:B3'
                  when psf <= 1300 then 'PSF_STATE:B4' else 'PSF_STATE:B5' end,
             case when ssg is null then null when ssg >= 0 then 'SSG_STATE:GROW' else 'SSG_STATE:DEGROW' end), ','),
           g, area_days, ssg, ss, ssly
    from s;

    -- one cell per period x status: N states, PCT company PSF, NOTE = lowest and highest state
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, PCT, NOTE, ST_GRP)
    select :asof, 'SALE_PSF', 'STATE', PERIOD, count(*), sum(M1), sum(M2), sum(iff(M2 > 0, M1, 0)) / nullif(sum(M9), 0) * 30,
           'Lowest ' || min_by(ENT_CODE, iff(M3 is null, 1e12, M3)) || ' ₹' || round(min(M3)) || ' · highest ' || max_by(ENT_CODE, iff(M3 is null, -1, M3)) || ' ₹' || round(max(M3)),
           ST_GRP
    from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'STATE' and M3 is not null group by PERIOD, ST_GRP;

    -- same-store growth by state: one cell per period x status
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, NOTE, ST_GRP)
    select :asof, 'SALE_PSF', 'SSG', PERIOD, count_if(M10 >= 0), sum(M11), count_if(M10 < 0), sum(M12), sum(M11) / nullif(sum(M12), 0) - 1,
           'Best ' || max_by(ENT_CODE, M10) || ' ' || to_varchar(round(max(M10) * 100, 1)) || '% · worst ' || min_by(ENT_CODE, M10) || ' '
             || to_varchar(round(min(M10) * 100, 1)) || '%',
           ST_GRP
    from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'STATE' and M10 is not null group by PERIOD, ST_GRP;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'sale_store', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'sale_store', 'FAILED', :e);
  end;

  -- the category sale mart can lag the store-day sale by a day: budget is cut at the mart's last loaded day so both cover the same days
  smax := (select max(dt) from V2RETAIL.GOLD.MART_SALE_STORE_MAJCAT_DAILY where dt <= :asof);
  -- one data date (change report, Trust #8): the category mart lands ~13:00-20:00 IST, a day after the store sale. Days after its
  -- last day come from BRONZE.DAY_WISE_ST_VAR_SALE (article level, lands ~05:20; within 0.02% of the mart on the same day), so
  -- the 07:00 build shows categories for the same day as stores. scut = last day covered by either source.
  scut := (select max(dt) from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE where dt <= :asof and dt > nvl(:smax, '1900-01-01'::date));
  scut := coalesce(greatest(:scut, :smax), :smax, :scut);

  -- 2. SALE / MARGIN by sub-division and division (sale + GM net of returns; budget = store-day budget x plan category share;
  --    GP PSF = GM / sub-division floor area (gandola model LW_AREA, latest saved session) / days)
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS, ST_GRP)
    with per as (select 'TD' p, :asof f, :asof t union all select 'L7D', dateadd(day, -6, :asof), :asof
                 union all select 'MTD', :ms, :asof union all select 'YTD', :fys, :asof),
    sg as (select upper(trim(st_cd)) st, case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                  when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    -- every measure is kept for all stores ('ALL') and for each store status (OLD / NEW / UPC)
    fan as (select 'ALL' k union all select 'BY'),
    bd as (select ST_CD st, DT dt, sum(BGT) bgt from V2RETAIL.PULSE.CEO_CKPT_BGT_DAY where DT between :fys and least(:asof, nvl(:scut, :asof)) group by 1, 2),
    s0 as (select coalesce(sg.g, 'OTHER') g, m.major_category mc, m.dt, sum(m.sale_val_net_ret) sale, sum(m.gm_net_ret) gm,
                  sum(iff(bd.bgt > 0, m.sale_val_net_ret, 0)) sale_b
           from (select store_code, major_category, dt, sale_val_net_ret, gm_net_ret from V2RETAIL.GOLD.MART_SALE_STORE_MAJCAT_DAILY
                 where dt between :fys and :asof
                 union all
                 select st_cd, maj_cat, dt, sale_v, gm_v from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE
                 where dt between :fys and :asof and dt > nvl(:smax, dateadd(day, -1, :fys))) m
           left join sg on sg.st = upper(trim(m.store_code))
           left join bd on bd.st = upper(trim(m.store_code)) and bd.dt = m.dt
           where m.dt between :fys and :asof group by 1, 2, 3),
    s as (select iff(fan.k = 'ALL', 'ALL', s0.g) g, mc, dt, sum(sale) sale, sum(gm) gm, sum(sale_b) sale_b from s0, fan
          where fan.k = 'ALL' or s0.g in ('OLD', 'NEW', 'UPC') group by 1, 2, 3),
    b as (select st, dt, bgt from bd where bgt <> 0),
    own as (select distinct MONTH, ST_CD from V2RETAIL.PULSE.CEO_CKPT_MC_SHARE where ST_CD <> '*'),
    b2 as (select b.*, coalesce(sg.g, 'OTHER') g, iff(own.ST_CD is null, '*', b.st) share_key from b
           left join own on own.MONTH = date_trunc('month', b.dt) and own.ST_CD = b.st left join sg on sg.st = b.st),
    bm0 as (select b2.g, b2.dt, coalesce(sh.MAJ_CAT, '(no plan split)') mc, sum(b2.bgt * coalesce(sh.SHARE, 1)) bgt
            from b2 left join V2RETAIL.PULSE.CEO_CKPT_MC_SHARE sh on sh.MONTH = date_trunc('month', b2.dt) and sh.ST_CD = b2.share_key group by 1, 2, 3),
    bm as (select iff(fan.k = 'ALL', 'ALL', bm0.g) g, dt, mc, sum(bgt) bgt from bm0, fan
           where fan.k = 'ALL' or bm0.g in ('OLD', 'NEW', 'UPC') group by 1, 2, 3),
    h as (select maj_cat mc, max(division) dv, max(sub_division) sdv from V2RETAIL.GOLD.ZMC_MASTER group by 1),
    ar0 as (select coalesce(sg.g, 'OTHER') g, w.div, w.sub_div, sum(w.lw_area) a from V2RETAIL.BRONZE.ST_FLR_SUBDIV_AUTO_GANDOLA_SAVED_WK w
            left join sg on sg.st = upper(trim(w.st_cd))
            where w.session_id = (select max(session_id) from V2RETAIL.BRONZE.ST_FLR_SUBDIV_AUTO_GANDOLA_SAVED_WK) group by 1, 2, 3),
    ar as (select iff(fan.k = 'ALL', 'ALL', ar0.g) g, div, sub_div, sum(a) a from ar0, fan
           where fan.k = 'ALL' or ar0.g in ('OLD', 'NEW', 'UPC') group by 1, 2, 3),
    xs as (select s.g, per.p, s.mc, sum(s.sale) sale, sum(s.gm) gm, sum(s.sale_b) sale_b from per join s on s.dt between per.f and per.t group by 1, 2, 3),
    xb as (select bm.g, per.p, bm.mc, sum(bm.bgt) bgt from per join bm on bm.dt between per.f and per.t group by 1, 2, 3),
    x as (select coalesce(xs.g, xb.g) g, coalesce(xs.p, xb.p) p, coalesce(xs.mc, xb.mc) mc, nvl(xs.sale, 0) sale, nvl(xs.gm, 0) gm, nvl(xb.bgt, 0) bgt,
                 nvl(xs.sale_b, 0) sale_b
          from xs full join xb on xb.g = xs.g and xb.p = xs.p and xb.mc = xs.mc),
    sd as (select x.g, x.p, coalesce(h.dv, 'UNMAPPED') dv, coalesce(h.sdv, 'UNMAPPED') sdv, sum(sale) sale, sum(gm) gm, sum(bgt) bgt, sum(sale_b) sale_b,
                  decode(x.p, 'TD', 1, 'L7D', 7, 'MTD', day(:asof), datediff(day, :fys, :asof) + 1) nd
           from x left join h on h.mc = x.mc group by 1, 2, 3, 4),
    y as (select sd.*, ar.a area, sale_b / nullif(bgt, 0) ach, gm / nullif(sale, 0) gmp, gm / nullif(ar.a, 0) / nd gppsf
          from sd left join ar on ar.g = sd.g and ar.div = sd.dv and ar.sub_div = sd.sdv)
    select :asof, 'SUBDIV', p, sdv, sdv, dv, null, sale, bgt, ach, gm, gmp, gppsf, area, sale_b,
      array_to_string(array_construct_compact(
        iff(bgt > 0 and ach < 0.7, 'SALE_SD:LT70', null), iff(bgt > 0 and ach > 1.3, 'SALE_SD:GT130', null),
        iff(sale > 0 and gmp < 0.21, 'MRG_SD:LT70', null), iff(sale > 0 and gmp > 0.39, 'MRG_SD:GT130', null),
        iff(gppsf < 8, 'GPPSF_SD:LT8', null), iff(gppsf > 15, 'GPPSF_SD:GT15', null)), ','), g
    from y where sale <> 0 or bgt <> 0;

    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS, ST_GRP)
    select :asof, 'DIV', PERIOD, GRP1, GRP1, null, null, sum(M1), sum(M2), sum(M8) / nullif(sum(M2), 0), sum(M4), sum(M4) / nullif(sum(M1), 0),
           null, null, sum(M8), iff(sum(M2) > 0 and sum(M8) / sum(M2) < 0.7, 'SALE_DIV:LT70', iff(sum(M2) > 0 and sum(M8) / sum(M2) > 1.3, 'SALE_DIV:GT130', '')),
           ST_GRP
    from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'SUBDIV' group by PERIOD, GRP1, ST_GRP;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, ST_GRP)
    with f as (select split_part(t.value, ':', 1) rc, split_part(t.value, ':', 2) cc, d.PERIOD, d.ST_GRP g, d.M1, d.M2, d.M4, d.M7, d.M8,
                      decode(d.PERIOD, 'TD', 1, 'L7D', 7, 'MTD', day(:asof), datediff(day, :fys, :asof) + 1) nd
               from V2RETAIL.PULSE.CEO_CKPT_DRILL d, lateral split_to_table(d.FLAGS, ',') t
               where d.AS_OF = :asof and d.ENT_TYPE in ('SUBDIV', 'DIV') and t.value <> '')
    select :asof, rc, cc, PERIOD, count(*),
           iff(rc in ('MRG_SD', 'GPPSF_SD'), sum(M4), sum(M1)), iff(rc = 'GPPSF_SD', sum(M7), null), iff(rc in ('SALE_SD', 'SALE_DIV'), sum(M2), null),
           case when rc in ('SALE_SD', 'SALE_DIV') then sum(M8) / nullif(sum(M2), 0) when rc = 'MRG_SD' then sum(M4) / nullif(sum(M1), 0)
                else sum(iff(M7 > 0, M4, 0)) / nullif(sum(M7), 0) / max(nd) end, g
    from f group by rc, cc, PERIOD, g;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, ST_GRP)
    with z as (select PERIOD, ST_GRP g, count(*) n, sum(M1) sale, sum(M2) bgt, sum(M4) gm, sum(M8) sale_b, sum(iff(M7 > 0, M4, 0)) gm_a, sum(M7) area,
                      decode(PERIOD, 'TD', 1, 'L7D', 7, 'MTD', day(:asof), datediff(day, :fys, :asof) + 1) nd
               from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'SUBDIV' group by 1, 2)
    select :asof, 'SALE_SD', 'ALL', PERIOD, n, sale, null, bgt, sale_b / nullif(bgt, 0), g from z
    union all select :asof, 'MRG_SD', 'ALL', PERIOD, n, gm, null, null, gm / nullif(sale, 0), g from z
    union all select :asof, 'GPPSF_SD', 'ALL', PERIOD, n, gm, area, null, gm_a / nullif(area, 0) / nd, g from z;
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'sale_subdiv', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'sale_subdiv', 'FAILED', :e);
  end;

  -- 2b. SEASON: sale and contribution by season (BRONZE.DAY_WISE_ST_VAR_SALE, article season = GOLD.DIM_PRODUCT_V2.SSN, APP + GM),
  --     and stock by season (PULSE.CEO_STOCK over BRONZE.DAY_WISE_ST_VAR_STOCK, APP + GM). Built for all locations / stores ('ALL') and once per store status;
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
    e0 as (select iff(b.GRP = 'STORES', coalesce(sm.g, 'OTHER'), 'NONSTORE') g, coalesce(pr.ssn, 'NA') ssn, coalesce(pr.dv, 'UNMAPPED') dv,
                  sum(iff(b.GRP = 'STORES', b.VAL, 0)) sv, sum(b.VAL) v, sum(b.QTY) q
           from table(V2RETAIL.PULSE.CEO_STOCK(:asof)) b left join pr on pr.m = b.ART left join sm on sm.st = b.ST_CD
           group by 1, 2, 3),
    -- 'ALL' = the company stock basis (stores + RDCs net of 0044 / V04 + hubs except DB01); a store status = only that status's stores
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
    styp as (select upper(trim(st_cd)) st from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1 having max(trim(st_typ)) = 'STORE'),
    cs as (select e.st_cd st, sum(e.stk_val) v, sum(e.stk_qty) q from V2RETAIL.PULSE.V_CEO_DW_STOCK e join ca on ca.art = e.matnr
           join styp on styp.st = e.st_cd
           where e.stock_date = :asof and e.sloc = '0001' and e.seg in ('APP', 'GM') group by 1),
    a as (select upper(trim(store_code)) st, max(store_name) nm, max(zone_code) z, max(region_code) r from V2RETAIL.GOLD.MIS_STORE_ATTR group by 1),
    -- every store that sold in the period or holds C-article stock (a store with C stock and no sale still shows its stock)
    stores0 as (select p, st, sum(cv) cv, sum(cq) cq, sum(cgm) cgm, sum(tv) tv, max(nd) nd from st group by 1, 2),
    keys as (select p, st from stores0 union select per.p, cs.st from per cross join cs),
    stores as (select k.p, k.st, nvl(s.cv, 0) cv, nvl(s.cq, 0) cq, nvl(s.cgm, 0) cgm, nvl(s.tv, 0) tv,
                      coalesce(s.nd, datediff(day, per.f, per.t) + 1) nd
               from keys k join per on per.p = k.p left join stores0 s on s.p = k.p and s.st = k.st),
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

  -- 2d. LOYALTY (V2 VIP card; same views as the loyalty dashboard on :8873): cards sold (CRM_BRONZE AX lines as GOLD.V_LOYALTY_CARD_SALES, less cancelled lines), bills / sale
  --     (GOLD.V_LOYALTY_STORE_DAY), member bills and benefit (GOLD.V_LOYALTY_HOLDER_BILLS, TIER_VALUE > 0 only - tier 0 = pre-card bills).
  --     Store drill LOYST per period; cells LOY/* per period x status.
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, M9, M10, M11, M12, FLAGS, ST_GRP)
    with per as (select 'TD' p, :asof f, :asof t union all select 'L7D', dateadd(day, -6, :asof), :asof
                 union all select 'MTD', :ms, :asof union all select 'YTD', :fys, :asof),
    sg as (select upper(trim(st_cd)) st, case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                  when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    c as (select per.p, upper(trim(c.store)) st, sum(c.cards) cards, sum(c.amount) amt,
                 sum(iff(c.card_value = 200, c.cards, 0)) c200, sum(iff(c.card_value = 500, c.cards, 0)) c500, sum(iff(c.card_value = 1000, c.cards, 0)) c1000
          -- GOLD.V_LOYALTY_CARD_SALES plus the line-status filter it lacks: a cancelled line on a paid bill (TRANSACTIONSTATUS 1,
          -- e.g. HK19 8-Nov, 173 cards) was counted as sold. Same rule as GOLD.V_LOYALTY_HOLDER_BILLS. (2026-12-08)
          from (select s.store, to_date(to_timestamp_ntz(s.businessdate, 9)) business_date, -s.qty cards, -s.netamountincltax amount,
                       case s.itemid when '000000001730000018' then 200 when '000000001730000003' then 500 when '000000001730000004' then 1000 end card_value
                from V2RETAIL.CRM_BRONZE.AXAPTA_SALESTRANS s
                join V2RETAIL.CRM_BRONZE.AXAPTA_BILL_WISE_DATA bw on bw.transactionid = s.transactionid and bw.entrystatus = 0
                     and bw.businessdate >= date_part(epoch_nanosecond, '2026-08-01'::timestamp_ntz)
                where s.itemid in ('000000001730000018', '000000001730000003', '000000001730000004') and coalesce(s.transactionstatus, 0) <> 1
                  and s.businessdate >= date_part(epoch_nanosecond, '2026-08-01'::timestamp_ntz)) c
          join per on c.business_date between per.f and per.t group by 1, 2),
    b as (select per.p, upper(trim(b.store)) st, sum(b.bills) bills, sum(b.sales) sales
          from V2RETAIL.GOLD.V_LOYALTY_STORE_DAY b join per on b.business_date between per.f and per.t group by 1, 2),
    h as (select per.p, upper(trim(h.store)) st, count(distinct h.transactionid) mbills, sum(h.sale_amt) msale, sum(h.benefit) benefit,
                 count(distinct h.cust_key) active, count(distinct iff(h.business_date > h.since, h.cust_key, null)) repeat_
          from V2RETAIL.GOLD.V_LOYALTY_HOLDER_BILLS h join per on h.business_date between per.f and per.t
          where h.tier_value > 0 group by 1, 2),
    m as (select upper(trim(home_store)) st, count(distinct cust_key) members from V2RETAIL.GOLD.V_LOYALTY_HOLDER_BILLS
          where tier_value > 0 and since <= :asof group by 1),
    k as (select p, st from c union select p, st from b union select p, st from h),
    a as (select upper(trim(store_code)) st, max(store_name) nm, max(zone_code) z, max(region_code) r from V2RETAIL.GOLD.MIS_STORE_ATTR group by 1)
    -- M1 cards, M2 card value, M3 bills, M4 conversion (cards / bills), M5 member sale, M6 member share of store sale, M7 benefit,
    -- M8 repeat members, M9 members (home store, to date), M10 store sale, M11 member bills, M12 active members; FLAGS carries the card mix
    select :asof, 'LOYST', k.p, k.st, a.nm, a.z, a.r, nvl(c.cards, 0), nvl(c.amt, 0), b.bills, nvl(c.cards, 0) / nullif(b.bills, 0),
           nvl(h.msale, 0), nvl(h.msale, 0) / nullif(b.sales, 0), nvl(h.benefit, 0), nvl(h.repeat_, 0), m.members, b.sales, nvl(h.mbills, 0), nvl(h.active, 0),
           'C200=' || nvl(c.c200, 0) || ';C500=' || nvl(c.c500, 0) || ';C1000=' || nvl(c.c1000, 0), coalesce(sg.g, 'OTHER')
    from k left join c on c.p = k.p and c.st = k.st left join b on b.p = k.p and b.st = k.st left join h on h.p = k.p and h.st = k.st
    left join m on m.st = k.st left join a on a.st = k.st left join sg on sg.st = k.st;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, NOTE, ST_GRP)
    with d as (select d.*, iff(x.k = 'ALL', 'ALL', d.ST_GRP) g,
                      try_to_number(regexp_substr(d.FLAGS, 'C200=([0-9]+)', 1, 1, 'e')) c200,
                      try_to_number(regexp_substr(d.FLAGS, 'C500=([0-9]+)', 1, 1, 'e')) c500,
                      try_to_number(regexp_substr(d.FLAGS, 'C1000=([0-9]+)', 1, 1, 'e')) c1000
               from V2RETAIL.PULSE.CEO_CKPT_DRILL d, (select 'ALL' k union all select 'BY') x
               where d.AS_OF = :asof and d.ENT_TYPE = 'LOYST' and (x.k = 'ALL' or d.ST_GRP in ('OLD', 'NEW', 'UPC')))
    -- CARDS: N cards, VAL card value, QTY stores selling cards, NOTE card mix
    select :asof, 'LOY', 'CARDS', PERIOD, sum(M1), sum(M2), count_if(M1 > 0), null, null,
           '₹200: ' || sum(c200) || ' · ₹500: ' || sum(c500) || ' · ₹1000: ' || sum(c1000), g from d group by PERIOD, g
    -- CONV: PCT cards / bills, N bills
    union all select :asof, 'LOY', 'CONV', PERIOD, sum(M3), null, sum(M1), null, sum(M1) / nullif(sum(M3), 0), null, g from d group by PERIOD, g
    -- MSALE: VAL member sale, PCT share of sale, N member bills, BGT all sale
    union all select :asof, 'LOY', 'MSALE', PERIOD, sum(M11), sum(M5), null, sum(M10), sum(M5) / nullif(sum(M10), 0), null, g from d group by PERIOD, g
    -- BENEFIT: VAL benefit, PCT benefit / member sale
    union all select :asof, 'LOY', 'BENEFIT', PERIOD, null, sum(M7), null, sum(M5), sum(M7) / nullif(sum(M5), 0), null, g from d group by PERIOD, g
;

    -- REPEAT: members counted once across the company (or across the status's stores): N came back after their card day,
    -- QTY active (any member bill in the period), PCT repeat / active
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, QTY, PCT, ST_GRP)
    with per as (select 'TD' p, :asof f, :asof t union all select 'L7D', dateadd(day, -6, :asof), :asof
                 union all select 'MTD', :ms, :asof union all select 'YTD', :fys, :asof),
    sg as (select upper(trim(st_cd)) st, case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                  when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    hb as (select per.p, iff(x.k = 'ALL', 'ALL', coalesce(sg.g, 'OTHER')) g, h.cust_key, h.business_date > h.since rep
           from V2RETAIL.GOLD.V_LOYALTY_HOLDER_BILLS h join per on h.business_date between per.f and per.t
           left join sg on sg.st = upper(trim(h.store)), (select 'ALL' k union all select 'BY') x
           where h.tier_value > 0 and (x.k = 'ALL' or sg.g in ('OLD', 'NEW', 'UPC')))
    select :asof, 'LOY', 'REPEAT', p, count(distinct iff(rep, cust_key, null)), count(distinct cust_key),
           count(distinct iff(rep, cust_key, null)) / nullif(count(distinct cust_key), 0), g
    from hb group by p, g;

    -- MEMBERS: card holders to date by the status of the store that issued their first card (same figure on every period)
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, ST_GRP)
    with sg as (select upper(trim(st_cd)) st, case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                  when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    mm as (select h.cust_key, max(coalesce(sg.g, 'OTHER')) g from V2RETAIL.GOLD.V_LOYALTY_HOLDER_BILLS h
           left join sg on sg.st = upper(trim(h.home_store)) where h.tier_value > 0 and h.since <= :asof group by 1),
    pp as (select column1 p from values ('TD'), ('L7D'), ('MTD'), ('YTD'))
    select :asof, 'LOY', 'MEMBERS', pp.p, count(*), 'ALL' from mm, pp group by pp.p
    union all select :asof, 'LOY', 'MEMBERS', pp.p, count(*), mm.g from mm, pp where mm.g in ('OLD', 'NEW', 'UPC') group by pp.p, mm.g;
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'loyalty', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'loyalty', 'FAILED', :e);
  end;

  -- Stock basis (user choice 2026-11-12) = PULSE.CEO_STOCK: the CEO Command Centre net inventory / SCM stock report basis.
  -- 3. INVENTORY positions from SAP stock (BRONZE.DAY_WISE_ST_VAR_STOCK via PULSE.CEO_STOCK / V_CEO_DW_STOCK, APP + GM): company by location type; stores #0001, C-article, #0006+0017
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS, ST_GRP, M9, M10)
    with sm as (select upper(trim(st_cd)) st_cd, max(trim(st_typ)) st_typ,
                       case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                       when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    ca as (select distinct to_varchar(article_cd::number) art from V2RETAIL.BRONZE.BUDGET_C_ART_DATA),
    e as (select e.st_cd, sm.g, e.sloc, ltrim(e.matnr, '0') art, e.stk_qty q, e.stk_val v
          from V2RETAIL.PULSE.V_CEO_DW_STOCK e join sm on sm.st_cd = e.st_cd and sm.st_typ = 'STORE'
          where e.stock_date = :asof and e.seg in ('APP', 'GM'))
    select :asof, 'STSTK', 'TD', e.st_cd, max(a.store_name), max(a.zone_code), max(a.region_code),
           sum(iff(sloc = '0001', v, 0)), sum(iff(sloc = '0001' and ca.art is not null, v, 0)), sum(iff(sloc in ('0006', '0017'), v, 0)),
           sum(iff(sloc = '0001', q, 0)), sum(iff(sloc = '0001' and ca.art is not null, q, 0)), sum(iff(sloc in ('0006', '0017'), q, 0)),
           sum(v), sum(q), '', max(e.g), sum(iff(sloc = '0005', v, 0)), sum(iff(sloc = '0005', q, 0))
    from e left join ca on ca.art = e.art left join V2RETAIL.GOLD.MIS_STORE_ATTR a on a.store_code = e.st_cd group by e.st_cd;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, ST_GRP)
    with d as (select d.*, iff(k.k = 'ALL', 'ALL', d.ST_GRP) g from V2RETAIL.PULSE.CEO_CKPT_DRILL d, (select 'ALL' k union all select 'BY') k
               where d.AS_OF = :asof and d.ENT_TYPE = 'STSTK' and (k.k = 'ALL' or d.ST_GRP in ('OLD', 'NEW', 'UPC')))
    select :asof, 'INV_STSL', 'S0001', 'TD', count_if(M1 <> 0), sum(M1), sum(M4), g from d group by g
    union all select :asof, 'INV_STSL', 'CART', 'TD', count_if(M2 <> 0), sum(M2), sum(M5), g from d group by g
    union all select :asof, 'INV_STSL', 'S0617', 'TD', count_if(M3 <> 0), sum(M3), sum(M6), g from d group by g
    -- S0005 (stock received, not yet opened) and OTHER = every other SLoc (0099, 0002, 0003, 0009 ... less negative 0013),
    -- so #0001 + #0006/0017 + #0005 + OTHER = ALL (C-article is part of #0001, not an extra slice)
    union all select :asof, 'INV_STSL', 'S0005', 'TD', count_if(M9 <> 0), sum(M9), sum(M10), g from d group by g
    union all select :asof, 'INV_STSL', 'OTHER', 'TD', count_if(M7 - M1 - M3 - nvl(M9, 0) <> 0), sum(M7 - M1 - M3 - nvl(M9, 0)),
                     sum(M8 - M4 - M6 - nvl(M10, 0)), g from d group by g
    union all select :asof, 'INV_STSL', 'ALL', 'TD', count(*), sum(M7), sum(M8), g from d group by g;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY)
    with e as (select GRP grp, ST_CD st_cd, QTY q, VAL v from table(V2RETAIL.PULSE.CEO_STOCK(:asof)))
    select :asof, 'INV_CO', grp, 'TD', count(distinct st_cd), sum(v), sum(q) from e group by grp
    union all select :asof, 'INV_CO', 'ALL', 'TD', count(distinct st_cd), sum(v), sum(q) from e;
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'inv_stock', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'inv_stock', 'FAILED', :e);
  end;

  -- 3b. INVENTORY pending at stores (APP + GM, store plants only):
  --     V01 = WM goods-receipt area not yet put away, quants older than 2 days by GR date (BRONZE.LQUA_SNAPSHOT of the next
  --     morning, keeps ~3 days), valued at the store's article rate; #0005 = SAP stock in SLoc 0005 (DAY_WISE_ST_VAR_STOCK);
  --     PRD = HUs in 0005 not yet opened (PULSE.V_WM_STORE_PRD_0005_HU, closing date = the day), HUs older than 2 days flagged
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, M9, FLAGS, ST_GRP)
    with sm as (select upper(trim(st_cd)) st, max(trim(st_typ)) typ,
                       case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                       when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    pr as (select ltrim(matnr, '0') m, max(seg) seg from V2RETAIL.GOLD.DIM_PRODUCT_V2 group by 1),
    stk as (select e.st_cd st, ltrim(e.matnr, '0') art, e.sloc, e.stk_qty q, e.stk_val v
            from V2RETAIL.PULSE.V_CEO_DW_STOCK e join sm on sm.st = e.st_cd and sm.typ = 'STORE'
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

  -- 4. INVENTORY: store fill rate (SILVER.STORE_FILL_RATE, latest build on or before the day; APP + GM, SCRAP out, MBQ > 0)
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS, ST_GRP)
    with sg as (select upper(trim(st_cd)) st, case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                  when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    fd as (select max(as_of_dt) d from V2RETAIL.SILVER.STORE_FILL_RATE where as_of_dt <= :asof),
    f as (select st_cd, max(st_nm) st_nm, max(zone_code) z, max(region_code) r, sum(stock_q) q, sum(mbq) mbq, sum(short_v) short_v,
                 count_if(below85_f = 1) mj_below85, count(*) mj
          from V2RETAIL.SILVER.STORE_FILL_RATE, fd where as_of_dt = fd.d and seg in ('APP', 'GM') and nvl(div, '') <> 'SCRAP' and mbq > 0 group by 1)
    select :asof, 'STFR', 'TD', st_cd, st_nm, z, r, q / nullif(mbq, 0), mbq, q, short_v, mj_below85, mj, null, null,
      array_to_string(array_construct_compact(iff(q / nullif(mbq, 0) > 1.4, 'INV_FR:GT140', null), iff(q / nullif(mbq, 0) < 0.8, 'INV_FR:LT80', null)), ','),
      coalesce(sg.g, 'OTHER')
    from f left join sg on sg.st = upper(trim(f.st_cd));

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, PCT, ST_GRP)
    with d as (select d.*, iff(k.k = 'ALL', 'ALL', d.ST_GRP) g from V2RETAIL.PULSE.CEO_CKPT_DRILL d, (select 'ALL' k union all select 'BY') k
               where d.AS_OF = :asof and d.ENT_TYPE = 'STFR' and (k.k = 'ALL' or d.ST_GRP in ('OLD', 'NEW', 'UPC')))
    select :asof, split_part(t.value, ':', 1), split_part(t.value, ':', 2), 'TD', count(*), sum(d.M4), sum(d.M3), sum(d.M3) / nullif(sum(d.M2), 0), d.g
    from d, lateral split_to_table(d.FLAGS, ',') t where t.value <> '' group by 2, 3, d.g
    union all select :asof, 'INV_FR', 'ALL', 'TD', count(*), sum(M4), sum(M3), sum(M3) / nullif(sum(M2), 0), g from d group by g;
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'inv_fillrate', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'inv_fillrate', 'FAILED', :e);
  end;

  -- 5. INVENTORY at RDCs: stock above 90 days since last GR (GOLD.INV_SLOC_AGEING), Fresh / GRT bins (SILVER.V_DC_BIN_STOCK_CLASS_SNAP,
  --    qty valued at the RDC's 0001 article rate)
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS, M9, M10)
    with rdc as (select column1 w, column2 nm from values ('DH24', 'RDC-1 Farukhnagar'), ('DW01', 'RDC-2 Kolkata'), ('DK04', 'RDC-3 Karnataka')),
    -- APP + GM only (2026-12-07): the ageing table also holds consumables at ~Rs 0.08 a piece (tags, labels), which put
    -- 319 L pcs "above 90 days" against 168 L pcs of RDC stock
    pr as (select ltrim(matnr, '0') m, max(seg) seg from V2RETAIL.GOLD.DIM_PRODUCT_V2 group by 1),
    ad as (select max(closing_date) d from V2RETAIL.GOLD.INV_SLOC_AGEING where closing_date <= :asof),
    ag as (select a.werks w, sum(iff(a.aging_slab in ('91_180', '181_365', '365+'), a.cl_stk_val, 0)) v90,
                  sum(iff(a.aging_slab in ('91_180', '181_365', '365+'), a.cl_stk_qty, 0)) q90
           from V2RETAIL.GOLD.INV_SLOC_AGEING a join ad on a.closing_date = ad.d join pr on pr.m = ltrim(a.article, '0') and pr.seg in ('APP', 'GM')
           where a.werks in ('DH24', 'DW01', 'DK04') and a.lgort <> '0044' group by 1),
    -- RDC total = the company stock basis (PULSE.CEO_STOCK, DC rows), so the RDC row ties to Inventory > Company > RDCs
    tot as (select ST_CD w, sum(VAL) v, sum(QTY) q from table(V2RETAIL.PULSE.CEO_STOCK(:asof)) where GRP = 'DC' group by 1),
    rate as (select st_cd w, ltrim(matnr, '0') art, sum(stk_val) / nullif(sum(stk_qty), 0) r from V2RETAIL.PULSE.V_CEO_DW_STOCK
             where stock_date = :asof and st_cd in ('DH24', 'DW01', 'DK04') and sloc = '0001' and stk_qty > 0 group by 1, 2),
    sd as (select max(snap_date) d from V2RETAIL.SILVER.V_DC_BIN_STOCK_CLASS_SNAP where snap_date <= :asof),
    cl as (select c.werks w, c.stk_status s, sum(c.qty_total) q, sum(c.qty_total * r.r) v
           from V2RETAIL.SILVER.V_DC_BIN_STOCK_CLASS_SNAP c join sd on c.snap_date = sd.d
           left join rate r on r.w = c.werks and r.art = ltrim(c.article, '0')
           where c.werks in ('DH24', 'DW01', 'DK04') and c.stk_status in ('FRESH STK', 'GRT STK') and c.seg in ('APP', 'GM') group by 1, 2)
    -- M1/M2 above 90 days (an age cut across all bins), M3..M6 fresh / GRT bins, M7/M8 RDC total, M9/M10 other bins = total - fresh - GRT
    select :asof, 'RDC', 'TD', rdc.w, rdc.nm, null, null,
           ag.v90, ag.q90, max(iff(cl.s = 'FRESH STK', cl.q, null)), max(iff(cl.s = 'FRESH STK', cl.v, null)),
           max(iff(cl.s = 'GRT STK', cl.q, null)), max(iff(cl.s = 'GRT STK', cl.v, null)), tot.v, tot.q, '',
           tot.v - nvl(max(iff(cl.s = 'FRESH STK', cl.v, null)), 0) - nvl(max(iff(cl.s = 'GRT STK', cl.v, null)), 0),
           tot.q - nvl(max(iff(cl.s = 'FRESH STK', cl.q, null)), 0) - nvl(max(iff(cl.s = 'GRT STK', cl.q, null)), 0)
    from rdc left join ag on ag.w = rdc.w left join cl on cl.w = rdc.w left join tot on tot.w = rdc.w
    group by rdc.w, rdc.nm, ag.v90, ag.q90, tot.v, tot.q;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, PCT)
    select :asof, 'INV_RDC', 'AGE90', 'TD', count_if(M1 > 0), sum(M1), sum(M2), sum(M1) / nullif(sum(M7), 0) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'RDC'
    union all select :asof, 'INV_RDC', 'FRESH', 'TD', count_if(M3 > 0), sum(M4), sum(M3), sum(M4) / nullif(sum(M7), 0) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'RDC'
    union all select :asof, 'INV_RDC', 'GRT', 'TD', count_if(M5 > 0), sum(M6), sum(M5), sum(M6) / nullif(sum(M7), 0) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'RDC'
    union all select :asof, 'INV_RDC', 'OTHER', 'TD', count_if(M9 <> 0), sum(M9), sum(M10), sum(M9) / nullif(sum(M7), 0) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'RDC'
    union all select :asof, 'INV_RDC', 'ALL', 'TD', count_if(M7 <> 0), sum(M7), sum(M8), 1 from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'RDC';
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'inv_rdc', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'inv_rdc', 'FAILED', :e);
  end;

  -- 6. INVENTORY at hubs: HUs received at the hub and not yet dispatched (GOLD.HUB_PRD_HU_ART_DAILY; PUR_DATE = the day closed, snapshot taken 05:45 the next morning), ageing > 15 days
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS)
    with sd as (select max(pur_date) d from V2RETAIL.GOLD.HUB_PRD_HU_ART_DAILY where pur_date <= :asof),
    h as (select hub, max(hub_name) hub_name, hu, max(aging) aging, sum(value) v, sum(qty) q
          from V2RETAIL.GOLD.HUB_PRD_HU_ART_DAILY, sd where pur_date = sd.d group by 1, 3)
    select :asof, 'HUB', 'TD', hub, max(hub_name), null, null, sum(v), count(*), sum(iff(aging > 15, v, 0)), count_if(aging > 15), max(aging), sum(q),
           sum(iff(aging > 15, q, 0)), null, iff(count_if(aging > 15) > 0, 'INV_HUB:GT15', '')
    from h group by hub;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, PCT)
    select :asof, 'INV_HUB', 'GT15', 'TD', sum(M4), sum(M3), sum(M7), sum(M3) / nullif(sum(M1), 0) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'HUB'
    union all select :asof, 'INV_HUB', 'ALL', 'TD', sum(M2), sum(M1), sum(M6), null from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'HUB';
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'inv_hub', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'inv_hub', 'FAILED', :e);
  end;

  -- 7. In-transit up (towards stores) / down (back to hubs / RDCs): live HU list PULSE.V_CO_INTRANSIT_HU; overageing = more than 3 days
  if (live) then
    begin
      insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS)
      with h as (select g_father, father_int, hu, max(aging_days) age, sum(value) v from V2RETAIL.PULSE.V_CO_INTRANSIT_HU
                 where g_father in ('INTRANSIT-UP', 'INTRANSIT-DN') group by 1, 2, 3)
      select :asof, iff(g_father = 'INTRANSIT-UP', 'ITUP', 'ITDN'), 'TD', father_int, replace(father_int, 'IN TRANSIT: ', ''), g_father, null,
             count(*), sum(v), count_if(age > 3), sum(iff(age > 3, v, 0)), max(age), null, null, null, ''
      from h group by g_father, father_int;

      insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL)
      select :asof, iff(ENT_TYPE = 'ITUP', 'INV_ITUP', 'INV_ITDN'), 'ALL', 'TD', sum(M1), sum(M2) from V2RETAIL.PULSE.CEO_CKPT_DRILL
       where AS_OF = :asof and ENT_TYPE in ('ITUP', 'ITDN') group by ENT_TYPE
      union all select :asof, iff(ENT_TYPE = 'ITUP', 'INV_ITUP', 'INV_ITDN'), 'GT3', 'TD', sum(M3), sum(M4) from V2RETAIL.PULSE.CEO_CKPT_DRILL
       where AS_OF = :asof and ENT_TYPE in ('ITUP', 'ITDN') group by ENT_TYPE;
      ok := ok + 1;
      insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'intransit', 'OK');
    exception when other then
      e := sqlerrm; bad := bad + 1;
      insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'intransit', 'FAILED', :e);
    end;

    -- 8. OTB (GOLD.PRPO_OTB, adjusted OTB in pcs): current month and future months, by division
    begin
      insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS)
      with cm as (select date_trunc('month', convert_timezone('Asia/Kolkata', current_timestamp())::date) m)
      select :asof, 'OTBDIV', 'TD', div, div, null, null,
             sum(iff(month_start = cm.m, otb_adj, 0)), sum(iff(month_start > cm.m, otb_adj, 0)),
             sum(iff(month_start = cm.m and otb_adj < 0, otb_adj, 0)), sum(iff(month_start > cm.m and otb_adj < 0, otb_adj, 0)),
             sum(iff(month_start = cm.m, budget, 0)), sum(iff(month_start > cm.m, budget, 0)),
             count(distinct iff(month_start > cm.m, month_start, null)), null, ''
      from V2RETAIL.GOLD.PRPO_OTB, cm where month_start >= cm.m group by div;

      insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, QTY, BGT)
      select :asof, 'OTB', 'CUR', 'TD', count_if(M1 < 0), sum(M1), sum(M5) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'OTBDIV'
      union all select :asof, 'OTB', 'FUT', 'TD', count_if(M2 < 0), sum(M2), sum(M6) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'OTBDIV';
      -- GRC against PR (2026-12-07), PO Wise rule: per category-month GRC counts only up to its PR (the plan BUDGET pcs of GOLD.PRPO_OTB),
      -- receipts above PR show separately as over. PCT = achievement, NOTE = expected share pro-rata to the day, N = categories more
      -- than the GRC_BEHIND setting behind that pace. One cell per division and one for the company ('CUR').
      insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, NOTE)
      with c as (select div, maj_cat, sum(budget) b, sum(grc) g from V2RETAIL.GOLD.PRPO_OTB where month_start = :ms group by 1, 2 having sum(budget) > 0),
      e as (select day(:asof) / day(last_day(:asof)) x,
                   coalesce((select VAL from V2RETAIL.PULSE.CEO_CKPT_SETTING where KEY = 'GRC_BEHIND'), 0.10) gap)
      select :asof, 'GRCPR', 'CUR', 'TD', count_if(least(g, b) / b < e.x - e.gap), sum(least(g, b)), sum(greatest(g - b, 0)), sum(b),
             sum(least(g, b)) / nullif(sum(b), 0), to_varchar(round(e.x, 4)) from c, e group by e.x
      union all
      select :asof, 'GRCPR', div, 'TD', count_if(least(g, b) / b < e.x - e.gap), sum(least(g, b)), sum(greatest(g - b, 0)), sum(b),
             sum(least(g, b)) / nullif(sum(b), 0), to_varchar(round(e.x, 4)) from c, e group by div, e.x;
      -- GRCPRMC (Phase 3): the categories behind those cells, same grain (division + major category). M1 PR pcs, M2 GRC pcs capped
      -- at PR, M3 achievement, M4 over PR, M5 PO pcs, M6 pro-rata pace. FLAGS: GRCPR:<DIV> (division tile), GRCPR:BEHIND and
      -- GRCPR:BH_<DIV> (more than GRC_BEHIND points behind pace = the cell's N). Division codes cleaned to A-Z, 0-9, _.
      insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, FLAGS)
      with c as (select div, maj_cat, max(sub_div) sd, sum(budget) b, sum(grc) g, sum(po) po from V2RETAIL.GOLD.PRPO_OTB where month_start = :ms
                 group by 1, 2 having sum(budget) > 0),
      e as (select day(:asof) / day(last_day(:asof)) x,
                   coalesce((select VAL from V2RETAIL.PULSE.CEO_CKPT_SETTING where KEY = 'GRC_BEHIND'), 0.10) gap)
      select :asof, 'GRCPRMC', 'TD', maj_cat, maj_cat, div, sd, b, least(g, b), least(g, b) / b, greatest(g - b, 0), po, e.x,
             'GRCPR:' || regexp_replace(upper(div), '[^A-Z0-9_]', '')
             || iff(least(g, b) / b < e.x - e.gap, ',GRCPR:BEHIND,GRCPR:BH_' || regexp_replace(upper(div), '[^A-Z0-9_]', ''), '')
      from c, e;
      ok := ok + 1;
      insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'otb', 'OK');
    exception when other then
      e := sqlerrm; bad := bad + 1;
      insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'otb', 'FAILED', :e);
    end;

    -- 9. FLOOR PENDING at the RDCs: gate entry done but GRC pending (GOLD.GE_GRC_PENDING, invoice value per gate entry),
    --    and GRC done but put-away pending (PULSE.V_WM_GRC_VS_PUTAWAY_LINES, pcs valued at the RDC 0001 article rate)
    begin
      insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, PCT)
      with ge as (select rdc_code w, gate_entry_no g, max(ge_invoice_value) v, max(ge_invoice_qty) q, max(pending_days) d
                  from V2RETAIL.GOLD.GE_GRC_PENDING group by 1, 2),
      rdc as (select column1 w from values ('DH24'), ('DW01'), ('DK04'))
      select :asof, 'FLOOR_GE', rdc.w, 'TD', count(ge.g), sum(ge.v), sum(ge.q), max(ge.d) from rdc left join ge on ge.w = rdc.w group by rdc.w
      union all select :asof, 'FLOOR_GE', 'CO', 'TD', count(*), sum(v), sum(q), max(d) from ge;

      insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, PCT)
      with p as (select plant w, ltrim(article, '0') art, sum(pending_qty) q, count(distinct pending_crate_key) c, max(ageing_days) d
                 from V2RETAIL.PULSE.V_WM_GRC_VS_PUTAWAY_LINES where crate_status = 'PENDING' group by 1, 2),
      rate as (select st_cd w, ltrim(matnr, '0') art, sum(stk_val) / nullif(sum(stk_qty), 0) r from V2RETAIL.PULSE.V_CEO_DW_STOCK
               where stock_date = :asof and st_cd in ('DH24', 'DW01', 'DK04') and sloc = '0001' and stk_qty > 0 group by 1, 2),
      x as (select p.w, sum(p.c) c, sum(p.q * r.r) v, sum(p.q) q, max(p.d) d from p left join rate r on r.w = p.w and r.art = p.art group by 1),
      rdc as (select column1 w from values ('DH24'), ('DW01'), ('DK04'))
      select :asof, 'FLOOR_PA', rdc.w, 'TD', x.c, x.v, x.q, x.d from rdc left join x on x.w = rdc.w
      union all select :asof, 'FLOOR_PA', 'CO', 'TD', sum(c), sum(v), sum(q), max(d) from x;

      -- Phase 3 detail windows (2026-12-07): the gate entries and the put-away POs behind the two floor rows. One row per gate
      -- entry (so the tile count = the rows); put-away is one row per RDC + PO (20k crates is too long a list), crates summed
      -- the same way as the cell. FLAGS 'FLOOR_GE:<RDC>' / 'FLOOR_PA:<RDC>' filter the per-RDC tiles.
      -- FLOORGE: M1 invoice value, M2 invoice qty, M3 days pending, M4 crates scanned, M5 PO pending value, M6 POs, M7 gate-entry date (yyyymmdd)
      insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, FLAGS)
      select :asof, 'FLOORGE', 'TD', gate_entry_no, max(vendor_name) || ' (' || max(ltrim(vendor_code, '0')) || ')', rdc_code, max(po_no),
             max(ge_invoice_value), max(ge_invoice_qty), max(pending_days), max(crates_scanned), sum(pending_value), count(distinct po_no),
             max(to_number(to_char(gate_entry_date, 'YYYYMMDD'))), 'FLOOR_GE:' || rdc_code
      from V2RETAIL.GOLD.GE_GRC_PENDING where rdc_code in ('DH24', 'DW01', 'DK04') group by gate_entry_no, rdc_code;
      -- FLOORPA: M1 value, M2 pcs, M3 oldest days, M4 crates, M5 articles
      insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, FLAGS)
      with p as (select plant w, coalesce(nullif(trim(po_no), ''), 'NO PO') po, ltrim(article, '0') art, sum(pending_qty) q,
                        count(distinct pending_crate_key) c, max(ageing_days) d
                 from V2RETAIL.PULSE.V_WM_GRC_VS_PUTAWAY_LINES where crate_status = 'PENDING' group by 1, 2, 3),
      rate as (select st_cd w, ltrim(matnr, '0') art, sum(stk_val) / nullif(sum(stk_qty), 0) r from V2RETAIL.PULSE.V_CEO_DW_STOCK
               where stock_date = :asof and st_cd in ('DH24', 'DW01', 'DK04') and sloc = '0001' and stk_qty > 0 group by 1, 2),
      x as (select p.w, p.po, sum(p.c) c, sum(p.q * r.r) v, sum(p.q) q, max(p.d) d, count(distinct p.art) a
            from p left join rate r on r.w = p.w and r.art = p.art group by 1, 2),
      vd as (select ebeln, max(ltrim(lifnr, '0')) lifnr from V2RETAIL.MIS_REPORTS.PO_DELPERF_LINES group by 1),
      vn as (select ltrim(lifnr, '0') lifnr, max(name1) nm from V2RETAIL.BRONZE.LFA1 group by 1)
      select :asof, 'FLOORPA', 'TD', x.po, nvl(vn.nm || ' (' || vd.lifnr || ')', vd.lifnr), x.w, null, x.v, x.q, x.d, x.c, x.a, 'FLOOR_PA:' || x.w
      from x left join vd on vd.ebeln = x.po left join vn on vn.lifnr = vd.lifnr where x.w in ('DH24', 'DW01', 'DK04');
      ok := ok + 1;
      insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'floor', 'OK');
    exception when other then
      e := sqlerrm; bad := bad + 1;
      insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'floor', 'FAILED', :e);
    end;
  end if;

  -- 10. ALLOCATION (ARS approved sessions, BRONZE.ALC_ARS_BATCH_SUMMARY ship qty; session date = first 8 chars of SESSION_ID)
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS)
    with b as (select to_date(left(session_id, 8), 'YYYYMMDD') d, session_id, div, ship_qty, hold_qty, opt_count
               from V2RETAIL.BRONZE.ALC_ARS_BATCH_SUMMARY where try_to_date(left(session_id, 8), 'YYYYMMDD') between :fys and :asof)
    -- M1/M3/M5 day, M2/M4/M6 month to date, M7/M8 year to date (ship pcs / sessions; YTD added 2026-12-07)
    select :asof, 'ALCDIV', 'TD', div, div, null, null, sum(iff(d = :asof, ship_qty, 0)), sum(iff(d >= :ms, ship_qty, 0)), sum(iff(d = :asof, hold_qty, 0)),
           sum(iff(d >= :ms, hold_qty, 0)), count(distinct iff(d = :asof, session_id, null)), count(distinct iff(d >= :ms, session_id, null)),
           sum(ship_qty), count(distinct session_id), ''
    from b group by div;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, QTY)
    select :asof, 'ALLOC', 'YD', 'TD', max(M5), sum(M1) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'ALCDIV'
    union all select :asof, 'ALLOC', 'MTD', 'TD', max(M6), sum(M2) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'ALCDIV'
    union all select :asof, 'ALLOC', 'YTD', 'TD', max(M8), sum(M7) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'ALCDIV';
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'allocation', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'allocation', 'FAILED', :e);
  end;

  -- 11. PO value raised (merchandise POs ZMNB to the RDCs, deleted lines out) vs budget (PRPO_OTB budget pcs x last-12-month PO rate, pro-rated)
  --     and GRC value (MIS_REPORTS.PO_DELPERF_GR on those PO lines)
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS)
    with pm as (select ltrim(to_varchar(article_number), '0') art, max(major_category_description) mc from V2RETAIL.SILVER.VW_PRODUCT_MASTER group by 1),
    rate as (select pm.mc maj_cat, sum(l.po_val) / nullif(sum(l.po_qty), 0) rate
             from V2RETAIL.MIS_REPORTS.PO_DELPERF_LINES l join pm on pm.art = ltrim(l.matnr, '0')
             where l.bsart = 'ZMNB' and l.werks in ('DH24', 'DW01', 'DK04') and nvl(trim(l.loekz), '') = '' and l.po_qty > 0
               and l.bedat between to_char(dateadd(year, -1, :asof), 'YYYYMMDD') and to_char(:asof, 'YYYYMMDD') group by 1),
    bud as (select o.div, sum(o.budget * r.rate) bv from V2RETAIL.GOLD.PRPO_OTB o join rate r on r.maj_cat = o.maj_cat
            where o.month_start = :ms group by 1),
    act as (select l.div, sum(iff(l.bedat = to_char(:asof, 'YYYYMMDD'), l.po_val, 0)) td, sum(iff(l.bedat >= to_char(:ms, 'YYYYMMDD'), l.po_val, 0)) mtd,
                   sum(l.po_val) ytd
            from V2RETAIL.MIS_REPORTS.PO_DELPERF_LINES l
            where l.bsart = 'ZMNB' and l.werks in ('DH24', 'DW01', 'DK04') and nvl(trim(l.loekz), '') = ''
              and l.bedat between to_char(:fys, 'YYYYMMDD') and to_char(:asof, 'YYYYMMDD') group by 1)
    -- M6 = PO raised year to date (no budget: the OTB plan holds only the current and future months)
    select :asof, 'PODIV', 'TD', coalesce(act.div, bud.div), coalesce(act.div, bud.div), null, null,
           nvl(act.td, 0), bud.bv / day(last_day(:asof)), nvl(act.mtd, 0), bud.bv * day(:asof) / day(last_day(:asof)), bud.bv, nvl(act.ytd, 0), null, null, ''
    from act full join bud on bud.div = act.div;

    -- 2026-12-07: POs are raised in lumps early in the month, so a day-by-day pro-rated budget read 474% on 4-Dec. Both tiles now
    -- compare with the WHOLE month's budget (BGT = month budget, PCT = share of it used); M2 / M4 keep the pro-rated figures for the drill.
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, VAL, BGT, PCT)
    select :asof, 'PO', 'TD', 'TD', sum(M1), sum(M5), sum(M1) / nullif(sum(M5), 0) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'PODIV'
    union all select :asof, 'PO', 'MTD', 'TD', sum(M3), sum(M5), sum(M3) / nullif(sum(M5), 0) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'PODIV'
    union all select :asof, 'PO', 'YTD', 'TD', sum(M6), null, null from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'PODIV';

    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS)
    with l as (select distinct ebeln, ebelp, div from V2RETAIL.MIS_REPORTS.PO_DELPERF_LINES
               where bsart = 'ZMNB' and werks in ('DH24', 'DW01', 'DK04')),
    g as (select l.div, sum(iff(g.budat = :asof, g.val, 0)) vtd, sum(iff(g.budat = :asof, g.qty, 0)) qtd,
                 sum(iff(g.budat >= :ms, g.val, 0)) vmtd, sum(iff(g.budat >= :ms, g.qty, 0)) qmtd,
                 count(distinct iff(g.budat = :asof, g.ebeln, null)) ptd, count(distinct iff(g.budat >= :ms, g.ebeln, null)) pmtd,
                 sum(g.val) vytd, sum(g.qty) qytd
          from V2RETAIL.MIS_REPORTS.PO_DELPERF_GR g join l on l.ebeln = g.ebeln and l.ebelp = g.ebelp
          where g.budat between :fys and :asof group by 1)
    -- M7 / M8 = GRC value / pcs year to date (added 2026-12-07)
    select :asof, 'GRCDIV', 'TD', div, div, null, null, vtd, qtd, vmtd, qmtd, ptd, pmtd, vytd, qytd, '' from g;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY)
    select :asof, 'GRC', 'TD', 'TD', sum(M5), sum(M1), sum(M2) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'GRCDIV'
    union all select :asof, 'GRC', 'MTD', 'TD', sum(M6), sum(M3), sum(M4) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'GRCDIV'
    union all select :asof, 'GRC', 'YTD', 'TD', null, sum(M7), sum(M8) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'GRCDIV';
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'po_grc', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'po_grc', 'FAILED', :e);
  end;

  -- 12. FUNDS: creditors overdue as of the day (open vendor items BSIK + items cleared after the day BSAK, recon GL 132*;
  --     same rule as the CEO Command Centre's fa_overdue). The month / week fund outlook is entered by Finance in V2Pulse.
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS)
    with oi as (
      select lifnr, shkzg, dmbtr, budat, zterm, zbd1t from V2RETAIL.BRONZE.BSIK
       where bukrs = '1100' and blart <> 'RF' and hkont like '132%' and hkont not in ('1320000011', '1320000012', '1320000014', '1320000170')
         and budat <= to_char(:asof, 'YYYYMMDD')
      union all
      -- BSAK dates now arrive as 'YYYY-MM-DD HH24:MI:SS' text (BSIK still 'YYYYMMDD'); comparing them as text dropped every
      -- cleared item since then. Parse both shapes and hand BUDAT on as 'YYYYMMDD' (fixed 2026-12-07).
      select lifnr, shkzg, dmbtr, to_char(coalesce(try_to_date(budat, 'YYYYMMDD'), try_to_date(left(budat, 10), 'YYYY-MM-DD')), 'YYYYMMDD'), zterm, zbd1t
        from V2RETAIL.BRONZE.BSAK
       where bukrs = '1100' and blart <> 'RF' and hkont like '132%' and hkont not in ('1320000011', '1320000012', '1320000014', '1320000170')
         and coalesce(try_to_date(budat, 'YYYYMMDD'), try_to_date(left(budat, 10), 'YYYY-MM-DD')) <= :asof
         and coalesce(try_to_date(augdt, 'YYYYMMDD'), try_to_date(left(augdt, 10), 'YYYY-MM-DD')) > :asof),
    x as (select iff(left(ltrim(lifnr, '0'), 1) = '2', 'TRADING', 'NON_TRADING') seg, iff(shkzg = 'H', 1, -1) * try_to_decimal(dmbtr, 23, 2) amt,
                 iff(coalesce(zterm, '') <> '', datediff(day, dateadd(day, coalesce(try_to_number(zbd1t), 0), try_to_date(budat, 'YYYYMMDD')), :asof), null) dod
          from oi)
    select :asof, 'FUNDOD', 'TD', seg, initcap(replace(seg, '_', '-')), null, null, sum(amt), sum(iff(dod > 0, amt, 0)),
           count_if(dod > 0 and amt > 0), sum(iff(dod > 0 and amt > 0, amt * dod, 0)) / nullif(sum(iff(dod > 0 and amt > 0, amt, 0)), 0),
           sum(iff(dod between 1 and 30, amt, 0)), sum(iff(dod between 31 and 60, amt, 0)), sum(iff(dod between 61 and 90, amt, 0)), sum(iff(dod > 90, amt, 0)), ''
    from x group by seg;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, BGT, PCT)
    select :asof, 'FUND_OD', ENT_CODE, 'TD', M3, M2, M1, M4 from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'FUNDOD'
    union all select :asof, 'FUND_OD', 'ALL', 'TD', sum(M3), sum(M2), sum(M1), null from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'FUNDOD';
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'funds_overdue', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'funds_overdue', 'FAILED', :e);
  end;

  -- 13. EXPENDITURE: stores in the ABP rent / power & fuel plan for the month with no bill booked in SAP for that month
  --     (ACDOCA, GL groups 01 RENT / 04 POWER & FUEL of BRONZE.PNL_GL_MAP, profit centre = store, net amount > 0, posting date in the month)
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS, ST_GRP)
    with sg as (select upper(trim(st_cd)) st, case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                  when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    gl as (select gl_account, iff(group_gl = '01 RENT', 'RENT', 'POW') k from V2RETAIL.BRONZE.PNL_GL_MAP where group_gl in ('01 RENT', '04 POWER & FUEL')),
    post as (select gl.k, a.prctr st, date_trunc('month', try_to_date(a.budat, 'YYYYMMDD')) mo,
                    sum(case when right(a.hsl, 1) = '-' then -try_to_decimal(left(a.hsl, length(a.hsl) - 1), 18, 2) else try_to_decimal(a.hsl, 18, 2) end) amt
             from V2RETAIL.BRONZE.ACDOCA a join gl on gl.gl_account = a.racct
             where a.rldnr = '0L' and a.rbukrs = '1100' and a.budat between to_char(:lms, 'YYYYMMDD') and to_char(:asof, 'YYYYMMDD') group by 1, 2, 3),
    pl as (select 'RENT' k, loc_cd st, max(loc_nm) nm, max(zone) z, max(reg) r, month_date mo, sum(finance_bgt_fy_2026_27) * 100000 b
             from V2RETAIL.GOLD.RPT_RENTPLAN_PLAN where upper(st_typ) = 'STORE' and month_date in (:ms, :lms) and nvl(finance_bgt_fy_2026_27, 0) > 0 group by 1, 2, 6
             union all
             select 'POW', loc_cd, max(loc_nm), max(zone), max(reg), month_date, sum(finance_bgt_fy_2026_27) * 100000
             from V2RETAIL.GOLD.RPT_POWFUEL_PLAN where upper(st_typ) = 'STORE' and month_date in (:ms, :lms) and nvl(finance_bgt_fy_2026_27, 0) > 0 group by 1, 2, 6),
    miss as (select p.*, iff(p.mo = :ms, 'CUR', 'LM') per from pl p left join post on post.k = p.k and post.st = p.st and post.mo = p.mo
             where nvl(post.amt, 0) <= 0)
    -- plan amounts are in Rs lakh: M1..M4 in rupees
    select :asof, 'EXP', 'TD', miss.st, max(nm), max(z), max(r),
           sum(iff(k = 'RENT' and per = 'CUR', b, 0)), sum(iff(k = 'RENT' and per = 'LM', b, 0)),
           sum(iff(k = 'POW' and per = 'CUR', b, 0)), sum(iff(k = 'POW' and per = 'LM', b, 0)), null, null, null, null,
           listagg(iff(k = 'RENT', 'EXP_RENT:', 'EXP_POW:') || per, ','), coalesce(max(sg.g), 'OTHER')
    from miss left join sg on sg.st = upper(trim(miss.st)) group by miss.st;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, BGT, ST_GRP)
    with d as (select d.*, iff(k.k = 'ALL', 'ALL', d.ST_GRP) g from V2RETAIL.PULSE.CEO_CKPT_DRILL d, (select 'ALL' k union all select 'BY') k
               where d.AS_OF = :asof and d.ENT_TYPE = 'EXP' and (k.k = 'ALL' or d.ST_GRP in ('OLD', 'NEW', 'UPC')))
    select :asof, split_part(t.value, ':', 1), split_part(t.value, ':', 2), 'TD', count(*),
           sum(case t.value when 'EXP_RENT:CUR' then M1 when 'EXP_RENT:LM' then M2 when 'EXP_POW:CUR' then M3 else M4 end), d.g
    from d, lateral split_to_table(d.FLAGS, ',') t where t.value <> '' group by 2, 3, d.g;
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'expenditure', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'expenditure', 'FAILED', :e);
  end;

  -- 15. SUMMARY STRIP + NEEDS ATTENTION (Phase 2 of the CMD change report, 2026-12-07). Everything lands as extra cells so the
  --     page API needs no change: CFG (settings), LYS (last-year sale / GM), TOPMC (best-selling major categories with LY growth),
  --     STR (stock ÷ cost of goods sold per day = days), STHRU (sell-through by season), STORES (trading / opened / pipeline),
  --     TREND (30 daily values per headline, NOTE = 'date:value,...'), ATTN (rule-generated attention items).
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, PCT, NOTE)
    select :asof, 'CFG', KEY, 'TD', VAL, OWNER from V2RETAIL.PULSE.CEO_CKPT_SETTING;

    -- LYS: last-year sale and GM on the same calendar days (GOLD.MIS_STORE_DAY.LY_SALE_V / LY_GM_V), all stores and per status.
    -- VAL LY sale, BGT LY GM, QTY TY pcs, N stores with LY sale.
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, BGT, QTY, ST_GRP)
    with per as (select 'TD' p, :asof f, :asof t union all select 'L7D', dateadd(day, -6, :asof), :asof
                 union all select 'MTD', :ms, :asof union all select 'YTD', :fys, :asof),
    sg as (select upper(trim(st_cd)) st, case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                  when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    d as (select upper(trim(store_code)) st, sales_date dt, sum(ly_sale_v) ly, sum(ly_gm_v) lygm, sum(sale_q) q
          from V2RETAIL.GOLD.MIS_STORE_DAY where sales_date between :fys and :asof group by 1, 2),
    x as (select per.p, iff(k.k = 'ALL', 'ALL', coalesce(sg.g, 'OTHER')) g, d.st, d.ly, d.lygm, d.q
          from per join d on d.dt between per.f and per.t left join sg on sg.st = d.st, (select 'ALL' k union all select 'BY') k
          where k.k = 'ALL' or sg.g in ('OLD', 'NEW', 'UPC'))
    select :asof, 'LYS', 'ALL', p, count(distinct iff(ly > 0, st, null)), sum(ly), sum(lygm), sum(q), g from x group by p, g;

    -- TOPMC: the ten best-selling major categories (APP + GM, article-level day-wise sale) per period, with sale on the same calendar
    -- days last year. CELL_CODE = rank, VAL sale, BGT LY sale, QTY GM, PCT GM %, NOTE = 'MAJ_CAT|DIV'.
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, VAL, BGT, QTY, PCT, NOTE)
    with per as (select 'TD' p, :asof f, :asof t union all select 'MTD', :ms, :asof union all select 'YTD', :fys, :asof),
    pr as (select ltrim(matnr, '0') m, max(maj_cat) mc, max(div) dv from V2RETAIL.GOLD.DIM_PRODUCT_V2 group by 1),
    s0 as (select s.dt, coalesce(pr.mc, 'UNMAPPED') mc, max(coalesce(pr.dv, '')) dv, sum(s.sale_v) v, sum(s.gm_v) gm
           from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE s left join pr on pr.m = ltrim(s.article_number::varchar, '0')
           where s.dt between dateadd(year, -1, :fys) and :asof and s.seg in ('APP', 'GM') group by 1, 2),
    x as (select per.p, s0.mc, max(s0.dv) dv, sum(iff(s0.dt between per.f and per.t, s0.v, 0)) v, sum(iff(s0.dt between per.f and per.t, s0.gm, 0)) gm,
                 sum(iff(s0.dt between dateadd(year, -1, per.f) and dateadd(year, -1, per.t), s0.v, 0)) ly
          from per join s0 on s0.dt between dateadd(year, -1, per.f) and per.t group by 1, 2),
    r as (select x.*, row_number() over (partition by p order by v desc) rk from x where v > 0)
    select :asof, 'TOPMC', lpad(rk, 2, '0'), p, v, ly, gm, gm / nullif(v, 0), mc || '|' || dv from r where rk <= 10;

    -- STR in days (lower is better) = stock at cost ÷ cost of goods sold per day over the last 30 days (sale − GM, GOLD.MIS_STORE_DAY).
    -- 'CO' company stock vs all stores' sale; 'STORES' store stock vs store sale, per status. VAL stock, BGT COGS per day, PCT days.
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, VAL, BGT, PCT, ST_GRP)
    with sg as (select upper(trim(st_cd)) st, case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                  when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    cg as (select iff(k.k = 'ALL', 'ALL', coalesce(sg.g, 'OTHER')) g, sum(m.sale_v - m.gm_v) / 30 c
           from V2RETAIL.GOLD.MIS_STORE_DAY m left join sg on sg.st = upper(trim(m.store_code)), (select 'ALL' k union all select 'BY') k
           where m.sales_date between dateadd(day, -29, :asof) and :asof and (k.k = 'ALL' or sg.g in ('OLD', 'NEW', 'UPC')) group by 1),
    st as (select nvl(ST_GRP, 'ALL') g, ROW_CODE r, VAL v from V2RETAIL.PULSE.CEO_CKPT_CELL
           where AS_OF = :asof and PERIOD = 'TD' and CELL_CODE = 'ALL' and ROW_CODE in ('INV_CO', 'INV_STSL'))
    select :asof, 'STR', iff(st.r = 'INV_CO', 'CO', 'STORES'), 'TD', st.v, cg.c, st.v / nullif(cg.c, 0), st.g
    from st join cg on cg.g = st.g;

    -- STHRU: sell-through by season = pcs sold in the period ÷ (pcs sold + closing stock pcs), APP + GM, from the season rows above.
    -- VAL sold pcs, QTY closing stock pcs, PCT sell-through.
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, VAL, QTY, PCT, ST_GRP)
    with s as (select ST_GRP g, PERIOD p, ENT_CODE ssn, sum(M2) q from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'SSNDIV' group by 1, 2, 3),
    k as (select ST_GRP g, ENT_CODE ssn, sum(M2) q from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'SSNSTK' group by 1, 2),
    j as (select s.g, s.p, s.ssn, s.q sold, nvl(k.q, 0) stk from s left join k on k.g = s.g and k.ssn = s.ssn)
    select :asof, 'STHRU', ssn, p, sold, stk, sold / nullif(sold + stk, 0), g from j
    union all select :asof, 'STHRU', 'ALL', p, sum(sold), sum(stk), sum(sold) / nullif(sum(sold) + sum(stk), 0), g from j group by g, p;

    -- STORES: trading on the day (sale > 0), opened this month / this year (GOLD.MIS_STORE_ATTR.OPENING_DATE), pipeline = UPC stores
    -- with no sale on the day. N = count; NOTE lists the codes opened this month.
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, NOTE)
    with t as (select upper(trim(store_code)) st, sum(sale_v) v from V2RETAIL.GOLD.MIS_STORE_DAY where sales_date = :asof group by 1 having sum(sale_v) > 0),
    o as (select upper(trim(store_code)) st, max(opening_date) od from V2RETAIL.GOLD.MIS_STORE_ATTR group by 1),
    u as (select upper(trim(st_cd)) st from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1 having max(upper(trim(old_new))) = 'UPC')
    select :asof, 'STORES', 'TRADING', 'TD', count(*), sum(v), null from t
    union all select :asof, 'STORES', 'OPENED_M', 'TD', count(*), null, listagg(st, ', ') within group (order by st) from o where od between :ms and :asof
    union all select :asof, 'STORES', 'OPENED_Y', 'TD', count(*), null, null from o where od between :fys and :asof
    union all select :asof, 'STORES', 'PIPELINE', 'TD', count(*), null, null from u where u.st not in (select st from t);

    -- TREND: the last 30 build days of each headline, read back from this table's own history (today's cells are already in).
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, NOTE)
    with k as (select column1 key, column2 r, column3 c, column4 p, column5 col from values
               ('SALE_TD', 'SALE_ST', 'ALL', 'TD', 'VAL'), ('ACH_MTD', 'SALE_ST', 'ALL', 'MTD', 'PCT'), ('SSG_MTD', 'SALE_ST', 'SSG', 'MTD', 'PCT'),
               ('PSF_MTD', 'SALE_PSF', 'ALL', 'MTD', 'PCT'), ('GM_MTD', 'MRG_ST', 'ALL', 'MTD', 'PCT'), ('STOCK', 'INV_CO', 'ALL', 'TD', 'VAL'),
               ('STR', 'STR', 'CO', 'TD', 'PCT'), ('FR', 'INV_FR', 'ALL', 'TD', 'PCT'), ('GRCPR', 'GRCPR', 'CUR', 'TD', 'PCT'),
               ('OTB', 'OTB', 'CUR', 'TD', 'QTY'), ('STHRU', 'STHRU', 'ALL', 'MTD', 'PCT'), ('OD', 'FUND_OD', 'TRADING', 'TD', 'VAL'),
               ('STORES', 'STORES', 'TRADING', 'TD', 'N'), ('TOPMC', 'TOPMC', '01', 'MTD', 'VAL'),
               -- Phase 3: one series per row, for the trend part of its detail window
               ('SD_ACH', 'SALE_SD', 'ALL', 'MTD', 'PCT'), ('SSN', 'SALE_SSN', 'ALL', 'MTD', 'VAL'), ('LT70', 'SALE_ST', 'LT70', 'MTD', 'N'),
               ('PSF_B1', 'SALE_PSF', 'B1', 'MTD', 'N'), ('MRGSD', 'MRG_SD', 'ALL', 'MTD', 'PCT'), ('GPPSF', 'GPPSF_SD', 'ALL', 'MTD', 'PCT'),
               ('SSNSTK', 'INV_SSN', 'ALL', 'TD', 'VAL'), ('STSTK', 'INV_STSL', 'ALL', 'TD', 'VAL'), ('V01', 'INV_STPD', 'V01GT2', 'TD', 'QTY'),
               ('FR80', 'INV_FR', 'LT80', 'TD', 'N'), ('RDC', 'INV_RDC', 'ALL', 'TD', 'VAL'), ('RDC90', 'INV_RDC', 'AGE90', 'TD', 'VAL'),
               ('HUB15', 'INV_HUB', 'GT15', 'TD', 'VAL'), ('ITUP3', 'INV_ITUP', 'GT3', 'TD', 'VAL'), ('ITDN3', 'INV_ITDN', 'GT3', 'TD', 'VAL'),
               ('CARDS', 'LOY', 'CARDS', 'MTD', 'N'), ('CSALE', 'CART_SALE', 'ALL', 'MTD', 'VAL'), ('ALC_MTD', 'ALLOC', 'MTD', 'TD', 'QTY'),
               ('PO_MTD', 'PO', 'MTD', 'TD', 'VAL'), ('GRC_MTD', 'GRC', 'MTD', 'TD', 'VAL'), ('FLGE', 'FLOOR_GE', 'CO', 'TD', 'VAL'),
               ('FLPA', 'FLOOR_PA', 'CO', 'TD', 'VAL'), ('ODALL', 'FUND_OD', 'ALL', 'TD', 'VAL'), ('EXPR', 'EXP_RENT', 'LM', 'TD', 'N'),
               ('EXPP', 'EXP_POW', 'LM', 'TD', 'N')),
    h as (select k.key, c.AS_OF d, max(case k.col when 'VAL' then c.VAL when 'PCT' then c.PCT when 'QTY' then c.QTY else c.N end) v
          from V2RETAIL.PULSE.CEO_CKPT_CELL c join k on c.ROW_CODE = k.r and c.CELL_CODE = k.c and c.PERIOD = k.p
          where c.AS_OF between dateadd(day, -29, :asof) and :asof and nvl(c.ST_GRP, 'ALL') = 'ALL' group by 1, 2)
    select :asof, 'TREND', key, 'TD', count(*), listagg(to_char(d, 'YYYY-MM-DD') || ':' || to_varchar(round(v, 4)), ',') within group (order by d)
    from h where v is not null group by key;

    -- TRENDM (Phase 3): 12 months + this month to date of store sale against the cockpit's store-day budget and last year
    -- (GOLD.MIS_STORE_DAY, same calendar days), per store status. NOTE = 'YYYY-MM:sale:budget:ly:gm,...' (blank = none).
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, NOTE, ST_GRP)
    with sg as (select upper(trim(st_cd)) st, case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                  else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    f as (select date_trunc('month', dateadd(month, -12, :asof)) f),
    u as (select date_trunc('month', sales_date) m, upper(trim(store_code)) st, sale_v s, gm_v gm, ly_sale_v l, 0 b
          from V2RETAIL.GOLD.MIS_STORE_DAY, f where sales_date between f.f and :asof
          union all select date_trunc('month', DT), ST_CD, 0, 0, 0, BGT from V2RETAIL.PULSE.CEO_CKPT_BGT_DAY, f where DT between f.f and :asof),
    x as (select m, coalesce(sg.g, 'OTHER') g, sum(s) s, sum(gm) gm, sum(l) l, sum(b) b from u left join sg on sg.st = u.st group by 1, 2),
    y as (select m, g, s, gm, l, b from x where g in ('OLD', 'NEW', 'UPC')
          union all select m, 'ALL', sum(s), sum(gm), sum(l), sum(b) from x group by m)
    select :asof, 'TRENDM', 'SALE', 'TD', count(*),
           listagg(to_char(m, 'YYYY-MM') || ':' || nvl(to_varchar(round(s)), '') || ':' || nvl(to_varchar(round(nullif(b, 0))), '') || ':'
                   || nvl(to_varchar(round(nullif(l, 0))), '') || ':' || nvl(to_varchar(round(gm)), ''), ',') within group (order by m), g
    from y group by g;

    -- ATTN: needs-attention items generated by rules (thresholds breached, a figure worse three days running, a required figure missing).
    -- CELL_CODE rule, VAL rupee impact (ranks the list), QTY days in a row the rule has fired (from yesterday's ATTN cell),
    -- NOTE = 'what|size|section|owner'. The page shows the top ten by VAL; "fund outlook not entered" is added by the page.
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, VAL, QTY, NOTE)
    with c as (select ROW_CODE r, CELL_CODE k, PERIOD p, N n, VAL v, QTY q, BGT b, PCT x, NOTE nt from V2RETAIL.PULSE.CEO_CKPT_CELL
               where AS_OF = :asof and nvl(ST_GRP, 'ALL') = 'ALL'),
    cfg as (select KEY, VAL, OWNER from V2RETAIL.PULSE.CEO_CKPT_SETTING),
    ms0 as (select VAL v from V2RETAIL.PULSE.CEO_CKPT_CELL where AS_OF = dateadd(day, -1, :ms) and ROW_CODE = 'FUND_OD' and CELL_CODE = 'TRADING' and PERIOD = 'TD'),
    rate as (select sum(po_val) / nullif(sum(po_qty), 0) r from V2RETAIL.MIS_REPORTS.PO_DELPERF_LINES
             where bsart = 'ZMNB' and werks in ('DH24', 'DW01', 'DK04') and nvl(trim(loekz), '') = '' and po_qty > 0
               and bedat between to_char(dateadd(year, -1, :asof), 'YYYYMMDD') and to_char(:asof, 'YYYYMMDD')),
    -- three-day worsening, read from the table's history: today worse than yesterday, worse than the day before, worse than the day before that
    hist as (select k.key, c2.AS_OF d, max(case k.col when 'PCT' then c2.PCT else c2.VAL end) v, max(k.dir) dir, max(k.lbl) lbl, max(k.sec) sec
             from V2RETAIL.PULSE.CEO_CKPT_CELL c2 join (select column1 key, column2 r, column3 cc, column4 p, column5 col, column6 dir, column7 lbl, column8 sec from values
                  ('ACH_MTD', 'SALE_ST', 'ALL', 'MTD', 'PCT', -1, 'Sale achievement MTD', 'Sale'),
                  ('GM_MTD', 'MRG_ST', 'ALL', 'MTD', 'PCT', -1, 'GM % MTD', 'Margin'),
                  ('FR', 'INV_FR', 'ALL', 'TD', 'PCT', -1, 'Store fill rate', 'Inventory'),
                  ('OD', 'FUND_OD', 'TRADING', 'TD', 'VAL', 1, 'Trading creditors overdue', 'Funds')) k
                  on c2.ROW_CODE = k.r and c2.CELL_CODE = k.cc and c2.PERIOD = k.p
             where c2.AS_OF between dateadd(day, -3, :asof) and :asof and nvl(c2.ST_GRP, 'ALL') = 'ALL' group by 1, 2),
    -- worse on each of the last three steps: sign(today − previous day) = the metric's bad direction, three times out of three
    worse as (select key, max(lbl) lbl, max(sec) sec, max_by(v, d) v0, min_by(v, d) v3, max(dir) dir
              from (select hist.*, lag(v) over (partition by key order by d) v1 from hist)
              group by key having count(v1) = 3 and count_if(sign(v - v1) = dir) = 3),
    -- today's scalars in one row (Snowflake cannot evaluate scalar subqueries inside the union below)
    s as (select max(iff(r = 'FUND_OD' and k = 'TRADING', v, null)) od,
                 max(iff(r = 'OTB' and k = 'CUR', q, null)) otbq, max(iff(r = 'OTB' and k = 'CUR', n, null)) otbn,
                 max(iff(r = 'GRCPR' and k = 'CUR', try_to_double(nt), null)) gx, max(iff(r = 'GRCPR' and k = 'CUR', b, null)) gb,
                 max(iff(r = 'GRCPR' and k = 'CUR', v, null)) gv, max(iff(r = 'GRCPR' and k = 'CUR', x, null)) gp, max(iff(r = 'GRCPR' and k = 'CUR', n, null)) gn,
                 max(iff(r = 'SALE_ST' and k = 'ALL' and p = 'MTD', v, null)) sale_mtd
          from c),
    cf as (select coalesce(max(iff(KEY = 'GRC_BEHIND', VAL, null)), 0.10) grc_behind, coalesce(max(iff(KEY = 'SALE_ACH_RED', VAL, null)), 0.95) ach_red,
                  coalesce(max(iff(KEY = 'GM_TARGET', VAL, null)), 0.30) gm_t from cfg),
    one as (select s.*, cf.*, (select max(v) from ms0) od0, (select max(r) from rate) rt from s, cf),
    rules as (
      select 'FUND_OD' k, od - od0 val, 'Trading creditors overdue rose since month start' what,
             'Up ₹' || to_varchar(round((od - od0) / 1e7, 2)) || ' Cr to ₹' || to_varchar(round(od / 1e7, 2)) || ' Cr' size, 'Funds' sec from one
      union all select 'OTB_OVER', -otbq * rt, 'OTB over-bought, current month',
             to_varchar(round(-otbq / 1e5, 2)) || ' L pcs, ' || to_varchar(otbn) || ' divisions', 'B&M' from one where otbq < 0
      union all select 'GRC_BEHIND', (gx * gb - gv) * rt, 'GRC behind PR pace, current month',
             to_varchar(round(gp * 100, 1)) || '% received vs ' || to_varchar(round(gx * 100, 1)) || '% pace; ' || to_varchar(gn) || ' categories behind', 'B&M'
             from one where gx - gp > grc_behind
      union all select 'HUB_GT15', v, 'Cartons at hubs over 15 days', to_varchar(n) || ' HUs, ₹' || to_varchar(round(v / 1e7, 2)) || ' Cr', 'Supply chain' from c where r = 'INV_HUB' and k = 'GT15' and v > 0
      union all select 'RDC_AGE90', v, 'RDC stock above 90 days', '₹' || to_varchar(round(v / 1e7, 2)) || ' Cr, ' || to_varchar(round(q / 1e5, 2)) || ' L pcs', 'Inventory' from c where r = 'INV_RDC' and k = 'AGE90' and v > 0
      union all select 'FR_LT80', v, 'Stores below 80% fill rate', to_varchar(n) || ' stores, ₹' || to_varchar(round(v / 1e7, 2)) || ' Cr short of MBQ', 'Inventory' from c where r = 'INV_FR' and k = 'LT80' and n > 0
      union all select 'ITDN_GT3', v, 'In-transit from stores over 3 days', to_varchar(n) || ' HUs, ₹' || to_varchar(round(v / 1e7, 2)) || ' Cr', 'Supply chain' from c where r = 'INV_ITDN' and k = 'GT3' and v > 0
      union all select 'ITUP_GT3', v, 'In-transit to stores over 3 days', to_varchar(n) || ' HUs, ₹' || to_varchar(round(v / 1e7, 2)) || ' Cr', 'Supply chain' from c where r = 'INV_ITUP' and k = 'GT3' and v > 0
      union all select 'SALE_LT70', b * (1 - x), 'Stores below 70% of sale budget, MTD', to_varchar(n) || ' stores, ₹' || to_varchar(round(v / 1e7, 2)) || ' Cr sale, ₹'
             || to_varchar(round(b * (1 - x) / 1e7, 2)) || ' Cr short', 'Sale' from c where r = 'SALE_ST' and k = 'LT70' and p = 'MTD' and n > 0
      union all select 'SALE_ACH', b - b * x, 'Company sale behind budget, MTD', to_varchar(round(x * 100, 1)) || '% of budget, ₹' || to_varchar(round((b - b * x) / 1e7, 2)) || ' Cr short', 'Sale'
             from c, cf where r = 'SALE_ST' and k = 'ALL' and p = 'MTD' and x < cf.ach_red
      union all select 'GM_LOW', (one.gm_t - c.x) * one.sale_mtd, 'GM below target, MTD',
             to_varchar(round(c.x * 100, 1)) || '% vs ' || to_varchar(round(one.gm_t * 100, 0)) || '% target', 'Margin'
             from c, one where c.r = 'MRG_ST' and c.k = 'ALL' and c.p = 'MTD' and c.x < one.gm_t
      union all select 'FLOOR_PA', v, 'RDC goods received, put-away pending', to_varchar(n) || ' crates, ₹' || to_varchar(round(v / 1e7, 2)) || ' Cr, oldest ' || to_varchar(x) || ' days', 'Supply chain'
             from c where r = 'FLOOR_PA' and k = 'CO' and n > 0
      union all select 'FLOOR_GE', v, 'RDC gate entry done, GRC pending', to_varchar(n) || ' gate entries, ₹' || to_varchar(round(v / 1e7, 2)) || ' Cr, oldest ' || to_varchar(x) || ' days', 'Supply chain'
             from c where r = 'FLOOR_GE' and k = 'CO' and n > 0
      union all select 'NOBGT', v, 'Stores trading with no sale budget, MTD', to_varchar(n) || ' stores, ₹' || to_varchar(round(v / 1e7, 2)) || ' Cr sale', 'Sale'
             from c where r = 'SALE_ST' and k = 'NOBGT' and p = 'MTD' and n > 0
      -- no rupee size for a ratio getting worse: rupee rows rank first, these follow (VAL = rupee change for creditors, else 1)
      union all select 'WORSE_' || key, iff(key = 'OD', v0 - v3, 1), lbl || ' worse three days running',
             iff(key = 'OD', '₹' || to_varchar(round(v3 / 1e7, 2)) || ' Cr → ₹' || to_varchar(round(v0 / 1e7, 2)) || ' Cr',
                 to_varchar(round(v3 * 100, 1)) || '% → ' || to_varchar(round(v0 * 100, 1)) || '%'), sec from worse
    )
    select :asof, 'ATTN', r.k, 'TD', r.val, coalesce(y.QTY, 0) + 1,
           r.what || '|' || r.size || '|' || r.sec || '|' || coalesce(o.OWNER, '')
    from rules r left join V2RETAIL.PULSE.CEO_CKPT_CELL y on y.AS_OF = dateadd(day, -1, :asof) and y.ROW_CODE = 'ATTN' and y.CELL_CODE = r.k
    left join cfg o on o.KEY = 'OWN_' || iff(r.k like 'WORSE%', 'WORSE', r.k)
    where r.val > 0;
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'summary', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'summary', 'FAILED', :e);
  end;

  -- 14. FRESHNESS per cockpit row: when its source last refreshed (IST) and, where the source carries one, the latest data
  --     day it holds up to the as-of day. The page marks a row "previous day" when DATA_DATE < AS_OF, or (no data day)
  --     when the source last refreshed before the morning after the as-of day.
  begin
    delete from V2RETAIL.PULSE.CEO_CKPT_FRESH where AS_OF = :asof;
    insert into V2RETAIL.PULSE.CEO_CKPT_FRESH (AS_OF, ROW_CODE, SRC, SRC_REFRESHED_AT, DATA_DATE)
    with t as (select table_schema || '.' || table_name src, convert_timezone('Asia/Kolkata', last_altered)::timestamp_ntz ts
               from V2RETAIL.information_schema.tables
               where (table_schema, table_name) in (('GOLD', 'MIS_STORE_DAY'), ('GOLD', 'MART_SALE_STORE_MAJCAT_DAILY'), ('BRONZE', 'DAY_WISE_ST_VAR_STOCK'),
                     ('BRONZE', 'LQUA_SNAPSHOT'), ('SILVER', 'STORE_FILL_RATE'), ('GOLD', 'INV_SLOC_AGEING'), ('GOLD', 'HUB_PRD_HU_ART_DAILY'),
                     ('GOLD', 'CO_INTRANSIT_HU_ART'), ('GOLD', 'PRPO_OTB'), ('BRONZE', 'ALC_ARS_BATCH_SUMMARY'), ('MIS_REPORTS', 'PO_DELPERF_GR'),
                     ('GOLD', 'GE_GRC_PENDING'), ('BRONZE', 'BSIK'), ('BRONZE', 'ACDOCA'), ('BRONZE', 'DAY_WISE_ST_VAR_SALE'), ('CRM_BRONZE', 'AXAPTA_SALESTRANS'))),
    dd as (
      select 'GOLD.MIS_STORE_DAY' src, (select max(sales_date) from V2RETAIL.GOLD.MIS_STORE_DAY where sales_date <= :asof and sale_v > 0) d
      union all select 'GOLD.MART_SALE_STORE_MAJCAT_DAILY', :scut
      union all select 'BRONZE.DAY_WISE_ST_VAR_STOCK', (select max(dt) from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK where dt <= :asof and src = 'ET_STOCK_DATA')
      union all select 'BRONZE.LQUA_SNAPSHOT', (select max(snap_date) from V2RETAIL.BRONZE.LQUA_SNAPSHOT where snap_date <= :asof)
      union all select 'SILVER.STORE_FILL_RATE', (select max(as_of_dt) from V2RETAIL.SILVER.STORE_FILL_RATE where as_of_dt <= :asof)
      union all select 'GOLD.INV_SLOC_AGEING', (select max(closing_date) from V2RETAIL.GOLD.INV_SLOC_AGEING where closing_date <= :asof)
      union all select 'GOLD.HUB_PRD_HU_ART_DAILY', (select max(pur_date) from V2RETAIL.GOLD.HUB_PRD_HU_ART_DAILY where pur_date <= :asof)
      union all select 'BRONZE.ALC_ARS_BATCH_SUMMARY', (select max(try_to_date(left(session_id, 8), 'YYYYMMDD')) from V2RETAIL.BRONZE.ALC_ARS_BATCH_SUMMARY
                                                        where try_to_date(left(session_id, 8), 'YYYYMMDD') <= :asof)
      union all select 'CRM_BRONZE.AXAPTA_SALESTRANS', (select max(business_date) from V2RETAIL.GOLD.V_LOYALTY_STORE_DAY where business_date <= :asof)
      union all select 'BRONZE.DAY_WISE_ST_VAR_SALE', (select max(dt) from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE where dt <= :asof)
      union all select 'MIS_REPORTS.PO_DELPERF_GR', (select max(budat) from V2RETAIL.MIS_REPORTS.PO_DELPERF_GR where budat <= :asof)),
    m as (select column1 r, column2 src from values
          ('SALE_ST', 'GOLD.MIS_STORE_DAY'), ('SALE_PSF', 'GOLD.MIS_STORE_DAY'), ('MRG_ST', 'GOLD.MIS_STORE_DAY'),
          ('SALE_SD', 'GOLD.MART_SALE_STORE_MAJCAT_DAILY'), ('MRG_SD', 'GOLD.MART_SALE_STORE_MAJCAT_DAILY'), ('GPPSF_SD', 'GOLD.MART_SALE_STORE_MAJCAT_DAILY'),
          ('LOY', 'CRM_BRONZE.AXAPTA_SALESTRANS'), ('SALE_SSN', 'BRONZE.DAY_WISE_ST_VAR_SALE'), ('CART_SALE', 'BRONZE.DAY_WISE_ST_VAR_SALE'), ('INV_SSN', 'BRONZE.DAY_WISE_ST_VAR_STOCK'),
          ('INV_CO', 'BRONZE.DAY_WISE_ST_VAR_STOCK'), ('INV_STSL', 'BRONZE.DAY_WISE_ST_VAR_STOCK'), ('INV_STPD', 'BRONZE.LQUA_SNAPSHOT'),
          ('INV_FR', 'SILVER.STORE_FILL_RATE'), ('INV_RDC', 'GOLD.INV_SLOC_AGEING'), ('INV_HUB', 'GOLD.HUB_PRD_HU_ART_DAILY'),
          ('INV_ITUP', 'GOLD.CO_INTRANSIT_HU_ART'), ('INV_ITDN', 'GOLD.CO_INTRANSIT_HU_ART'), ('OTB', 'GOLD.PRPO_OTB'),
          ('ALLOC', 'BRONZE.ALC_ARS_BATCH_SUMMARY'), ('PO', 'MIS_REPORTS.PO_DELPERF_GR'), ('GRC', 'MIS_REPORTS.PO_DELPERF_GR'),
          ('FLOOR_GE', 'GOLD.GE_GRC_PENDING'), ('FLOOR_PA', 'GOLD.GE_GRC_PENDING'), ('FUND_OD', 'BRONZE.BSIK'),
          ('EXP_RENT', 'BRONZE.ACDOCA'), ('EXP_POW', 'BRONZE.ACDOCA'))
    select :asof, m.r, m.src, t.ts, dd.d from m left join t on t.src = m.src left join dd on dd.src = m.src;
  exception when other then
    e := sqlerrm;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'freshness', 'FAILED', :e);
  end;

  commit;

  -- 2026-12-10 change set (PO menu, B&M panel, grades, stock per sq ft, Finance, new stores): its own procedure, run after this
  -- build has committed (a live build deletes every cell of the day, so the extension must come after it). A failure there is
  -- logged in CEO_CKPT_RUN and does not fail this build.
  begin
    call V2RETAIL.PULSE.SP_CEO_CKPT_EXT(:asof);
  exception when other then
    e := sqlerrm;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'x_extension', 'FAILED', :e);
  end;
  return 'CEO cockpit ' || :asof || ': ' || ok || ' sections ok, ' || bad || ' failed' || iff(live, '', ' (history rebuild: live-only sections skipped)');
end;
$$;
