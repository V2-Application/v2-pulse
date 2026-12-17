-- CMD Deck build, particulars 4 Sales (stores) and 5 Sales (category): called by SP_CMD_DECK_BUILD. Refreshes PULSE.CMD_SALES_DAY first
-- (04_sales_day.sql, about 20 s); if that fails it is logged as SALES_DAY and the figures are built on the table as it was.
create or replace procedure V2RETAIL.PULSE.SP_CMD_DECK_SALES(ASOF_D date)
returns varchar
language sql
execute as owner
as
$$
declare
  asof date;
  msg varchar;
begin
  asof := ASOF_D;
  begin
    call V2RETAIL.PULSE.SP_CMD_SALES_DAY_BUILD(true);
  exception when other then
    msg := sqlerrm;
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS, ERROR) values (:asof, 'SALES_DAY', 'ERROR', :msg);
  end;
  delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC in ('SALES_ST', 'SALES_CAT');
  delete from V2RETAIL.PULSE.CMD_DECK_RUN where AS_OF = :asof and SEC in ('SALES_ST', 'SALES_CAT');

  ---------------------------------------------------------------------------------------------------------------- 4 SALES STORES
  -- per period: V1 sale, V2 same-store sale, V3 LYSP, V4 same-store LYSP, V5 GM, V6 same-store GM, V7 LYSP GM, V8 same-store LYSP GM,
  -- V9 area, V10 budget; TXT OLD / NEW (store rows)
  begin
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with dt as (select :asof d0, date_trunc('month', :asof)::date ms,
                       iff(month(:asof) >= 4, date_from_parts(year(:asof), 4, 1), date_from_parts(year(:asof) - 1, 4, 1)) fy),
    p as (select 'TD' p, d0 f, ms c from dt union all select 'MTD', ms, ms from dt union all select 'YTD', fy, fy from dt),
    m as (select STORE_CODE st, CAL_DATE, LYS_DATE from V2RETAIL.PULSE.V_MIS_LYSP_MAP, dt where CAL_DATE between dt.fy and dt.d0),
    cut as (select p.p, m.st, max(m.LYS_DATE) ld from m join p on m.CAL_DATE = p.c group by 1, 2),
    sd as (select D, ST_CD st, sum(SALE_V) s, sum(GM_V) g from V2RETAIL.PULSE.CMD_SALES_DAY where D <= :asof group by 1, 2),
    cy as (select p.p, sd.st, sum(sd.s) s, sum(sd.g) g from sd join p on sd.D >= p.f group by 1, 2),
    ly as (select p.p, m.st, sum(sd.s) s, sum(sd.g) g from m join p on m.CAL_DATE >= p.f join sd on sd.st = m.st and sd.D = m.LYS_DATE group by 1, 2),
    bg as (select p.p, b.STORE_CODE st, sum(b.BUDGET_DAY_V) bgt from V2RETAIL.GOLD.MIS_STORE_DAY b join p on b.SALES_DATE between p.f and :asof group by 1, 2),
    k as (select p, st from cy union select p, st from ly),
    x as (select k.p, k.st, coalesce(v.STORE_NAME, k.st) nm, coalesce(v.ZONE, 'UNMAPPED') z,
                 coalesce(v.OPENING_DATE <= coalesce(cut.ld, dateadd(year, -1, p.c)) and coalesce(ly.s, 0) > 0 and v.CLOSED = 0, false) o,
                 coalesce(cy.s, 0) sale, coalesce(ly.s, 0) ly, coalesce(cy.g, 0) gm, coalesce(ly.g, 0) lygm,
                 iff(coalesce(cy.s, 0) <> 0, v.AREA_SQFT, 0) area, iff(coalesce(ly.s, 0) <> 0, v.LY_AREA_SQFT, 0) larea, coalesce(bg.bgt, 0) bgt
          from k join p on p.p = k.p left join cy on cy.p = k.p and cy.st = k.st left join ly on ly.p = k.p and ly.st = k.st
          left join cut on cut.p = k.p and cut.st = k.st left join bg on bg.p = k.p and bg.st = k.st
          left join V2RETAIL.PULSE.V_CMD_STORE v on v.ST_CD = k.st where coalesce(cy.s, 0) <> 0 or coalesce(ly.s, 0) <> 0)
    select :asof, 'SALES_ST', 'SALE', p, 1, 'STORE', st, nm, z, sale, iff(o, sale, 0), ly, iff(o, ly, 0), gm, iff(o, gm, 0), lygm, iff(o, lygm, 0), area, bgt,
           iff(o, 'OLD', 'NEW') from x
    union all
    select :asof, 'SALES_ST', 'SALE', p, 0, null, null, 'Company', null, sum(sale), sum(iff(o, sale, 0)), sum(ly), sum(iff(o, ly, 0)), sum(gm), sum(iff(o, gm, 0)),
           sum(lygm), sum(iff(o, lygm, 0)), sum(area), sum(bgt), count_if(o) || ' old / ' || count_if(not o and sale <> 0) || ' new stores'
    from x group by p
    union all   -- GP: V1 GP, V2 old-store GP, V3 LYSP GP, V4 old-store LYSP GP, V5 area, V6 LY area, V7 sale, V8 LYSP sale, V9 old-store area, V10 old-store LY area
    select :asof, 'SALES_ST', 'GP', p, 0, null, null, 'Company', null, sum(gm), sum(iff(o, gm, 0)), sum(lygm), sum(iff(o, lygm, 0)), sum(area), sum(larea),
           sum(sale), sum(ly), sum(iff(o, area, 0)), sum(iff(o, larea, 0)), null
    from x group by p;
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS) values (:asof, 'SALES_ST', 'OK');
  exception when other then
    msg := sqlerrm;
    delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC = 'SALES_ST';
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS, ERROR) values (:asof, 'SALES_ST', 'ERROR', :msg);
  end;

  ---------------------------------------------------------------------------------------------------------------- 5 SALES CATEGORY
  -- per period, company (LVL 0), division (GRP DIV) and sub-division (GRP SUBDIV, PARENT = division):
  -- V1 sale, V2 same-store sale, V3 LY sale (MIS LYSP dates), V4 same-store LY, V5 GM, V6 same-store GM, V7 floor area (sq ft, CEO space),
  -- V8 store stock value on AS_OF (selling stores only: V_CMD_STORE also lists the RDCs; category names as the stock table writes them, from HERO_SALE_DAILY), V9 store stock value on the LY same day, V10 days in the period; TXT = LY same day
  begin
    insert into V2RETAIL.PULSE.CMD_DECK_FACT (AS_OF, SEC, KPI, P, LVL, GRP, CODE, NAME, PARENT, V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, TXT)
    with dt as (select :asof d0, date_trunc('month', :asof)::date ms,
                       iff(month(:asof) >= 4, date_from_parts(year(:asof), 4, 1), date_from_parts(year(:asof) - 1, 4, 1)) fy),
    p as (select 'TD' p, d0 f, ms c from dt union all select 'MTD', ms, ms from dt union all select 'YTD', fy, fy from dt),
    m as (select STORE_CODE st, CAL_DATE, LYS_DATE from V2RETAIL.PULSE.V_MIS_LYSP_MAP, dt where CAL_DATE between dt.fy and dt.d0),
    cut as (select p.p, m.st, max(m.LYS_DATE) ld from m join p on m.CAL_DATE = p.c group by 1, 2),
    sd as (select D, ST_CD st, DIV, SUB_DIV, sum(SALE_V) s, sum(GM_V) gm from V2RETAIL.PULSE.CMD_SALES_DAY where D <= :asof group by 1, 2, 3, 4),
    cy as (select p.p, sd.st, sd.DIV, sd.SUB_DIV, sum(sd.s) s, sum(sd.gm) gm from sd join p on sd.D >= p.f group by 1, 2, 3, 4),
    ly as (select p.p, m.st, sd.DIV, sd.SUB_DIV, sum(sd.s) s from m join p on m.CAL_DATE >= p.f join sd on sd.st = m.st and sd.D = m.LYS_DATE
           group by 1, 2, 3, 4),
    lst as (select p, st, sum(s) s from ly group by 1, 2),
    x as (select coalesce(cy.p, ly.p) p, coalesce(cy.st, ly.st) st, coalesce(cy.DIV, ly.DIV, '(NONE)') dv, coalesce(cy.SUB_DIV, ly.SUB_DIV, '(NONE)') sd,
                 coalesce(cy.s, 0) s, coalesce(cy.gm, 0) gm, coalesce(ly.s, 0) ls
          from cy full join ly on ly.p = cy.p and ly.st = cy.st and ly.DIV = cy.DIV and ly.SUB_DIV = cy.SUB_DIV),
    xs as (select x.*, coalesce(v.OPENING_DATE <= coalesce(cut.ld, dateadd(year, -1, p.c)) and lst.s > 0 and v.CLOSED = 0, false) o
           from x join p on p.p = x.p left join V2RETAIL.PULSE.V_CMD_STORE v on v.ST_CD = x.st left join cut on cut.p = x.p and cut.st = x.st
           left join lst on lst.p = x.p and lst.st = x.st),
    lyd as (select mode(LYS_DATE) d from V2RETAIL.PULSE.V_MIS_LYSP_MAP where CAL_DATE = :asof),
    mc as (select MAJ_CAT, max(DIV) dv, max(SUB_DIV) sd from V2RETAIL.SILVER.HERO_SALE_DAILY, dt
           where DT between dateadd(day, -60, dt.d0) and dt.d0 group by 1),
    stk as (select iff(e.STOCK_DATE = :asof, 'CY', 'LY') w, mc.dv, mc.sd, sum(e.STK_VAL) v
            from V2RETAIL.PULSE.V_CEO_DW_STOCK e join mc on mc.MAJ_CAT = e.MAJ_CAT join (select distinct STORE_CODE from V2RETAIL.PULSE.RHD_SALES_STORE_SNAP) s on s.STORE_CODE = e.ST_CD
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
  exception when other then
    msg := sqlerrm;
    delete from V2RETAIL.PULSE.CMD_DECK_FACT where AS_OF = :asof and SEC = 'SALES_CAT';
    insert into V2RETAIL.PULSE.CMD_DECK_RUN (AS_OF, SEC, STATUS, ERROR) values (:asof, 'SALES_CAT', 'ERROR', :msg);
  end;
  return 'CMD deck sales ' || asof || ' done';
end;
$$;
