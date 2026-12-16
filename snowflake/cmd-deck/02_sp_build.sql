-- CMD Deck build: one block per particular of "CMD Deck.xlsx"; a failing block is logged in CMD_DECK_RUN and the rest still build.
-- AS_OF = the CEO Cockpit's latest build day (yesterday). Data comes from the same places as the CEO dashboards:
--   STOCK      CEO_CKPT_CELL / CEO_CKPT_DRILL (company, RDC, >90 d at RDC, #0001 floor stock + PSF); V01 > 1 day and #0005 HUs > 3 days
--              are computed here with the CEO Cockpit's own sources (BRONZE.LQUA_SNAPSHOT, PULSE.V_WM_STORE_PRD_0005_HU)
--   FUND       CEO_CKPT_CELL FIN_BANK / FUND_OD / FIN_CASH + drills BANK, FUNDOD, CASHST
--   EMP        PULSE.HR_SEAT_MASTER (vacant = short, excess) by location type; management = store ST-MGMT or a managerial designation
--   SALES_ST   PULSE.RHD_SALES_STORE_SNAP (MIS-matched sale, LYSP, GM; same-store flags = MIS old-store rule)
--   SALES_CAT  SILVER.HERO_SALE_DAILY + PULSE.V_MIS_LYSP_MAP (LY on MIS LYSP dates), floor area from CEO SUBDIV, stock PULSE.V_CEO_DW_STOCK
--   CASH_SH    GOLD.MIS_GAP_CASHIER (GAP_FLAG SHORT)
--   EXP        PULSE.V_CXO_CEO_LATEST section fa_exp (CXO snapshot; provisional)
--   PROJECT / TASK / ISSUE_ST / ISSUE_VDR   KARMA.PROJECTS_REPORT / TASKS_REPORT / ISSUE_REPORT
--   YN         SILVER.KARMA_EMP_SNAP (yesterday's Yes/No fill, by HO / store / RDC / hub)
--   PUR        CEO_CKPT_CELL OTB / POPND / GRC + drills OTBDIV, POPNDDIV, GRCDIV; DC short / excess vs norm from CXO inv_norm
-- 10 Commandments are read by the Pulse page itself from the Pulse library (no Snowflake source).
create or replace procedure V2RETAIL.PULSE.SP_CMD_DECK_BUILD()
returns varchar
language sql
execute as owner
as
$$
declare
  asof date;
  ok int default 0;
  bad int default 0;
  msg varchar;
  n int;
begin
  asof := (select max(AS_OF) from V2RETAIL.PULSE.CEO_CKPT_CELL);
  delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof or AS_OF < dateadd(day, -60, :asof);
  delete from V2RETAIL.PULSE.CMD_DECK_RUN where AS_OF = :asof or AS_OF < dateadd(day, -60, :asof);

  ---------------------------------------------------------------------------------------------------------------- 1 STOCK
  begin
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with c as (select ROW_CODE r, CELL_CODE k, N, VAL, QTY, BGT, PCT from V2RETAIL.PULSE.CEO_CKPT_CELL
               where AS_OF = :asof and PERIOD = 'TD' and coalesce(ST_GRP, 'ALL') = 'ALL'),
    h as (select max(iff(r = 'INV_CO' and k = 'ALL', VAL, null)) co_v, max(iff(r = 'INV_CO' and k = 'ALL', QTY, null)) co_q,
                 max(iff(r = 'INV_PSF' and k = 'CO', PCT, null)) co_psf, max(iff(r = 'INV_PSF' and k = 'CO', QTY, null)) area,
                 max(iff(r = 'INV_RDC' and k = 'ALL', VAL, null)) rdc_v, max(iff(r = 'INV_RDC' and k = 'ALL', QTY, null)) rdc_q,
                 max(iff(r = 'INV_RDC' and k = 'ALL', N, null)) rdc_n,
                 max(iff(r = 'INV_RDC' and k = 'AGE90', VAL, null)) a90_v, max(iff(r = 'INV_RDC' and k = 'AGE90', QTY, null)) a90_q,
                 max(iff(r = 'INV_RDC' and k = 'AGE90', PCT, null)) a90_p,
                 max(iff(r = 'INV_STSL' and k = 'S0001', VAL, null)) s1_v, max(iff(r = 'INV_STSL' and k = 'S0001', QTY, null)) s1_q,
                 max(iff(r = 'INV_STSL' and k = 'S0001', N, null)) s1_n, max(iff(r = 'INV_PSF' and k = 'FLOOR', PCT, null)) s1_psf,
                 max(iff(r = 'INV_STSL' and k = 'ALL', VAL, null)) st_v
          from c)
    select :asof, 'STOCK', 'CO', 'TD', 0, null, null, 'Company', null, co_v, co_psf, co_q, area, null, null, null, null, null, null, null from h
    union all select :asof, 'STOCK', 'RDC', 'TD', 0, null, null, 'RDC', null, rdc_v, null, rdc_q, rdc_n, rdc_v / nullif(co_v, 0), null, null, null, null, null, null from h
    union all select :asof, 'STOCK', 'RDC90', 'TD', 0, null, null, 'Ageing > 90 days in RDC', null, a90_v, null, a90_q, null, a90_p, null, null, null, null, null, null from h
    union all select :asof, 'STOCK', 'ST0001', 'TD', 0, null, null, 'Stores #0001', null, s1_v, s1_psf, s1_q, s1_n, s1_v / nullif(st_v, 0), null, null, null, null, null, null from h
    -- company stock by location type
    union all select :asof, 'STOCK', 'CO', 'TD', 1, 'LOC', k, case k when 'DC' then 'RDCs' when 'HUBS' then 'Hubs' when 'STORES' then 'Stores' end,
                     null, VAL, null, QTY, N, null, null, null, null, null, null, null
              from c where r = 'INV_CO' and k in ('DC', 'HUBS', 'STORES');

    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with d as (select * from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and PERIOD = 'TD')
    -- RDC: V1 all stock, V3 pcs, V5 > 90 d value, V6 > 90 d pcs, V7 fresh, V8 store returns (GRT)
    select :asof, 'STOCK', 'RDC', 'TD', 1, 'RDC', ENT_CODE, ENT_NAME, null, M7, null, M8, null, M1, M2, M4, M6, null, null, null from d where ENT_TYPE = 'RDC'
    union all select :asof, 'STOCK', 'RDC90', 'TD', 1, 'RDC', ENT_CODE, ENT_NAME, null, M1, null, M2, null, M7, null, null, null, null, null, null from d where ENT_TYPE = 'RDC'
    -- stores #0001: V1 #0001 value, V2 floor PSF, V4 area, V5 all store stock, V6 stock PSF
    union all select :asof, 'STOCK', 'ST0001', 'TD', 1, 'STORE', ENT_CODE, ENT_NAME, GRP1, M2, M5, null, M3, M1, M4, null, null, null, null, null
              from d where ENT_TYPE = 'STPSF';

    -- V01 (WM goods-receipt area not put away) older than 1 day, valued at the store's article rate (same method as the CEO Cockpit's > 2 days)
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with sm as (select upper(trim(st_cd)) st, max(trim(st_typ)) typ from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    pr as (select ltrim(matnr, '0') m, max(seg) seg from V2RETAIL.GOLD.DIM_PRODUCT_V2 group by 1),
    stk as (select e.st_cd st, ltrim(e.matnr, '0') art, e.stk_qty q, e.stk_val v
            from V2RETAIL.PULSE.V_CEO_DW_STOCK e join sm on sm.st = e.st_cd and sm.typ = 'STORE'
            where e.stock_date = :asof and e.seg in ('APP', 'GM') and e.stk_qty > 0),
    rate as (select st, art, sum(v) / nullif(sum(q), 0) r from stk group by 1, 2),
    ld as (select max(snap_date) d from V2RETAIL.BRONZE.LQUA_SNAPSHOT where snap_date between :asof and dateadd(day, 1, :asof)),
    v1 as (select l.werks st, ltrim(l.matnr, '0') art, l.gesme q, datediff(day, try_to_date(l.wdatu, 'YYYYMMDD'), :asof) age
           from V2RETAIL.BRONZE.LQUA_SNAPSHOT l join ld on l.snap_date = ld.d join sm on sm.st = l.werks and sm.typ = 'STORE'
           join pr on pr.m = ltrim(l.matnr, '0') and pr.seg in ('APP', 'GM')
           where l.lgtyp = 'V01'),
    s as (select v1.st, sum(v1.q) q_all, sum(iff(v1.age > 1, v1.q, 0)) q1, sum(iff(v1.age > 1, v1.q * coalesce(r.r, 0), 0)) v1v, max(v1.age) mx
          from v1 left join rate r on r.st = v1.st and r.art = v1.art group by 1)
    select :asof, 'STOCK', 'V01', 'TD', 1, 'STORE', s.st, a.store_name, a.zone_code, s.v1v, null, s.q1, null, s.q_all, s.mx, null, null, null, null, null
    from s left join V2RETAIL.GOLD.MIS_STORE_ATTR a on a.store_code = s.st where s.q1 > 0;

    -- #0005: HUs received at the store and not opened for more than 3 days
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with p as (select store_code st, count_if(aging_days > 3) hus, sum(iff(aging_days > 3, closing_qty, 0)) q, sum(iff(aging_days > 3, value, 0)) v,
                      max(aging_days) mx, sum(value) v_all, sum(closing_qty) q_all
               from V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU where closing_date = :asof and stock_type = 'IN HU' group by 1)
    select :asof, 'STOCK', 'S0005', 'TD', 1, 'STORE', p.st, a.store_name, a.zone_code, p.v, null, p.q, p.hus, p.v_all, p.mx, p.q_all, null, null, null, null
    from p left join V2RETAIL.GOLD.MIS_STORE_ATTR a on a.store_code = p.st where p.hus > 0;

    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with ar as (select V4 area from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC = 'STOCK' and KPI = 'CO' and LVL = 0)
    select :asof, 'STOCK', KPI, 'TD', 0, null, null, iff(KPI = 'V01', 'V01 ageing > 1 day', '#0005 ageing > 3 days'), null,
           sum(V1), sum(V1) / nullif(max(ar.area), 0), sum(V3), count(*), sum(V5), max(V6), null, null, null, null, null
    from V2RETAIL.PULSE.CMD_DECK_FACT, ar where AS_OF = :asof and SEC = 'STOCK' and KPI in ('V01', 'S0005') and LVL = 1 group by KPI;

    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS) values (:asof, 'STOCK', 'OK');
    ok := ok + 1;
  exception when other then
    msg := sqlerrm;
    delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC = 'STOCK';
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS, ERROR) values (:asof, 'STOCK', 'ERROR', :msg);
    bad := bad + 1;
  end;

  ---------------------------------------------------------------------------------------------------------------- 2 FUND
  begin
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with c as (select ROW_CODE r, CELL_CODE k, N, VAL, QTY, BGT, PCT from V2RETAIL.PULSE.CEO_CKPT_CELL
               where AS_OF = :asof and PERIOD = 'TD' and coalesce(ST_GRP, 'ALL') = 'ALL'),
    d as (select * from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and PERIOD = 'TD')
    -- headline: V1 value, V2 second value, V3 count
    select :asof, 'FUND', case k when 'CASH' then 'BANK' when 'WCUSED' then 'WC' when 'NET' then 'NET' when 'AVAIL' then 'AVAIL' end, 'TD', 0, null, null,
           case k when 'CASH' then 'Bank book balance' when 'WCUSED' then 'Working capital used' when 'NET' then 'Net fund position'
                  when 'AVAIL' then 'Unused limit' end, null, VAL, null, N, null, null, null, null, null, null, null, null
    from c where r = 'FIN_BANK' and k in ('CASH', 'WCUSED', 'NET', 'AVAIL')
    union all select :asof, 'FUND', 'OD', 'TD', 0, null, null, 'Creditors overdue', null, VAL, BGT, N, null, null, null, null, null, null, null, null
              from c where r = 'FUND_OD' and k = 'ALL'
    union all select :asof, 'FUND', 'CASH', 'TD', 0, null, null, 'Store cash not deposited', null, VAL, null, N, null, null, null, null, null, null, null, null
              from c where r = 'FIN_CASH' and k = 'ALL'
    -- banks: V1 book balance, V2 cash credit used, V3 WCDL, V4 days since the last SAP entry
    union all select :asof, 'FUND', k2, 'TD', 1, 'BANK', ENT_CODE, ENT_NAME, GRP1, M1, M2, M3, M7, null, null, null, null, null, null, null
              from d, (select column1 k2 from values ('BANK'), ('WC'), ('NET'), ('AVAIL')) where ENT_TYPE = 'BANK'
    -- creditors: V1 outstanding, V2 overdue, V3 items, V4 avg days, V5..V8 ageing buckets (top 500 by overdue)
    union all select :asof, 'FUND', 'OD', 'TD', 1, 'CREDITOR', ENT_CODE, ENT_NAME, GRP1, M1, M2, M3, M4, M5, M6, M7, M8, null, null, null
              from d where ENT_TYPE = 'FUNDOD' qualify row_number() over (order by M2 desc nulls last) <= 500
    -- stores: V1 cash not deposited, V2 collected 7 d, V3 days held, V4 days since deposit
    union all select :asof, 'FUND', 'CASH', 'TD', 1, 'STORE', ENT_CODE, ENT_NAME, GRP1, M1, M2, M3, M5, null, null, null, null, null, null, null
              from d where ENT_TYPE = 'CASHST';
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS) values (:asof, 'FUND', 'OK');
    ok := ok + 1;
  exception when other then
    msg := sqlerrm;
    delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC = 'FUND';
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS, ERROR) values (:asof, 'FUND', 'ERROR', :msg);
    bad := bad + 1;
  end;

  ---------------------------------------------------------------------------------------------------------------- 3 EMPLOYEE SHORT-EXCESS
  -- V1 short (vacant seats), V2 excess, V3 management short, V4 management excess, V5 budget seats, V6 actual
  begin
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with r as (select upper(trim(coalesce(ST_CODE, '-'))) loc, trim(coalesce(LOCATION, '')) locname,
                      case upper(trim(LOC_TYPE)) when 'STORE' then 'STORE' when 'DC' then 'RDC' when 'HUB' then 'HUB' else 'HO' end lg,
                      upper(trim(coalesce(nullif(trim(DEPT), ''), '(NO DEPT)'))) dept,
                      iff(upper(coalesce(SUB_DEPT_2, '')) like '%MGMT%'
                          or regexp_like(upper(trim(coalesce(DESIG, ''))),
                                         '.*(HEAD|MANAGER|MGR|INCHARGE|IN-CHARGE|SUPERVISOR|HOD).*|SM|ASM|DM|AM|FM|GM|AGM|DGM|CM|RM|ZM'), 1, 0) mg,
                      coalesce(BGT, 0) bgt, coalesce(ACT, 0) act, coalesce(VACANT, 0) vac, coalesce(EXCESS, 0) exc
               from V2RETAIL.PULSE.HR_SEAT_MASTER),
    a as (select lg, loc, dept, max(locname) locname, sum(vac) vac, sum(exc) exc, sum(vac * mg) mvac, sum(exc * mg) mexc, sum(bgt) bgt, sum(act) act
          from r group by grouping sets ((lg), (), (lg, loc), (lg, dept), (dept)))
    select :asof, 'EMP', coalesce(lg, 'CO'), 'TD',
           iff(loc is null and dept is null, 0, 1),
           case when loc is not null then 'LOC' when dept is not null then 'DEPT' end,
           coalesce(loc, dept), iff(loc is not null, coalesce(nullif(locname, ''), loc), coalesce(dept, lg, 'Company')), null,
           vac, exc, mvac, mexc, bgt, act, null, null, null, null, null
    from a
    union all   -- company split by location type
    select :asof, 'EMP', 'CO', 'TD', 1, 'LOC', lg, case lg when 'STORE' then 'Stores' when 'RDC' then 'RDCs' when 'HUB' then 'Hubs' else 'HO / central' end,
           null, vac, exc, mvac, mexc, bgt, act, null, null, null, null, null
    from a where lg is not null and loc is null and dept is null;
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS) values (:asof, 'EMP', 'OK');
    ok := ok + 1;
  exception when other then
    msg := sqlerrm;
    delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC = 'EMP';
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS, ERROR) values (:asof, 'EMP', 'ERROR', :msg);
    bad := bad + 1;
  end;

  ---------------------------------------------------------------------------------------------------------------- 4 SALES STORES
  -- per period: V1 sale, V2 same-store sale, V3 LYSP, V4 same-store LYSP, V5 GM, V6 same-store GM, V7 LYSP GM, V8 same-store LYSP GM,
  -- V9 area, V10 budget; TXT OLD / NEW (store rows)
  begin
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with s as (select * from V2RETAIL.PULSE.RHD_SALES_STORE_SNAP where AS_OF = (select max(AS_OF) from V2RETAIL.PULSE.RHD_SALES_STORE_SNAP)),
    u as (select 'TD' p, STORE_CODE st, STORE_NAME nm, ZONE z, SS_MTD ss, TD_SALE sale, TD_LYSP ly, TD_GM gm, TD_LYSP_GM lygm, AREA_SQFT area, TD_BGT bgt from s
          union all select 'MTD', STORE_CODE, STORE_NAME, ZONE, SS_MTD, MTD_SALE, MTD_LYSP, MTD_GM, MTD_LYSP_GM, AREA_SQFT, MTD_BGT from s
          union all select 'YTD', STORE_CODE, STORE_NAME, ZONE, SS_YTD, YTD_SALE, YTD_LYSP, YTD_GM, YTD_LYSP_GM, AREA_SQFT, YTD_BGT from s),
    x as (select p, st, nm, z, coalesce(ss, 0) = 1 o, coalesce(sale, 0) sale, coalesce(ly, 0) ly, coalesce(gm, 0) gm, coalesce(lygm, 0) lygm,
                 iff(coalesce(sale, 0) <> 0, area, 0) area, coalesce(bgt, 0) bgt
          from u where coalesce(sale, 0) <> 0 or coalesce(ly, 0) <> 0)
    select :asof, 'SALES_ST', 'SALE', p, 1, 'STORE', st, nm, z, sale, iff(o, sale, 0), ly, iff(o, ly, 0), gm, iff(o, gm, 0), lygm, iff(o, lygm, 0), area, bgt,
           iff(o, 'OLD', 'NEW') from x
    union all
    select :asof, 'SALES_ST', 'SALE', p, 0, null, null, 'Company', null, sum(sale), sum(iff(o, sale, 0)), sum(ly), sum(iff(o, ly, 0)), sum(gm), sum(iff(o, gm, 0)),
           sum(lygm), sum(iff(o, lygm, 0)), sum(area), sum(bgt), count_if(o) || ' old / ' || count_if(not o and sale <> 0) || ' new stores'
    from x group by p;
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS) values (:asof, 'SALES_ST', 'OK');
    ok := ok + 1;
  exception when other then
    msg := sqlerrm;
    delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC = 'SALES_ST';
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS, ERROR) values (:asof, 'SALES_ST', 'ERROR', :msg);
    bad := bad + 1;
  end;

  ---------------------------------------------------------------------------------------------------------------- 5 SALES CATEGORY
  -- per period, company (LVL 0), division (GRP DIV) and sub-division (GRP SUBDIV, PARENT = division):
  -- V1 sale, V2 same-store sale, V3 LY sale (MIS LYSP dates), V4 same-store LY, V5 GM, V6 same-store GM, V7 floor area (sq ft, CEO space),
  -- V8 store stock value on AS_OF, V9 store stock value on the LY same day, V10 days in the period; TXT = LY same day
  begin
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with dt as (select :asof d0, date_trunc('month', :asof) ms,
                       iff(month(:asof) >= 4, date_from_parts(year(:asof), 4, 1), date_from_parts(year(:asof) - 1, 4, 1)) fy),
    p as (select 'TD' p, d0 f from dt union all select 'MTD', ms from dt union all select 'YTD', fy from dt),
    ss as (select STORE_CODE st, SS_MTD, SS_YTD from V2RETAIL.PULSE.RHD_SALES_STORE_SNAP
           where AS_OF = (select max(AS_OF) from V2RETAIL.PULSE.RHD_SALES_STORE_SNAP)),
    h as (select DT, ST_CD st, DIV, SUB_DIV, sum(SALE_V) s, sum(GM_V) gm from V2RETAIL.SILVER.HERO_SALE_DAILY, dt
          where DT between dt.fy and dt.d0 group by 1, 2, 3, 4),
    m as (select STORE_CODE st, CAL_DATE, LYS_DATE from V2RETAIL.PULSE.V_MIS_LYSP_MAP, dt where CAL_DATE between dt.fy and dt.d0),
    hl as (select DT, ST_CD st, DIV, SUB_DIV, sum(SALE_V) s from V2RETAIL.SILVER.HERO_SALE_DAILY, dt
           where DT between dateadd(day, -400, dt.fy) and dateadd(day, -330, dt.d0) group by 1, 2, 3, 4),
    cy as (select p.p, h.st, h.DIV, h.SUB_DIV, sum(h.s) s, sum(h.gm) gm from h join p on h.DT >= p.f group by 1, 2, 3, 4),
    ly as (select p.p, m.st, hl.DIV, hl.SUB_DIV, sum(hl.s) s from m join p on m.CAL_DATE >= p.f join hl on hl.st = m.st and hl.DT = m.LYS_DATE
           group by 1, 2, 3, 4),
    x as (select coalesce(cy.p, ly.p) p, coalesce(cy.st, ly.st) st, coalesce(cy.DIV, ly.DIV, '(NONE)') dv, coalesce(cy.SUB_DIV, ly.SUB_DIV, '(NONE)') sd,
                 coalesce(cy.s, 0) s, coalesce(cy.gm, 0) gm, coalesce(ly.s, 0) ls
          from cy full join ly on ly.p = cy.p and ly.st = cy.st and ly.DIV = cy.DIV and ly.SUB_DIV = cy.SUB_DIV),
    xs as (select x.*, coalesce(iff(x.p = 'YTD', ss.SS_YTD, ss.SS_MTD), 0) = 1 o from x left join ss on ss.st = x.st),
    lyd as (select mode(LYS_DATE) d from V2RETAIL.PULSE.V_MIS_LYSP_MAP where CAL_DATE = :asof),
    mc as (select MAJ_CAT, max(DIV) dv, max(SUB_DIV) sd from V2RETAIL.SILVER.HERO_SALE_DAILY, dt
           where DT between dateadd(day, -60, dt.d0) and dt.d0 group by 1),
    stk as (select iff(e.STOCK_DATE = :asof, 'CY', 'LY') w, mc.dv, mc.sd, sum(e.STK_VAL) v
            from V2RETAIL.PULSE.V_CEO_DW_STOCK e join mc on mc.MAJ_CAT = e.MAJ_CAT join (select distinct st from ss) s on s.st = e.ST_CD
            where e.STOCK_DATE in (:asof, (select d from lyd)) group by 1, 2, 3),
    ar as (select ENT_CODE sd, GRP1 dv, M7 area from V2RETAIL.PULSE.CEO_CKPT_DRILL
           where AS_OF = :asof and ENT_TYPE = 'SUBDIV' and PERIOD = 'MTD' and coalesce(ST_GRP, 'ALL') = 'ALL'),
    a as (select p, dv, sd, sum(s) s, sum(iff(o, s, 0)) sss, sum(ls) ls, sum(iff(o, ls, 0)) ssl, sum(gm) gm, sum(iff(o, gm, 0)) ssgm
          from xs group by grouping sets ((p), (p, dv), (p, dv, sd))),
    sk as (select dv, sd, sum(iff(w = 'CY', v, 0)) cyv, sum(iff(w = 'LY', v, 0)) lyv from stk group by grouping sets ((), (dv), (dv, sd))),
    ak as (select dv, sd, sum(area) area from ar group by grouping sets ((), (dv), (dv, sd)))
    select :asof, 'SALES_CAT', 'CAT', a.p, iff(a.dv is null, 0, 1), case when a.sd is not null then 'SUBDIV' when a.dv is not null then 'DIV' end,
           coalesce(a.sd, a.dv), coalesce(a.sd, a.dv, 'Company'), iff(a.sd is not null, a.dv, null),
           a.s, a.sss, a.ls, a.ssl, a.gm, a.ssgm, ak.area, sk.cyv, nullif(sk.lyv, 0),
           datediff(day, case a.p when 'TD' then dt.d0 when 'MTD' then dt.ms else dt.fy end, dt.d0) + 1, (select d from lyd)::varchar
    from a cross join dt
    left join sk on sk.dv is not distinct from a.dv and sk.sd is not distinct from a.sd
    left join ak on ak.dv is not distinct from a.dv and ak.sd is not distinct from a.sd
    where a.s <> 0 or a.ls <> 0;
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS) values (:asof, 'SALES_CAT', 'OK');
    ok := ok + 1;
  exception when other then
    msg := sqlerrm;
    delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC = 'SALES_CAT';
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS, ERROR) values (:asof, 'SALES_CAT', 'ERROR', :msg);
    bad := bad + 1;
  end;

  ---------------------------------------------------------------------------------------------------------------- 6 CASHIER SHORT
  -- V1 short value (all tills since the data starts), V2 of which older than 30 days, V3 short entries, V4 stores, V5 cashiers,
  -- V6 highest store's short, V7 short on AS_OF, V8 short this month; headline CODE / NAME = highest store, TXT = first date
  begin
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with g as (select TRANSDATE d, upper(trim(STORE)) st, ST_NAME nm, ZONE z, coalesce(nullif(trim(C_CD), ''), TLT_NO) cc,
                      coalesce(nullif(trim(C_NM), ''), 'Till ' || TLT_NO) cn, SH_EX v
               from V2RETAIL.GOLD.MIS_GAP_CASHIER where TRANSDATE <= :asof and GAP_FLAG = 'SHORT' and SH_EX > 0),
    s as (select st, max(nm) nm, max(z) z, sum(v) v, sum(iff(d < dateadd(day, -30, :asof), v, 0)) v30, count(*) n, count(distinct cc) nc,
                 sum(iff(d = :asof, v, 0)) vtd, sum(iff(d >= date_trunc('month', :asof), v, 0)) vmtd
          from g group by 1),
    c as (select cc, max(cn) cn, max(st) st, sum(v) v, sum(iff(d < dateadd(day, -30, :asof), v, 0)) v30, count(*) n,
                 sum(iff(d = :asof, v, 0)) vtd, sum(iff(d >= date_trunc('month', :asof), v, 0)) vmtd
          from g group by 1),
    top as (select st, nm, v from s qualify row_number() over (order by v desc) = 1)
    select :asof, 'CASH_SH', 'SHORT', 'TD', 0, null, (select st from top), (select nm from top), null,
           sum(v), sum(v30), sum(n), count(*), (select count(*) from c), (select v from top), sum(vtd), sum(vmtd), null, null,
           (select min(d) from g)::varchar
    from s
    union all select :asof, 'CASH_SH', 'SHORT', 'TD', 1, 'STORE', st, nm, z, v, v30, n, null, nc, null, vtd, vmtd, null, null, null from s
    union all select :asof, 'CASH_SH', 'SHORT', 'TD', 1, 'CASHIER', cc, cn, st, v, v30, n, null, null, null, vtd, vmtd, null, null, null
              from c qualify row_number() over (order by v desc) <= 1000;
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS) values (:asof, 'CASH_SH', 'OK');
    ok := ok + 1;
  exception when other then
    msg := sqlerrm;
    delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC = 'CASH_SH';
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS, ERROR) values (:asof, 'CASH_SH', 'ERROR', :msg);
    bad := bad + 1;
  end;

  ---------------------------------------------------------------------------------------------------------------- 7 EXPENDITURE
  -- MTD by expense head (CXO snapshot, provisional): V1 MTD actual, V2 per sq ft of store area, V3 last month same days,
  -- V4 MTD budget (proxy), V5 full-month budget (proxy), V6 store area; TXT = snapshot date
  begin
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with e as (select l.AS_OF a, f.value v from V2RETAIL.PULSE.V_CXO_CEO_LATEST l, lateral flatten(l.PAYLOAD) f where l.SECTION = 'fa_exp'),
    ar as (select sum(AREA_SQFT) area from V2RETAIL.PULSE.RHD_SALES_STORE_SNAP
           where AS_OF = (select max(AS_OF) from V2RETAIL.PULSE.RHD_SALES_STORE_SNAP) and coalesce(MTD_SALE, 0) <> 0)
    select :asof, 'EXP', 'TOTAL', 'MTD', iff(v:HEAD::string = 'TOTAL', 0, 1), iff(v:HEAD::string = 'TOTAL', null, 'HEAD'),
           v:HEAD::string, initcap(v:HEAD::string), null,
           v:MTD_ACTUAL_CR::float * 1e7, v:MTD_ACTUAL_CR::float * 1e7 / nullif(ar.area, 0), v:LM_SAME_DAYS_CR::float * 1e7,
           v:MTD_BUDGET_PROXY_CR::float * 1e7, v:FULL_MONTH_BUDGET_PROXY_CR::float * 1e7, ar.area, null, null, null, null, e.a::varchar
    from e, ar;
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS) values (:asof, 'EXP', 'OK');
    ok := ok + 1;
  exception when other then
    msg := sqlerrm;
    delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC = 'EXP';
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS, ERROR) values (:asof, 'EXP', 'ERROR', :msg);
    bad := bad + 1;
  end;

  ---------------------------------------------------------------------------------------------------------------- 8 PROJECT (Karma)
  -- V1 active projects, V2 over-ageing (end date passed), V3 IT, V4 non-IT, V5 no end date, V6 on hold;
  -- ITEM rows: V1 days past the end date, V2 progress %, V3 1 = over-ageing; TXT = status · owner
  begin
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with p as (select PROJECT_ID id, PROJECT nm, upper(trim(coalesce(nullif(trim(DEPT), ''), '(NO DEPT)'))) dept, upper(coalesce(PROJECT_TYPE, '')) typ,
                      upper(STATUS) st, OWNER own, END_DATE ed, PROGRESS_PCT pc, iff(END_DATE < current_date(), 1, 0) od
               from V2RETAIL.KARMA.PROJECTS_REPORT where TAB = 'ACTIVE' and upper(STATUS) not in ('ARCHIVED', 'COMPLETED'))
    select :asof, 'PROJECT', 'ALL', 'TD', iff(dept is null, 0, 1), iff(dept is null, null, 'DEPT'), dept, coalesce(dept, 'All departments'), null,
           count(*), sum(od), count_if(typ = 'IT'), count_if(typ = 'NON-IT'), count_if(ed is null), count_if(st = 'ON_HOLD'),
           null, null, null, null, null
    from p group by grouping sets ((), (dept))
    union all
    select :asof, 'PROJECT', 'ALL', 'TD', 1, 'ITEM', id::varchar, nm, dept, iff(od = 1, datediff(day, ed, current_date()), null), pc, od,
           null, null, null, null, null, null, null, initcap(replace(st, '_', ' ')) || coalesce(' · ' || own, '') || coalesce(' · due ' || to_char(ed, 'DD-Mon-YY'), '')
    from p;
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS) values (:asof, 'PROJECT', 'OK');
    ok := ok + 1;
  exception when other then
    msg := sqlerrm;
    delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC = 'PROJECT';
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS, ERROR) values (:asof, 'PROJECT', 'ERROR', :msg);
    bad := bad + 1;
  end;

  ---------------------------------------------------------------------------------------------------------------- 9 TASK TRACKER (Karma)
  -- open tasks: V1 open, V2 over-ageing (Karma status Overaging), V3 pending, V4 WIP, V5 hold / reopen, V6 average age (days) of open
  begin
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with t as (select upper(trim(coalesce(nullif(trim("ASSIGNED TO DEPT"), ''), '(NO DEPT)'))) dept,
                      coalesce(nullif(trim("ASSIGNED TO ECODE"), ''), '-') ec, max(trim("ASSIGNED TO NAME")) over (partition by "ASSIGNED TO ECODE") en,
                      "STATUS NAME" s, try_to_number("TASK AGEING") age
               from V2RETAIL.KARMA.TASKS_REPORT where "STATUS NAME" in ('Pending', 'WIP', 'Overaging', 'Hold', 'Reopen', 'Planned')),
    a as (select dept, ec, max(en) en, count(*) n, count_if(s = 'Overaging') od, count_if(s in ('Pending', 'Planned')) pn, count_if(s = 'WIP') wip,
                 count_if(s in ('Hold', 'Reopen')) hold, avg(age) age
          from t group by grouping sets ((), (dept), (dept, ec)))
    select :asof, 'TASK', 'ALL', 'TD', iff(dept is null, 0, 1), case when ec is not null then 'EMP' when dept is not null then 'DEPT' end,
           coalesce(ec, dept), coalesce(iff(ec is not null, coalesce(en, ec), null), dept, 'All departments'), iff(ec is not null, dept, null),
           n, od, pn, wip, hold, age, null, null, null, null, null
    from a where ec is null or od > 0;
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS) values (:asof, 'TASK', 'OK');
    ok := ok + 1;
  exception when other then
    msg := sqlerrm;
    delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC = 'TASK';
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS, ERROR) values (:asof, 'TASK', 'ERROR', :msg);
    bad := bad + 1;
  end;

  ---------------------------------------------------------------------------------------------------------------- 11 / 12 ISSUE TRACKER (Karma)
  -- open issues (not Completed), split store / vendor: vendor = B&M support, vendor or product issue groups, or an issue naming a vendor.
  -- V1 open, V2 over-ageing (open > 7 days), V3 pending, V4 in progress, V5 average age (days); drills DEPT (assigned department),
  -- CAT (category · group), STORE (raising store) or VENDOR
  begin
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with i as (select iff(upper("Category") like 'B&M%' or upper("Group") like '%VENDOR%' or upper("Group") like 'PRODUCT ISSUE%'
                          or nullif(trim(VENDOR), '') is not null, 'ISSUE_VDR', 'ISSUE_ST') sec,
                      upper(trim(coalesce(nullif(trim("Department"), ''), '(NO DEPT)'))) dept,
                      upper(trim(coalesce(nullif(trim("Category"), ''), '-'))) || ' · ' || upper(trim(coalesce(nullif(trim("Group"), ''), '-'))) cat,
                      iff(nullif(trim(VENDOR), '') is null, '(NO VENDOR)', upper(trim(VENDOR))) vdr,
                      upper(trim(coalesce(nullif(trim(STORECODE), ''), '-'))) st,
                      "Status" s, coalesce(try_to_number(TASKAGEING), 0) age
               from V2RETAIL.KARMA.ISSUE_REPORT where "Status" <> 'Completed'),
    a as (select sec, 'DEPT' g, dept k, count(*) n, count_if(age > 7) od, count_if(s = 'Pending') pn, count_if(s = 'In Progress') ip, avg(age) age from i group by 1, 3
          union all select sec, 'CAT', cat, count(*), count_if(age > 7), count_if(s = 'Pending'), count_if(s = 'In Progress'), avg(age) from i group by 1, 3
          union all select sec, iff(sec = 'ISSUE_VDR', 'VENDOR', 'STORE'), iff(sec = 'ISSUE_VDR', vdr, st), count(*), count_if(age > 7),
                           count_if(s = 'Pending'), count_if(s = 'In Progress'), avg(age) from i group by 1, 2, 3
          union all select sec, null, null, count(*), count_if(age > 7), count_if(s = 'Pending'), count_if(s = 'In Progress'), avg(age) from i group by 1)
    select :asof, sec, 'ALL', 'TD', iff(g is null, 0, 1), g, k, coalesce(k, 'All issues'), null, n, od, pn, ip, age, null, null, null, null, null, null from a;
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS) values (:asof, 'ISSUE', 'OK');
    ok := ok + 1;
  exception when other then
    msg := sqlerrm;
    delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC in ('ISSUE_ST', 'ISSUE_VDR');
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS, ERROR) values (:asof, 'ISSUE', 'ERROR', :msg);
    bad := bad + 1;
  end;

  ---------------------------------------------------------------------------------------------------------------- 13-16 YES / NO (Karma)
  -- yesterday's Yes/No by HO / STORE / RDC / HUB: V1 present (total attendance), V2 filled, V3 filled with under 6 hours, V4 employees,
  -- V5 on leave, V6 present and not filled, V7 hours filled; TXT = report day
  begin
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with e as (select REPORT_DATE rd,
                      case when LOC_GROUP in ('HO', 'HO-2 (RH02)') then 'HO' when LOC_GROUP = 'Store' then 'STORE'
                           when LOC_GROUP = 'RDC / hub' then iff(upper(LOC) like '%RDC%' or upper(LOC) in ('DK04', 'DH24', 'DW01'), 'RDC', 'HUB') end lg,
                      upper(trim(coalesce(nullif(trim(DEPT), ''), '(NO DEPT)'))) dept, upper(trim(coalesce(nullif(trim(LOC), ''), '-'))) loc,
                      EMP_F, ACTIVE_F, FILLED_F, LEAVE_F, NOT_FILLED_F, iff(FILLED_F = 1 and coalesce(HOURS_YD, 0) < 6, 1, 0) lt6,
                      iff(FILLED_F = 1, HOURS_YD, 0) hrs
               from V2RETAIL.SILVER.KARMA_EMP_SNAP where REPORT_DATE = (select max(REPORT_DATE) from V2RETAIL.SILVER.KARMA_EMP_SNAP)),
    a as (select lg, dept, loc, max(rd) rd, sum(ACTIVE_F) pr, sum(FILLED_F) fl, sum(lt6) lt6, sum(EMP_F) emp, sum(LEAVE_F) lv, sum(NOT_FILLED_F) nf, sum(hrs) hrs
          from e where lg is not null group by grouping sets ((lg), (lg, dept), (lg, loc)))
    select :asof, 'YN', lg, 'TD', iff(dept is null and loc is null, 0, 1), case when dept is not null then 'DEPT' when loc is not null then 'LOC' end,
           coalesce(dept, loc), coalesce(dept, loc, lg), null, pr, fl, lt6, emp, lv, nf, hrs, null, null, null, rd::varchar
    from a;
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS) values (:asof, 'YN', 'OK');
    ok := ok + 1;
  exception when other then
    msg := sqlerrm;
    delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC = 'YN';
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS, ERROR) values (:asof, 'YN', 'ERROR', :msg);
    bad := bad + 1;
  end;

  ---------------------------------------------------------------------------------------------------------------- 10 PURCHASE
  begin
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with c as (select ROW_CODE r, CELL_CODE k, N, VAL, QTY, BGT, PCT from V2RETAIL.PULSE.CEO_CKPT_CELL
               where AS_OF = :asof and PERIOD = 'TD' and coalesce(ST_GRP, 'ALL') = 'ALL'),
    d as (select * from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and PERIOD = 'TD' and coalesce(ST_GRP, 'ALL') = 'ALL'),
    nm as (select f.value v from V2RETAIL.PULSE.V_CXO_CEO_LATEST l, lateral flatten(l.PAYLOAD) f where l.SECTION = 'inv_norm')
    -- OTB (pcs; negative = over-bought): V1 current month OTB, V2 current month budget, V3 future months OTB, V4 future budget, V5 divisions over-bought
    select :asof, 'PUR', 'OTB', 'TD', 0, null, null, 'POs vs OTB', null,
           max(iff(r = 'OTB' and k = 'CUR', QTY, null)), max(iff(r = 'OTB' and k = 'CUR', BGT, null)),
           max(iff(r = 'OTB' and k = 'FUT', QTY, null)), max(iff(r = 'OTB' and k = 'FUT', BGT, null)), max(iff(r = 'OTB' and k = 'CUR', N, null)),
           null, null, null, null, null, null from c
    union all select :asof, 'PUR', 'OTB', 'TD', 1, 'DIV', ENT_CODE, ENT_NAME, null, M1, M5, M2, M6, M3, M4, null, null, null, null, null from d where ENT_TYPE = 'OTBDIV'
    -- bad POs = pending POs past the ex-factory date: V1 value, V2 pcs, V3 POs
    union all select :asof, 'PUR', 'BADPO', 'TD', 0, null, null, 'Bad POs (ex-factory date passed)', null, VAL, QTY, N, null, null, null, null, null, null, null, null
              from c where r = 'POPND' and k = 'EXF'
    union all select :asof, 'PUR', 'BADPO', 'TD', 1, 'DIV', ENT_CODE, ENT_NAME, GRP1, M4, null, M6, null, M3, null, null, null, null, null, null
              from d where ENT_TYPE = 'POPNDDIV' and coalesce(M4, 0) <> 0
    -- pending POs: V1 value, V2 pcs, V3 POs, V4 not released value
    union all select :asof, 'PUR', 'POPEND', 'TD', 0, null, null, 'PO pending', null,
                     max(iff(k = 'ALL', VAL, null)), max(iff(k = 'ALL', QTY, null)), max(iff(k = 'ALL', N, null)), max(iff(k = 'UNREL', VAL, null)),
                     null, null, null, null, null, null, null from c where r = 'POPND'
    union all select :asof, 'PUR', 'POPEND', 'TD', 1, 'DIV', ENT_CODE, ENT_NAME, GRP1, M3, M2, M1, M5, M4, null, null, null, null, null, null
              from d where ENT_TYPE = 'POPNDDIV'
    -- DC stock vs norm (CXO inv_norm): V1 value, V2 pcs
    union all select :asof, 'PUR', 'DCSHORT', 'TD', 0, null, null, 'DC short vs norm', null, v:DC_SHORT_CR::float * 1e7, v:DC_SHORT_Q::float,
                     v:DC_V_CR::float * 1e7, null, null, null, null, null, null, null, v:FILL_RATE_DT::string from nm
    union all select :asof, 'PUR', 'DCEX', 'TD', 0, null, null, 'DC excess vs norm', null, v:DC_EXCESS_CR::float * 1e7, v:DC_EXCESS_Q::float,
                     v:DC_V_CR::float * 1e7, null, null, null, null, null, null, null, v:FILL_RATE_DT::string from nm
    -- GRC at RDCs by period: V1 value, V2 pcs, V3 POs
    union all select :asof, 'PUR', 'GRC', k, 0, null, null, 'GRC', null, VAL, QTY, N, null, null, null, null, null, null, null, null
              from c where r = 'GRC' and k in ('TD', 'MTD', 'YTD')
    union all select :asof, 'PUR', 'GRC', 'TD', 1, 'DIV', ENT_CODE, ENT_NAME, null, M1, M2, M5, null, null, null, null, null, null, null, null from d where ENT_TYPE = 'GRCDIV'
    union all select :asof, 'PUR', 'GRC', 'MTD', 1, 'DIV', ENT_CODE, ENT_NAME, null, M3, M4, M6, null, null, null, null, null, null, null, null from d where ENT_TYPE = 'GRCDIV'
    union all select :asof, 'PUR', 'GRC', 'YTD', 1, 'DIV', ENT_CODE, ENT_NAME, null, M7, M8, null, null, null, null, null, null, null, null, null from d where ENT_TYPE = 'GRCDIV';
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS) values (:asof, 'PUR', 'OK');
    ok := ok + 1;
  exception when other then
    msg := sqlerrm;
    delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC = 'PUR';
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS, ERROR) values (:asof, 'PUR', 'ERROR', :msg);
    bad := bad + 1;
  end;

  return 'CMD deck ' || :asof || ': ' || :ok || ' particulars built, ' || :bad || ' failed';
end;
$$;

grant usage on procedure V2RETAIL.PULSE.SP_CMD_DECK_BUILD() to role PULSE_SVC_ROLE;
