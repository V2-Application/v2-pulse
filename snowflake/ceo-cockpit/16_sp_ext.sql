CREATE OR REPLACE PROCEDURE V2RETAIL.PULSE.SP_CEO_CKPT_EXT(ASOF_IN DATE DEFAULT NULL)
RETURNS VARCHAR
LANGUAGE SQL
COMMENT = 'CEO Cockpit, change set of 2026-12-10: PO menu (pending POs, presentations, ASN), B&M division panel, HH/H/N/V/VV grades, stock per sq ft, Finance (banks, WC limits, collections, payments, dues, net cash, outlook) and new-store cost / payback. Runs after SP_CEO_CKPT_BUILD (which calls it) and writes its own rows only.'
EXECUTE AS OWNER
AS
$$
declare
  today_asof date default dateadd(day, -1, convert_timezone('Asia/Kolkata', current_timestamp())::date);
  asof date;
  live boolean;
  ms date;
  fys date;
  gj varchar;
  ok int default 0;
  bad int default 0;
  e varchar;
begin
  asof := coalesce(:ASOF_IN, :today_asof);
  live := (asof = today_asof);
  ms := date_trunc('month', :asof);
  fys := iff(month(:asof) >= 4, date_from_parts(year(:asof), 4, 1), date_from_parts(year(:asof) - 1, 4, 1));
  gj := to_varchar(year(:fys));           -- SAP fiscal year (April start): its POPER 000 rows carry the opening balances

  delete from V2RETAIL.PULSE.CEO_CKPT_RUN where AS_OF = :asof and SECTION like 'x\_%';

  -- x0. work tables (built before the transaction: DDL, even of a temporary table, would commit it). A failure here makes the
  --     finance / new-store sections below fail and log; the other sections still run.
  begin
    create or replace temporary table CEO_X_PAYLINE as
    with a as (select gjahr, belnr, racct, ltrim(nvl(lifnr, ''), '0') lf, budat,
                      iff(right(hsl, 1) = '-', -try_to_decimal(rtrim(hsl, '-'), 23, 2), try_to_decimal(hsl, 23, 2)) amt
               from V2RETAIL.BRONZE.ACDOCA where rldnr = '0L' and rbukrs = '1100' and poper <> '000'
                 and budat between to_char(:fys, 'YYYYMMDD') and to_char(:asof, 'YYYYMMDD')),
    bk as (select gjahr, belnr, max(budat) budat, sum(amt) bamt from a where racct like '23300%' group by 1, 2 having sum(amt) <> 0),
    o as (select a.gjahr, a.belnr, a.racct, a.lf, a.amt from a join bk using (gjahr, belnr) where a.racct not like '23300%' and a.racct not like '6209%')
    select bk.gjahr, bk.belnr, bk.budat, bk.bamt, o.racct, o.lf, o.amt,
           o.amt / nullif(sum(iff(o.amt > 0, o.amt, 0)) over (partition by bk.gjahr, bk.belnr), 0) shr_dr,
           o.amt / nullif(sum(iff(o.amt < 0, o.amt, 0)) over (partition by bk.gjahr, bk.belnr), 0) shr_cr
    from bk join o on o.gjahr = bk.gjahr and o.belnr = bk.belnr;

    -- service-vendor class from the vendor's invoices of the last 12 months
    create or replace temporary table CEO_X_VCLASS as
    with v as (select distinct lf from CEO_X_PAYLINE where lf <> '' and bamt < 0),
    inv as (select a.gjahr, a.belnr, max(ltrim(a.lifnr, '0')) lf
            from V2RETAIL.BRONZE.ACDOCA a join v on v.lf = ltrim(a.lifnr, '0')
            where a.rldnr = '0L' and a.rbukrs = '1100' and a.racct like '132%' and a.budat between to_char(dateadd(year, -1, :asof), 'YYYYMMDD') and to_char(:asof, 'YYYYMMDD')
              and right(a.hsl, 1) = '-' group by 1, 2),
    gm as (select gl_account, case group_gl when '01 RENT' then 'RENT' when '04 POWER & FUEL' then 'ELEC' end k from V2RETAIL.BRONZE.PNL_GL_MAP
           where group_gl in ('01 RENT', '04 POWER & FUEL')),
    l as (select inv.lf, case when gm.k is not null then gm.k when a.racct like '2101%' or a.racct like '2140%' or a.racct like '2150%' then 'CAPEX' else 'OTHER' end k,
                 iff(right(a.hsl, 1) = '-', -try_to_decimal(rtrim(a.hsl, '-'), 23, 2), try_to_decimal(a.hsl, 23, 2)) amt
          from V2RETAIL.BRONZE.ACDOCA a join inv on inv.gjahr = a.gjahr and inv.belnr = a.belnr
          left join gm on gm.gl_account = a.racct
          where a.rldnr = '0L' and a.rbukrs = '1100' and a.budat between to_char(dateadd(year, -1, :asof), 'YYYYMMDD') and to_char(:asof, 'YYYYMMDD')
            and a.racct not like '132%' and a.racct not like '242%' and a.racct not like '143%')
    select lf, max_by(k, s) cls from (select lf, k, sum(amt) s from l where amt > 0 group by 1, 2) group by lf;

    create or replace temporary table CEO_X_PAY as
    with vg as (select ltrim(lifnr, '0') lf, max(ktokk) kt, max(name1) nm from V2RETAIL.BRONZE.LFA1 group by 1),
    sk as (select saknr, max(txt50) txt50 from V2RETAIL.BRONZE.SKAT group by 1)
    select p.budat, p.gjahr, p.belnr, -p.bamt * p.shr_dr amt,
           case when p.lf <> '' and vg.kt in ('ZDTV', 'ZSUB', 'ZFCC') then 'VENDORS'
                when p.lf <> '' then decode(vc.cls, 'RENT', 'RENT', 'ELEC', 'ELEC', 'CAPEX', 'CAPEX', 'SERVICES')
                when p.racct like '1411%' or p.racct like '14311%' or p.racct like '1240%' or p.racct in ('1320000171', '1320000172', '1320000173') then 'SALARY'
                when p.racct like '142%' or p.racct like '1431%' or p.racct like '243%' then 'TAXES'
                when p.racct like '12%' or p.racct like '43%' then 'LOANS'
                when p.racct like '2300%' then 'FD'
                when p.racct like '2101%' or p.racct like '2140%' then 'CAPEX'
                else 'OTHER' end cat,
           iff(p.lf <> '', p.lf, p.racct) payee, iff(p.lf <> '', vg.nm, sk.txt50) payee_nm
    from CEO_X_PAYLINE p left join vg on vg.lf = p.lf and p.lf <> '' left join CEO_X_VCLASS vc on vc.lf = p.lf and p.lf <> ''
    left join sk on sk.saknr = p.racct
    where p.bamt < 0 and p.amt > 0;

    create or replace temporary table CEO_X_DUE as
    with oi as (
      select lifnr, shkzg, dmbtr, try_to_date(budat, 'YYYYMMDD') bd, zterm, zbd1t, null::date cd from V2RETAIL.BRONZE.BSIK
       where bukrs = '1100' and blart <> 'RF' and hkont like '132%' and hkont not in ('1320000011', '1320000012', '1320000014', '1320000170')
         and budat <= to_char(:asof, 'YYYYMMDD')
      union all
      select lifnr, shkzg, dmbtr, coalesce(try_to_date(budat, 'YYYYMMDD'), try_to_date(left(budat, 10), 'YYYY-MM-DD')), zterm, zbd1t,
             coalesce(try_to_date(augdt, 'YYYYMMDD'), try_to_date(left(augdt, 10), 'YYYY-MM-DD'))
        from V2RETAIL.BRONZE.BSAK
       where bukrs = '1100' and blart <> 'RF' and hkont like '132%' and hkont not in ('1320000011', '1320000012', '1320000014', '1320000170')
         and coalesce(try_to_date(budat, 'YYYYMMDD'), try_to_date(left(budat, 10), 'YYYY-MM-DD')) <= :asof
         and coalesce(try_to_date(augdt, 'YYYYMMDD'), try_to_date(left(augdt, 10), 'YYYY-MM-DD')) >= :ms)
    select ltrim(lifnr, '0') lf, iff(left(ltrim(lifnr, '0'), 1) = '2', 'TRADING', 'NON_TRADING') seg,
           iff(shkzg = 'H', 1, -1) * try_to_decimal(dmbtr, 23, 2) amt,
           dateadd(day, iff(coalesce(zterm, '') <> '', coalesce(try_to_number(zbd1t), 0), 0), bd) due, cd, iff(coalesce(zterm, '') = '', 1, 0) nt
    from oi;

    create table if not exists V2RETAIL.PULSE.CEO_NSO_OPEN_STOCK (ST_CD varchar, OPEN_DT date, STOCK_DT date, STK_VAL number(22,2), STK_QTY number(22,2),
      BUILT_AT timestamp_ntz default convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz);
    insert into V2RETAIL.PULSE.CEO_NSO_OPEN_STOCK (ST_CD, OPEN_DT, STOCK_DT, STK_VAL, STK_QTY)
    with s as (select upper(trim(store_code)) st, min(opening_date) od from V2RETAIL.GOLD.MIS_STORE_ATTR
               where opening_date between :fys and :asof group by 1),
    n as (select s.* from s where not exists (select 1 from V2RETAIL.PULSE.CEO_NSO_OPEN_STOCK c where c.ST_CD = s.st)),
    x as (select e.werks st, e.stock_date::date dt, sum(e.labst_dmbtr) v, sum(e.labst) q
          from V2RETAIL.BRONZE.ET_STOCK_DATA e join n on n.st = e.werks
          where e.stock_date::date between dateadd(day, -1, n.od) and dateadd(day, 7, n.od)
            and e.stock_date >= (select dateadd(day, -1, min(od)) from n) group by 1, 2 having sum(e.labst_dmbtr) > 0)
    select n.st, n.od, min(x.dt), max_by(x.v, -datediff(day, '2000-01-01', x.dt)), max_by(x.q, -datediff(day, '2000-01-01', x.dt))
    from n join x on x.st = n.st group by n.st, n.od;

    create or replace temporary table CEO_X_NSO as
    with s as (select upper(trim(a.store_code)) st, min(a.opening_date) od, max(a.store_name) nm, max(a.area_sqft) area, max(a.zone_code) z, max(a.state) state
               from V2RETAIL.GOLD.MIS_STORE_ATTR a where a.opening_date between :fys and :asof group by 1
               union all
               select upper(trim(m.st_cd)), null, max(a.store_name), max(a.area_sqft), max(a.zone_code), max(a.state)
               from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER m left join V2RETAIL.GOLD.MIS_STORE_ATTR a on upper(trim(a.store_code)) = upper(trim(m.st_cd))
               where upper(trim(m.old_new)) = 'UPC' and not exists (select 1 from V2RETAIL.GOLD.MIS_STORE_ATTR x where upper(trim(x.store_code)) = upper(trim(m.st_cd))
                                                                      and x.opening_date between :fys and :asof)
               group by 1),
    gm as (select gl_account, group_gl, gl_name from V2RETAIL.BRONZE.PNL_GL_MAP),
    a as (select upper(trim(a.prctr)) st, a.gjahr, a.belnr, a.racct, try_to_date(a.budat, 'YYYYMMDD') bd,
                 iff(right(a.hsl, 1) = '-', -try_to_decimal(rtrim(a.hsl, '-'), 23, 2), try_to_decimal(a.hsl, 23, 2)) amt
          from V2RETAIL.BRONZE.ACDOCA a join s on s.st = upper(trim(a.prctr))
          where a.rldnr = '0L' and a.rbukrs = '1100' and a.poper <> '000' and a.budat between to_char(dateadd(day, -400, :fys), 'YYYYMMDD') and to_char(:asof, 'YYYYMMDD')),
    h as (select a.*, s.od,
                 case when a.racct in ('2101000010', '2101000030', '2101000060', '2101000070') or a.racct like '2140%' then 'FITOUT'
                      when a.racct in ('2101000040', '2101000050') then 'FIXTURE'
                      when a.racct in ('2101000020', '2101000021') then 'IT'
                      when a.racct like '2234%' or a.racct like '2231%' then 'DEPOSIT'
                      when a.racct like '2150%' or gm.gl_name ilike '%new store brokerage%' or gm.gl_name ilike '%NSO PROJECT%' then 'OTHER'
                      when gm.group_gl = '06 MARKETING' and a.bd between dateadd(day, -90, coalesce(s.od, :asof)) and dateadd(day, 30, coalesce(s.od, :asof)) then 'LAUNCH'
                      when gm.group_gl in ('01 RENT', '02 EMPLOYEES COST') and (s.od is null or a.bd < s.od) then 'PREOPEN'
                 end hd
          from a join s on s.st = a.st left join gm on gm.gl_account = a.racct),
    -- GST: store capex reaches the store as a goods issue into the asset (WA documents), so the input GST paid on the purchase
    -- cannot be traced to a store; it is estimated at NSO_GST_RATE (default 18%) of fit-out + fixtures + IT
    gst as (select st, 'GST' hd, sum(amt) * coalesce((select VAL from V2RETAIL.PULSE.CEO_CKPT_SETTING where KEY = 'NSO_GST_RATE'), 0.18) amt
            from h where hd in ('FITOUT', 'FIXTURE', 'IT') group by 1)
    select s.st, s.nm, s.z, s.state, s.area, s.od, x.hd, x.amt
    from s join (select st, hd, sum(amt) amt from h where hd is not null group by 1, 2
                 union all select st, hd, amt from gst
                 union all select ST_CD, 'STOCK', STK_VAL from V2RETAIL.PULSE.CEO_NSO_OPEN_STOCK) x on x.st = s.st
    union all select s.st, s.nm, s.z, s.state, s.area, s.od, null, null from s;
  exception when other then
    e := sqlerrm;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'x_prepare', 'FAILED', :e);
  end;

  begin transaction;
  delete from V2RETAIL.PULSE.CEO_CKPT_CELL where AS_OF = :asof and ROW_CODE in
    ('POPND', 'PPT', 'ASNRDY', 'BM_SALE', 'BM_GM', 'BM_GRC', 'BM_OTB', 'BM_BUY', 'BM_POPND', 'GRADE', 'INV_PSF',
     'FIN_BANK', 'FIN_COLL', 'FIN_CASH', 'FIN_PAID', 'FIN_DUE', 'FIN_NET', 'FIN_OUTLOOK', 'NSO', 'NSO_UC');
  delete from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE in
    ('POPNDDIV', 'PPTDIV', 'ASNDIV', 'GRADEDIV', 'STPSF', 'BANK', 'CASHST', 'PAIDV', 'DUEV', 'NSOST', 'NSOHD');
  delete from V2RETAIL.PULSE.CEO_CKPT_FRESH where AS_OF = :asof and ROW_CODE in
    ('POPND', 'PPT', 'ASNRDY', 'BM_SALE', 'BM_BUY', 'GRADE', 'INV_PSF', 'FIN_BANK', 'FIN_COLL', 'FIN_CASH', 'FIN_PAID', 'FIN_DUE', 'FIN_NET', 'NSO');

  -- division buckets of the B&M panel: Mens / Ladies / Kids, every other merchandise division = GM
  -- (non-merchandise divisions such as SCRAP, MKT_GIFT, FA, CO, FA_CO are left out)

  -- x1. PO MENU. Pending POs = GOLD.PO_PND_REPORT (latest AS_OF, merchandise divisions): pending pcs / value, ex-factory date passed,
  --     unreleased. Presentations = GOLD.V_SRM_PPT_PENDING (SRM PPT routing pending, latest snapshot, type PRES / V2PD).
  --     Goods ready, ASN pending = GOLD.V_SRM_ASN_READY (latest snapshot).
  begin
    -- POPNDDIV: M1 POs, M2 pending pcs, M3 pending value, M4 ex-factory passed value, M5 unreleased value, M6 ex-factory passed POs,
    --           M7 plan-PO value, M8 ad-hoc value; GRP1 = bucket
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, FLAGS)
    with p as (select * from V2RETAIL.GOLD.PO_PND_REPORT where AS_OF = (select max(AS_OF) from V2RETAIL.GOLD.PO_PND_REPORT where AS_OF <= :asof + 1)
                 and "DIV" in ('MENS', 'LADIES', 'KIDS', 'LS', 'GM_W', 'HH', 'CLN', 'HF', 'TA', 'FW', 'ST', 'SF', 'TG', 'SSNL', 'MA') and PEND_QTY > 0)
    select :asof, 'POPNDDIV', 'TD', "DIV", "DIV", iff("DIV" in ('MENS', 'LADIES', 'KIDS'), "DIV", 'GM'), null,
           count(distinct PO_NUMBER), sum(PEND_QTY), sum(PEND_VAL), sum(iff(EX_FAC_DT < :asof, PEND_VAL, 0)), sum(iff(PO_STATS = 'UNRELEASE', PEND_VAL, 0)),
           count(distinct iff(EX_FAC_DT < :asof, PO_NUMBER, null)), sum(iff(ADHOC_PLAN_PO = 'PLAN-PO', PEND_VAL, 0)), sum(iff(ADHOC_PLAN_PO = 'ADHOC', PEND_VAL, 0)),
           'POPND:' || iff("DIV" in ('MENS', 'LADIES', 'KIDS'), "DIV", 'GM')
    from p group by "DIV";

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY)
    with p as (select * from V2RETAIL.GOLD.PO_PND_REPORT where AS_OF = (select max(AS_OF) from V2RETAIL.GOLD.PO_PND_REPORT where AS_OF <= :asof + 1)
                 and "DIV" in ('MENS', 'LADIES', 'KIDS', 'LS', 'GM_W', 'HH', 'CLN', 'HF', 'TA', 'FW', 'ST', 'SF', 'TG', 'SSNL', 'MA') and PEND_QTY > 0)
    select :asof, 'POPND', 'ALL', 'TD', count(distinct PO_NUMBER), sum(PEND_VAL), sum(PEND_QTY) from p
    union all select :asof, 'POPND', 'EXF', 'TD', count(distinct PO_NUMBER), sum(PEND_VAL), sum(PEND_QTY) from p where EX_FAC_DT < :asof
    union all select :asof, 'POPND', 'UNREL', 'TD', count(distinct PO_NUMBER), sum(PEND_VAL), sum(PEND_QTY) from p where PO_STATS = 'UNRELEASE'
    union all select :asof, 'BM_POPND', iff("DIV" in ('MENS', 'LADIES', 'KIDS'), "DIV", 'GM'), 'TD', count(distinct PO_NUMBER), sum(PEND_VAL), sum(PEND_QTY) from p group by 2, 3;

    -- PPTDIV: one row per division x type; M1 pending, M2 older than 7 days since received, M3 average days since received,
    --         M4 at management approval (current step text has 'Approval')
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, FLAGS)
    select :asof, 'PPTDIV', 'TD', "Division" || ' · ' || "PPT Type", "Division", "PPT Type", iff("Division" in ('MENS', 'LADIES', 'KIDS'), "Division", 'GM'),
           count(*), count_if("Lot Ageing (days)" > 7), avg("Lot Ageing (days)"), count_if("Current Status" ilike '%approval%'),
           'PPT:' || "PPT Type" || iff(count_if("Lot Ageing (days)" > 7) > 0, ',PPT:GT7', '')
    from V2RETAIL.GOLD.V_SRM_PPT_PENDING where IS_LATEST_SNAPSHOT group by "Division", "PPT Type";

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, QTY, PCT)
    select :asof, 'PPT', "PPT Type", 'TD', count(*), count_if("Lot Ageing (days)" > 7), avg("Lot Ageing (days)")
    from V2RETAIL.GOLD.V_SRM_PPT_PENDING where IS_LATEST_SNAPSHOT group by "PPT Type"
    union all select :asof, 'PPT', 'GT7', 'TD', count_if("Lot Ageing (days)" > 7), count(*), null
    from V2RETAIL.GOLD.V_SRM_PPT_PENDING where IS_LATEST_SNAPSHOT;

    -- ASNDIV: M1 POs ready, M2 pcs, M3 POs ready over 3 days, M4 average days ready
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, FLAGS)
    select :asof, 'ASNDIV', 'TD', "Division", "Division", iff("Division" in ('MENS', 'LADIES', 'KIDS'), "Division", 'GM'), null,
           count(distinct "PO Number"), sum("Total Qty"), count(distinct iff(DAYS_READY > 3, "PO Number", null)), avg(DAYS_READY), ''
    from V2RETAIL.GOLD.V_SRM_ASN_READY where IS_LATEST_SNAPSHOT group by "Division";
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, QTY, PCT)
    select :asof, 'ASNRDY', 'ALL', 'TD', count(distinct "PO Number"), sum("Total Qty"), count(distinct iff(DAYS_READY > 3, "PO Number", null))
    from V2RETAIL.GOLD.V_SRM_ASN_READY where IS_LATEST_SNAPSHOT;
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'x_po_menu', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'x_po_menu', 'FAILED', :e);
  end;

  -- x2. B&M DIVISION PANEL (Mens / Ladies / Kids / GM): sale vs budget and GM from the cockpit's own DIV rows (same numbers as the
  --     Sale and Margin blocks), GRC against PR from the GRCPR cells, OTB from OTBDIV, buying mix ready-stock vs planned.
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT)
    with d as (select PERIOD, iff(ENT_CODE in ('MENS', 'LADIES', 'KIDS'), ENT_CODE, 'GM') b, M1 sale, M2 bgt, M4 gm, M8 sale_b
               from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'DIV' and coalesce(ST_GRP, 'ALL') = 'ALL'
                 and PERIOD in ('TD', 'MTD', 'YTD') and ENT_CODE not in ('SCRAP', 'MKT_GIFT', 'UNMAPPED'))
    select :asof, 'BM_SALE', b, PERIOD, count(*), sum(sale), sum(sale_b), sum(bgt), sum(sale_b) / nullif(sum(bgt), 0) from d group by b, PERIOD
    union all select :asof, 'BM_GM', b, PERIOD, count(*), sum(gm), sum(sale), null, sum(gm) / nullif(sum(sale), 0) from d group by b, PERIOD;

    -- GRC against PR per bucket (TD = this month to date): VAL GRC pcs capped at PR, BGT PR pcs, QTY over PR, PCT achievement, NOTE pace
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, NOTE)
    select :asof, 'BM_GRC', iff(CELL_CODE in ('MENS', 'LADIES', 'KIDS'), CELL_CODE, 'GM'), 'TD', sum(N), sum(VAL), sum(QTY), sum(BGT),
           sum(VAL) / nullif(sum(BGT), 0), max(NOTE)
    from V2RETAIL.PULSE.CEO_CKPT_CELL where AS_OF = :asof and ROW_CODE = 'GRCPR' and CELL_CODE <> 'CUR' and CELL_CODE <> '(not in menu)' group by 3;

    -- OTB per bucket: QTY current-month OTB pcs, BGT current-month budget pcs, VAL future-months OTB pcs, N divisions over-bought now
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT)
    select :asof, 'BM_OTB', iff(ENT_CODE in ('MENS', 'LADIES', 'KIDS'), ENT_CODE, 'GM'), 'TD', count_if(M1 < 0), sum(M2), sum(M1), sum(M5), sum(M1) / nullif(sum(M5), 0)
    from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'OTBDIV' and ENT_CODE <> '(not in menu)' group by 3;

    -- buying mix (user choice 2026-12-10): merchandise PO value raised (ZMNB to the RDCs, as the PO row) split by vendor type:
    -- ready-stock = trading vendors that delivered 75%+ of their last-12-month GRC within 30 days of the PO
    -- (PULSE.V_MST_READY_STOCK_VENDOR, the B&M master rule); everything else = planned. VAL ready, BGT all PO value, PCT ready share.
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT)
    with rv as (select distinct VND_CD v from V2RETAIL.PULSE.V_MST_READY_STOCK_VENDOR),
    l as (select iff(l.div in ('MENS', 'LADIES', 'KIDS'), l.div, 'GM') b, l.bedat, l.po_val, rv.v is not null rdy, ltrim(l.lifnr, '0') lf
          from V2RETAIL.MIS_REPORTS.PO_DELPERF_LINES l left join rv on rv.v = ltrim(l.lifnr, '0')
          where l.bsart = 'ZMNB' and l.werks in ('DH24', 'DW01', 'DK04') and nvl(trim(l.loekz), '') = ''
            and l.bedat between to_char(:fys, 'YYYYMMDD') and to_char(:asof, 'YYYYMMDD')
            and l.div not in ('SCRAP', 'MKT_GIFT', 'FA', 'CO', 'FA_CO', 'FA_SERVICES')),
    per as (select 'MTD' p, to_char(:ms, 'YYYYMMDD') f union all select 'YTD', to_char(:fys, 'YYYYMMDD'))
    select :asof, 'BM_BUY', b, per.p, count(distinct iff(rdy, lf, null)), sum(iff(rdy, po_val, 0)), sum(iff(rdy, 0, po_val)), sum(po_val),
           sum(iff(rdy, po_val, 0)) / nullif(sum(po_val), 0)
    from l join per on l.bedat >= per.f group by b, per.p
    union all
    select :asof, 'BM_BUY', 'ALL', per.p, count(distinct iff(rdy, lf, null)), sum(iff(rdy, po_val, 0)), sum(iff(rdy, 0, po_val)), sum(po_val),
           sum(iff(rdy, po_val, 0)) / nullif(sum(po_val), 0)
    from l join per on l.bedat >= per.f group by per.p;

    -- HH / H / N / V / VV article grades (SRM vendor performance, latest snapshot; user choice: article counts). Cells GRADE
    -- '<bucket>:<grade>' and 'ALL:<grade>' (N = articles); drill GRADEDIV per division: M1..M5 = HH, H, N, V, VV, M6 qualified, M7 MTD sale
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, FLAGS)
    select :asof, 'GRADEDIV', 'TD', DIVISION, DIVISION, iff(DIVISION in ('MENS', 'LADIES', 'KIDS'), DIVISION, 'GM'), null,
           sum(HH_COUNT), sum(H_COUNT), sum(N_COUNT), sum(V_COUNT), sum(VV_COUNT), sum(QUALIFIED_ARTICLES), sum(MTD_SALES), ''
    from V2RETAIL.BRONZE.SRM_VENDOR_PERF_MV
    where SNAPSHOT_DATE = (select max(SNAPSHOT_DATE) from V2RETAIL.BRONZE.SRM_VENDOR_PERF_MV where SNAPSHOT_DATE <= :asof + 1)
      and DIVISION not in ('SCRAP', 'MKT_GIFT', 'FA', 'CO', 'MA') and nvl(HH_COUNT + H_COUNT + N_COUNT + V_COUNT + VV_COUNT, 0) > 0
    group by DIVISION;
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N)
    with d as (select GRP1 b, M1, M2, M3, M4, M5 from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'GRADEDIV'
               union all select 'ALL', M1, M2, M3, M4, M5 from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'GRADEDIV'),
    s as (select b, sum(M1) hh, sum(M2) h, sum(M3) n, sum(M4) v, sum(M5) vv from d group by b)
    select :asof, 'GRADE', b || ':' || g, 'TD', c from s unpivot (c for g in (hh, h, n, v, vv));
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'x_bm_panel', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'x_bm_panel', 'FAILED', :e);
  end;

  -- x3. STOCK PER SQ FT: company stock (INV_CO, CEO Command Centre basis) and store stock (STSTK, APP + GM) over the trading
  --     stores' area (GOLD.MIS_STORE_ATTR.AREA_SQFT). FLOOR = main stock #0001 only. Per store: drill STPSF.
  begin
    -- STPSF: M1 all store stock, M2 #0001 stock, M3 area, M4 stock / sq ft, M5 #0001 / sq ft, M6 #0001 pcs / sq ft, M7 sale PSF this month
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, FLAGS, ST_GRP)
    with a as (select upper(trim(store_code)) st, max(area_sqft) area from V2RETAIL.GOLD.MIS_STORE_ATTR group by 1),
    s as (select ENT_CODE st, max(M6) psf from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'STORE' and PERIOD = 'MTD' group by 1)
    select :asof, 'STPSF', 'TD', d.ENT_CODE, d.ENT_NAME, d.GRP1, d.GRP2, d.M7, d.M1, a.area, d.M7 / a.area, d.M1 / a.area, d.M4 / a.area, s.psf, '', d.ST_GRP
    from V2RETAIL.PULSE.CEO_CKPT_DRILL d join a on a.st = d.ENT_CODE and a.area > 0 left join s on s.st = d.ENT_CODE
    where d.AS_OF = :asof and d.ENT_TYPE = 'STSTK';

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, PCT, ST_GRP)
    with d as (select d.*, iff(k.k = 'ALL', 'ALL', d.ST_GRP) g from V2RETAIL.PULSE.CEO_CKPT_DRILL d, (select 'ALL' k union all select 'BY') k
               where d.AS_OF = :asof and d.ENT_TYPE = 'STPSF' and (k.k = 'ALL' or d.ST_GRP in ('OLD', 'NEW', 'UPC')))
    select :asof, 'INV_PSF', 'STORE', 'TD', count(*), sum(M1), sum(M3), sum(M1) / nullif(sum(M3), 0), g from d group by g
    union all select :asof, 'INV_PSF', 'FLOOR', 'TD', count(*), sum(M2), sum(M3), sum(M2) / nullif(sum(M3), 0), g from d group by g
    union all
    select :asof, 'INV_PSF', 'CO', 'TD', (select count(*) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'STPSF'),
           c.VAL, (select sum(M3) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'STPSF'),
           c.VAL / nullif((select sum(M3) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'STPSF'), 0), 'ALL'
    from V2RETAIL.PULSE.CEO_CKPT_CELL c where c.AS_OF = :asof and c.ROW_CODE = 'INV_CO' and c.CELL_CODE = 'ALL' and c.PERIOD = 'TD';
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'x_inv_psf', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'x_inv_psf', 'FAILED', :e);
  end;

  -- x4. FINANCE, all from SAP (BRONZE.ACDOCA, company 1100, leading ledger; HSL is text with a trailing minus on credits).
  -- x4a. Bank book balance per house bank (BRONZE.HOUSE_BANK_SNAPSHOT: GL 23300xxxx1 main + its out / in sub-accounts) as of the day:
  --      current fiscal year incl. the carried-forward opening (POPER 000). A negative balance on a cash-credit account = WC limit used.
  --      WCDL loans (GL names with WCDL) add to the used limit of their bank. Limits are entered by Finance (settings WC_LIMIT_<bank id>).
  begin
    -- BANK: M1 book balance, M2 cash-credit used, M3 WCDL outstanding, M4 limit, M5 unused limit, M6 last posting (yyyymmdd), M7 days since
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, FLAGS)
    with hb as (select left(hkont, 9) k9, max(hbkid) hb, max(hktid) acct, max(bankl) ifsc from V2RETAIL.BRONZE.HOUSE_BANK_SNAPSHOT
                where bukrs = '1100' and hkont is not null and snapshot_date = (select max(snapshot_date) from V2RETAIL.BRONZE.HOUSE_BANK_SNAPSHOT) group by 1),
    g as (select left(racct, 9) k9,
                 sum(iff(right(hsl, 1) = '-', -try_to_decimal(rtrim(hsl, '-'), 23, 2), try_to_decimal(hsl, 23, 2))) bal,
                 max(iff(poper <> '000', budat, null)) lastp
          from V2RETAIL.BRONZE.ACDOCA where rldnr = '0L' and rbukrs = '1100' and racct like '23300%' and gjahr = :gj
            and (poper = '000' or budat <= to_char(:asof, 'YYYYMMDD')) group by 1),
    wc as (select iff(t.txt50 ilike '%BOM%', 'BOM02', iff(t.txt50 ilike '%PNB%', 'PNB01', 'OTHER')) hb,
                  -sum(iff(right(a.hsl, 1) = '-', -try_to_decimal(rtrim(a.hsl, '-'), 23, 2), try_to_decimal(a.hsl, 23, 2))) os
           from V2RETAIL.BRONZE.ACDOCA a join (select saknr, max(txt50) txt50 from V2RETAIL.BRONZE.SKAT group by 1) t on t.saknr = a.racct
           where a.rldnr = '0L' and a.rbukrs = '1100' and a.racct like '1230%' and t.txt50 ilike '%WCDL%' and a.gjahr = :gj
             and (a.poper = '000' or a.budat <= to_char(:asof, 'YYYYMMDD')) group by 1),
    b as (select hb.hb, max(hb.acct) acct, max(hb.ifsc) ifsc, sum(g.bal) bal, max(g.lastp) lastp from hb join g on g.k9 = hb.k9 group by 1),
    lim as (select substr(KEY, 10) hb, VAL lim from V2RETAIL.PULSE.CEO_CKPT_SETTING where KEY like 'WC_LIMIT_%')
    select :asof, 'BANK', 'TD', b.hb,
           decode(left(b.hb, 3), 'AXB', 'Axis', 'BOI', 'Bank of India', 'BOM', 'Bank of Maharashtra', 'HDF', 'HDFC', 'ICI', 'ICICI', 'PNB', 'PNB', 'YSB', 'Yes Bank', b.hb)
             || ' · a/c ' || b.acct, b.ifsc, null,
           b.bal, greatest(-b.bal, 0), nvl(wc.os, 0), lim.lim, lim.lim - greatest(-b.bal, 0) - nvl(wc.os, 0),
           to_number(b.lastp), datediff(day, try_to_date(b.lastp, 'YYYYMMDD'), :asof),
           iff(datediff(day, try_to_date(b.lastp, 'YYYYMMDD'), :asof) > 3 and abs(b.bal) > 1e5, 'FIN_BANK:STALE', '')
    from b left join wc on wc.hb = b.hb left join lim on lim.hb = b.hb
    where abs(b.bal) >= 1000 or nvl(wc.os, 0) <> 0 or try_to_date(b.lastp, 'YYYYMMDD') >= :fys;

    -- FIN_BANK: CASH = positive balances, CCUSED = cash credit + WCDL used (BGT = limits entered, QTY = unused, N = banks with no limit yet),
    --           AVAIL = cash + unused limit; NET = sum of all balances (book)
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT)
    with d as (select * from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'BANK')
    select :asof, 'FIN_BANK', 'CASH', 'TD', count_if(M1 > 0), sum(greatest(M1, 0)), null, null, null from d
    union all select :asof, 'FIN_BANK', 'WCUSED', 'TD', count_if((M2 + M3) > 0 and M4 is null), sum(M2 + M3), sum(M5), sum(M4), sum(M2 + M3) / nullif(sum(M4), 0) from d
    union all select :asof, 'FIN_BANK', 'AVAIL', 'TD', count_if((M2 + M3) > 0 and M4 is null), sum(greatest(M1, 0)) + nvl(sum(greatest(M5, 0)), 0), sum(greatest(M5, 0)), null, null from d
    union all select :asof, 'FIN_BANK', 'NET', 'TD', count(*), sum(M1), null, null, null from d
    union all select :asof, 'FIN_BANK', 'STALE', 'TD', count_if(FLAGS like '%FIN_BANK:STALE%'), sum(iff(FLAGS like '%FIN_BANK:STALE%', M1, 0)), null, null, null from d;
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'x_fin_bank', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'x_fin_bank', 'FAILED', :e);
  end;

  -- x4b. COLLECTIONS: store collection GLs 2358* (cash 0010, cards / UPI 0013, 0015, 0017, 0018, 0019; credit notes 0011 left out).
  --      Collected = debits by the daily DC documents (what the stores reported); banked = credits (deposit / settlement entries).
  --      Store cash not yet deposited = balance of MOP-CASH 2358000010 per store (profit centre), this fiscal year incl. opening.
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, BGT, QTY, PCT)
    with a as (select budat, blart, racct, iff(right(hsl, 1) = '-', -try_to_decimal(rtrim(hsl, '-'), 23, 2), try_to_decimal(hsl, 23, 2)) amt
               from V2RETAIL.BRONZE.ACDOCA where rldnr = '0L' and rbukrs = '1100'
                 and racct in ('2358000010', '2358000013', '2358000015', '2358000017', '2358000018', '2358000019')
                 and budat between to_char(:fys, 'YYYYMMDD') and to_char(:asof, 'YYYYMMDD')),
    per as (select 'TD' p, to_char(:asof, 'YYYYMMDD') f union all select 'MTD', to_char(:ms, 'YYYYMMDD') union all select 'YTD', to_char(:fys, 'YYYYMMDD'))
    -- VAL banked, BGT collected (reported), QTY of which cash collected, PCT banked / collected
    select :asof, 'FIN_COLL', 'ALL', per.p, count(*), sum(iff(a.amt < 0 and a.blart <> 'DC', -a.amt, 0)), sum(iff(a.blart = 'DC' and a.amt > 0, a.amt, 0)),
           sum(iff(a.blart = 'DC' and a.amt > 0 and a.racct = '2358000010', a.amt, 0)),
           sum(iff(a.amt < 0 and a.blart <> 'DC', -a.amt, 0)) / nullif(sum(iff(a.blart = 'DC' and a.amt > 0, a.amt, 0)), 0)
    from a join per on a.budat >= per.f group by per.p;

    -- CASHST: M1 cash not deposited, M2 cash collected last 7 days, M3 days of cash held (M1 / daily cash), M4 last deposit (yyyymmdd),
    --         M5 days since last deposit, M6 all tenders not yet settled; FLAG FIN_CASH:GT2D = more than 2 days of cash held
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, FLAGS, ST_GRP)
    with a as (select upper(trim(prctr)) st, racct, budat, blart, poper,
                      iff(right(hsl, 1) = '-', -try_to_decimal(rtrim(hsl, '-'), 23, 2), try_to_decimal(hsl, 23, 2)) amt
               from V2RETAIL.BRONZE.ACDOCA where rldnr = '0L' and rbukrs = '1100' and gjahr = :gj
                 and racct in ('2358000010', '2358000013', '2358000015', '2358000017', '2358000018', '2358000019')
                 and (poper = '000' or budat <= to_char(:asof, 'YYYYMMDD'))),
    s as (select st, sum(iff(racct = '2358000010', amt, 0)) cash, sum(amt) allm,
                 sum(iff(racct = '2358000010' and blart = 'DC' and amt > 0 and poper <> '000' and budat > to_char(dateadd(day, -7, :asof), 'YYYYMMDD'), amt, 0)) c7,
                 max(iff(racct = '2358000010' and amt < 0 and blart <> 'DC' and poper <> '000', budat, null)) lastdep
          from a where nvl(st, '') <> '' group by 1),
    sg as (select upper(trim(st_cd)) st, case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                  when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    at as (select upper(trim(store_code)) st, max(store_name) nm, max(zone_code) z, max(region_code) r from V2RETAIL.GOLD.MIS_STORE_ATTR group by 1)
    select :asof, 'CASHST', 'TD', s.st, at.nm, at.z, at.r, s.cash, s.c7, s.cash / nullif(s.c7 / 7, 0), to_number(s.lastdep),
           datediff(day, try_to_date(s.lastdep, 'YYYYMMDD'), :asof), s.allm,
           iff(s.cash > 0 and s.cash / nullif(s.c7 / 7, 0) > coalesce((select VAL from V2RETAIL.PULSE.CEO_CKPT_SETTING where KEY = 'CASH_HELD_DAYS'), 2), 'FIN_CASH:GT2D', ''), coalesce(sg.g, 'OTHER')
    from s left join at on at.st = s.st left join sg on sg.st = s.st
    where abs(s.cash) >= 100 or abs(s.allm) >= 100;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY)
    select :asof, 'FIN_CASH', 'ALL', 'TD', count_if(M1 > 0), sum(greatest(M1, 0)), sum(M2) from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'CASHST'
    union all select :asof, 'FIN_CASH', 'GT2D', 'TD', count(*), sum(M1), null from V2RETAIL.PULSE.CEO_CKPT_DRILL
     where AS_OF = :asof and ENT_TYPE = 'CASHST' and FLAGS like '%FIN_CASH:GT2D%'
    union all select :asof, 'FIN_CASH', 'ALLMOP', 'TD', count_if(M6 > 0), sum(greatest(M6, 0)), null from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'CASHST';
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'x_fin_collect', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'x_fin_collect', 'FAILED', :e);
  end;

  -- x4c. PAYMENTS and NET CASH. A payment = a document whose bank lines (23300*) net to an outflow; its outflow is spread over the
  --      document's debit lines (so TDS / discount lines do not inflate it) and each debit line is classified:
  --      vendor lines by account group (ZDTV / ZSUB / ZFCC = goods vendors) or, for service vendors, by what their invoices of the last
  --      12 months were booked to (rent, electricity, new-store capex, else other services); salary 1411* / 14311* / 1240* and bonus / incentive / reimbursement payable 1320000171-173; taxes 142*,
  --      1431* (TDS), 243* (advance tax); loans & interest 12*, 43*; fixed deposits 2300* (money parked, shown apart); everything else other.
  --      Inter-unit clearing lines (6209*) are pass-through and left out, so the real payee lines carry the amount.
--      Money in = documents whose bank lines net to an inflow. Fixed-deposit placements are left out of both.
  begin

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL)
    with per as (select 'TD' p, to_char(:asof, 'YYYYMMDD') f union all select 'MTD', to_char(:ms, 'YYYYMMDD') union all select 'YTD', to_char(:fys, 'YYYYMMDD'))
    select :asof, 'FIN_PAID', cat, per.p, count(distinct belnr), sum(amt) from CEO_X_PAY join per on budat >= per.f group by cat, per.p
    union all
    select :asof, 'FIN_PAID', 'ALL', per.p, count(distinct belnr), sum(amt) from CEO_X_PAY join per on budat >= per.f where cat <> 'FD' group by per.p;

    -- PAIDV: one row per payee paid this month: M1 paid this month, M2 paid on the day, M3 payments this month; GRP1 = category
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, FLAGS)
    select :asof, 'PAIDV', 'TD', payee, max(payee_nm), cat, null, sum(amt), sum(iff(budat = to_char(:asof, 'YYYYMMDD'), amt, 0)), count(distinct belnr), 'FIN_PAID:' || cat
    from CEO_X_PAY where budat >= to_char(:ms, 'YYYYMMDD') group by payee, cat;

    -- money in / out by bank lines per document (fixed-deposit documents left out); COVER = weeks the available funds pay for, at the
    -- average weekly outflow of the last 28 days
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT)
    with fd as (select distinct gjahr, belnr from CEO_X_PAYLINE where racct like '2300%'),
    d as (select distinct p.gjahr, p.belnr, p.budat, p.bamt from CEO_X_PAYLINE p where not exists (select 1 from fd where fd.gjahr = p.gjahr and fd.belnr = p.belnr)),
    per as (select 'TD' p, to_char(:asof, 'YYYYMMDD') f union all select 'MTD', to_char(:ms, 'YYYYMMDD') union all select 'YTD', to_char(:fys, 'YYYYMMDD'))
    -- VAL net, QTY in, BGT out
    select :asof, 'FIN_NET', 'ALL', per.p, count(*), sum(bamt), sum(iff(bamt > 0, bamt, 0)), -sum(iff(bamt < 0, bamt, 0)) from d join per on d.budat >= per.f group by per.p
    union all
    select :asof, 'FIN_NET', 'L28', 'TD', count(*), sum(bamt), sum(iff(bamt > 0, bamt, 0)), -sum(iff(bamt < 0, bamt, 0)) from d
    where d.budat > to_char(dateadd(day, -28, :asof), 'YYYYMMDD');
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'x_fin_paid', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'x_fin_paid', 'FAILED', :e);
  end;

  -- x4d. TO BE PAID THIS MONTH (vendors, recon GL 132*, same item rules as Creditors overdue). Due date = posting date + ZBD1T days.
  --      Items with no payment terms in SAP have no due date: they are shown apart (NOTERMS), as the Creditors overdue row skips them too.
  --      Balance = open on the day and due by month-end (overdue included); paid so far = invoices cleared this month (BSAK).
  begin

    -- DUEV per vendor: M1 still to pay this month, M2 overdue, M3 due next 7 days, M4 paid this month (cleared), M5 due after this month,
    --   M6 open with no payment terms
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, FLAGS)
    with x as (select lf, seg,
                      sum(iff((cd is null or cd > :asof) and nt = 0 and due <= last_day(:asof), amt, 0)) bal,
                      sum(iff((cd is null or cd > :asof) and nt = 0 and due <= :asof, amt, 0)) od,
                      sum(iff((cd is null or cd > :asof) and nt = 0 and due between :asof + 1 and :asof + 7, amt, 0)) n7,
                      sum(iff(cd between :ms and :asof and amt > 0, amt, 0)) paid,
                      sum(iff((cd is null or cd > :asof) and nt = 0 and due > last_day(:asof), amt, 0)) later,
                      sum(iff((cd is null or cd > :asof) and nt = 1, amt, 0)) noterm
               from CEO_X_DUE group by 1, 2),
    vn as (select ltrim(lifnr, '0') lf, max(name1) nm from V2RETAIL.BRONZE.LFA1 group by 1)
    select :asof, 'DUEV', 'TD', x.lf, vn.nm, x.seg, null, x.bal, x.od, x.n7, x.paid, x.later, x.noterm,
           array_to_string(array_construct_compact('FIN_DUE:' || x.seg, iff(x.od > 0, 'FIN_DUE:OVERDUE', null), iff(x.n7 > 0, 'FIN_DUE:NEXT7', null),
                                                  iff(x.noterm > 0, 'FIN_DUE:NOTERMS', null)), ',')
    from x left join vn on vn.lf = x.lf where x.bal > 0 or x.paid > 0 or x.n7 > 0 or x.noterm > 0;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT)
    with d as (select * from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'DUEV'),
    s as (select 'ALL' k, * from d union all select GRP1, * from d)
    -- per segment: TOTAL (VAL total due = paid + balance), PAID, BAL, OVERDUE, NEXT7
    select :asof, 'FIN_DUE', k || ':TOTAL', 'TD', count_if(M1 > 0 or M4 > 0), sum(greatest(M1, 0)) + sum(M4), null, null from s group by k
    union all select :asof, 'FIN_DUE', k || ':PAID', 'TD', count_if(M4 > 0), sum(M4), null, null from s group by k
    union all select :asof, 'FIN_DUE', k || ':BAL', 'TD', count_if(M1 > 0), sum(greatest(M1, 0)), null, null from s group by k
    union all select :asof, 'FIN_DUE', k || ':OVERDUE', 'TD', count_if(M2 > 0), sum(greatest(M2, 0)), null, null from s group by k
    union all select :asof, 'FIN_DUE', k || ':NEXT7', 'TD', count_if(M3 > 0), sum(greatest(M3, 0)), null, null from s group by k
    union all select :asof, 'FIN_DUE', k || ':NOTERMS', 'TD', count_if(M6 > 0), sum(greatest(M6, 0)), null, null from s group by k;
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'x_fin_due', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'x_fin_due', 'FAILED', :e);
  end;

  -- x4e. COVER and FUND OUTLOOK, worked out from the rows above (replaces waiting for Finance to type it in):
  --      WEEKS = available funds / average weekly outflow of the last 28 days.
  --      MONTH = available funds + expected money in to month-end (28-day daily average x days left) - vendor dues still to pay this
  --              month - other outflows to month-end (28-day daily average of non-vendor payments x days left).
  --      WEEK  = available funds + 7 days of money in - vendor dues overdue and due in the next 7 days - 7 days of other outflows.
  --      NOTE carries the parts: 'avail|in|dues|other'.
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, VAL, QTY, BGT, PCT, NOTE)
    with v as (select
        (select VAL from V2RETAIL.PULSE.CEO_CKPT_CELL where AS_OF = :asof and ROW_CODE = 'FIN_BANK' and CELL_CODE = 'AVAIL') avail,
        (select QTY / 28 from V2RETAIL.PULSE.CEO_CKPT_CELL where AS_OF = :asof and ROW_CODE = 'FIN_NET' and CELL_CODE = 'L28') din,
        (select BGT / 28 from V2RETAIL.PULSE.CEO_CKPT_CELL where AS_OF = :asof and ROW_CODE = 'FIN_NET' and CELL_CODE = 'L28') dout,
        (select sum(amt) / 28 from CEO_X_PAY where budat > to_char(dateadd(day, -28, :asof), 'YYYYMMDD') and cat not in ('VENDORS', 'RENT', 'ELEC', 'CAPEX', 'SERVICES', 'FD')) doth,
        (select VAL from V2RETAIL.PULSE.CEO_CKPT_CELL where AS_OF = :asof and ROW_CODE = 'FIN_DUE' and CELL_CODE = 'ALL:BAL') dmon,
        (select VAL from V2RETAIL.PULSE.CEO_CKPT_CELL where AS_OF = :asof and ROW_CODE = 'FIN_DUE' and CELL_CODE = 'ALL:OVERDUE') dod,
        (select VAL from V2RETAIL.PULSE.CEO_CKPT_CELL where AS_OF = :asof and ROW_CODE = 'FIN_DUE' and CELL_CODE = 'ALL:NEXT7') d7,
        datediff(day, :asof, last_day(:asof)) left_d)
    select :asof, 'FIN_OUTLOOK', 'WEEKS', 'TD', avail, dout * 7, null, avail / nullif(dout * 7, 0), null from v
    union all
    select :asof, 'FIN_OUTLOOK', 'MONTH', 'TD', avail + din * left_d - nvl(dmon, 0) - nvl(doth, 0) * left_d, din * left_d, nvl(dmon, 0) + nvl(doth, 0) * left_d, null,
           round(avail) || '|' || round(din * left_d) || '|' || round(nvl(dmon, 0)) || '|' || round(nvl(doth, 0) * left_d) from v
    union all
    select :asof, 'FIN_OUTLOOK', 'WEEK', 'TD', avail + din * 7 - nvl(dod, 0) - nvl(d7, 0) - nvl(doth, 0) * 7, din * 7, nvl(dod, 0) + nvl(d7, 0) + nvl(doth, 0) * 7, null,
           round(avail) || '|' || round(din * 7) || '|' || round(nvl(dod, 0) + nvl(d7, 0)) || '|' || round(nvl(doth, 0) * 7) from v;
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'x_fin_outlook', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'x_fin_outlook', 'FAILED', :e);
  end;

  -- x5. NEW STORES: cost of this year's openings (GOLD.MIS_STORE_ATTR.OPENING_DATE in this fiscal year) by head, from SAP postings with
  --     profit centre = the store (ACDOCA), plus opening stock (BRONZE.ET_STOCK_DATA, value on the first snapshot from the day before
  --     opening, cached in PULSE.CEO_NSO_OPEN_STOCK). Heads:
  --       FITOUT  leasehold improvement, electrical, AC, generator, CWIP (2101000010/30/60/70, 2140*)
  --       FIXTURE furniture & fixtures, office equipment (2101000040/50)
  --       IT      computers, server & networking (2101000020/21)
  --       LAUNCH  marketing GLs (P&L group 06) from 90 days before to 30 days after opening
  --       DEPOSIT security deposits (2234*, 2231*)
  --       PREOPEN rent (group 01) and employee cost (group 02) before the opening date
  --       STOCK   opening stock
  --       GST     estimated: NSO_GST_RATE (18%) of fit-out + fixtures + IT (capex is issued from stock, its GST is not traceable per store)
  --       OTHER   stamp duty to capitalise (2150*), new-store brokerage, NSO project expense
  --     Budget = Rs per sq ft per head from settings NSO_BGT_<HEAD> x store area. Payback = total cost / average monthly contribution
  --     (GM - rent - power - employee cost) of the store's last up to 3 full months; stores under fit-out (status UPC) use the average
  --     contribution per sq ft of this year's openings. Committed for UPC stores = booked + store POs (ZMNT / ZSER) not yet billed.
  begin

    -- NSOHD: store x head: M1 actual, M2 budget (Rs / sq ft setting x area), M3 actual per sq ft
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, FLAGS)
    with hds as (select column1 hd from values ('FITOUT'), ('FIXTURE'), ('IT'), ('LAUNCH'), ('DEPOSIT'), ('PREOPEN'), ('STOCK'), ('GST'), ('OTHER')),
    s as (select distinct st, nm, area, od from CEO_X_NSO),
    a as (select st, hd, sum(amt) amt from CEO_X_NSO where hd is not null group by 1, 2),
    b as (select substr(KEY, 9) hd, VAL r from V2RETAIL.PULSE.CEO_CKPT_SETTING where KEY like 'NSO_BGT_%')
    select :asof, 'NSOHD', 'TD', s.st, s.nm, hds.hd, iff(s.od is null, 'UPC', 'OPENED'), nvl(a.amt, 0), b.r * s.area, nvl(a.amt, 0) / nullif(s.area, 0), ''
    from s cross join hds left join a on a.st = s.st and a.hd = hds.hd left join b on b.hd = hds.hd;

    -- NSOST per store: M1 total cost, M2 area, M3 cost per sq ft, M4 budget (null when no head has a rate), M5 budget per sq ft, M6 cost - budget,
    --   M7 average monthly contribution, M8 payback months, M9 payback month (yyyymm), M10 opening date (yyyymmdd), M11 committed, M12 still to pay
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, M9, M10, M11, M12, FLAGS, ST_GRP)
    with t as (select ENT_CODE st, max(ENT_NAME) nm, max(GRP2) k, sum(M1) cost, sum(M2) bgt from V2RETAIL.PULSE.CEO_CKPT_DRILL
               where AS_OF = :asof and ENT_TYPE = 'NSOHD' group by 1),
    s as (select distinct st, z, state, area, od from CEO_X_NSO),
    -- monthly contribution: MIS GM less rent, power and employee cost booked to the store, full months after the opening month
    mo as (select upper(trim(store_code)) st, date_trunc('month', sales_date) m, sum(gm_v) gm from V2RETAIL.GOLD.MIS_STORE_DAY
           where sales_date between :fys and last_day(dateadd(month, -1, :ms)) and upper(trim(store_code)) in (select st from s) group by 1, 2),
    ex as (select upper(trim(a.prctr)) st, date_trunc('month', try_to_date(a.budat, 'YYYYMMDD')) m,
                  sum(iff(right(a.hsl, 1) = '-', -try_to_decimal(rtrim(a.hsl, '-'), 23, 2), try_to_decimal(a.hsl, 23, 2))) amt
           from V2RETAIL.BRONZE.ACDOCA a join V2RETAIL.BRONZE.PNL_GL_MAP g on g.gl_account = a.racct
           where a.rldnr = '0L' and a.rbukrs = '1100' and g.group_gl in ('01 RENT', '02 EMPLOYEES COST', '04 POWER & FUEL')
             and a.budat between to_char(:fys, 'YYYYMMDD') and to_char(last_day(dateadd(month, -1, :ms)), 'YYYYMMDD')
             and upper(trim(a.prctr)) in (select st from s) group by 1, 2),
    c0 as (select mo.st, mo.m, mo.gm - nvl(ex.amt, 0) c, row_number() over (partition by mo.st order by mo.m desc) rn
           from mo join s on s.st = mo.st and s.od is not null and mo.m > date_trunc('month', s.od) left join ex on ex.st = mo.st and ex.m = mo.m),
    c as (select st, avg(c) c from c0 where rn <= 3 group by 1),
    cpsf as (select sum(c.c) / nullif(sum(s.area), 0) r from c join s on s.st = c.st where s.area > 0),
    kpsf as (select sum(t.cost) / nullif(sum(s.area), 0) r from t join s on s.st = t.st where t.k = 'OPENED' and s.area > 0),
    -- store POs for fit-out (ZMNT material / ZSER service, not deleted): value and what has been billed against them (EKBE invoices)
    po as (select p.werks st, p.ebeln, p.ebelp, try_to_decimal(p.netwr, 23, 2) v from V2RETAIL.BRONZE.EKPO p join V2RETAIL.BRONZE.EKKO k on k.ebeln = p.ebeln
           where k.bsart in ('ZMNT', 'ZSER') and nvl(trim(p.loekz), '') = '' and p.werks in (select st from s)),
    bl as (select b.ebeln, b.ebelp, sum(iff(b.shkzg = 'H', -1, 1) * try_to_decimal(b.dmbtr, 23, 2)) v from V2RETAIL.BRONZE.EKBE b
           where b.vgabe = '2' and b.ebeln in (select ebeln from po) group by 1, 2),
    pos as (select po.st, sum(po.v) pov, sum(greatest(po.v - nvl(bl.v, 0), 0)) unbilled from po left join bl on bl.ebeln = po.ebeln and bl.ebelp = po.ebelp group by 1)
    select :asof, 'NSOST', 'TD', t.st, t.nm, s.z, s.state, t.cost, s.area, t.cost / nullif(s.area, 0), t.bgt, t.bgt / nullif(s.area, 0), t.cost - t.bgt,
           coalesce(c.c, iff(t.k = 'UPC', (select r from cpsf) * s.area, null)),
           -- payback months; a store under fit-out is estimated on the larger of its committed cost and the average cost per sq ft of
           -- this year's openings, over the average contribution per sq ft of those stores
           iff(t.k = 'UPC', greatest(t.cost + nvl(pos.unbilled, 0), (select r from kpsf) * s.area) / nullif((select r from cpsf) * s.area, 0),
               iff(c.c > 0, t.cost / c.c, null)),
           iff(s.od is not null and c.c > 0, to_number(to_char(dateadd(month, ceil(t.cost / c.c), s.od), 'YYYYMM')), null),
           to_number(to_char(s.od, 'YYYYMMDD')),
           iff(t.k = 'UPC', t.cost + nvl(pos.unbilled, 0), null), iff(t.k = 'UPC', nvl(pos.unbilled, 0), null),
           array_to_string(array_construct_compact('NSO:' || t.k, iff(t.bgt > 0 and t.cost > t.bgt, 'NSO:OVERBGT', null),
                                                  iff(t.k = 'OPENED' and nvl(c.c, 0) <= 0 and s.od < dateadd(month, -2, :ms), 'NSO:NOPAY', null)), ','),
           t.k
    from t join s on s.st = t.st left join c on c.st = t.st left join pos on pos.st = t.st;

    -- NSO cells: per head (OPENED stores): VAL actual, BGT budget, QTY area, N stores, PCT actual per sq ft; ALL; per store average;
    -- NSO_UC: stores under fit-out: VAL committed, QTY still to pay, N stores
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, NOTE)
    with h as (select GRP1 hd, count(distinct ENT_CODE) n, sum(M1) v, sum(M2) b from V2RETAIL.PULSE.CEO_CKPT_DRILL
               where AS_OF = :asof and ENT_TYPE = 'NSOHD' and GRP2 = 'OPENED' group by 1),
    t as (select count(*) n, sum(M1) v, sum(M2) area, sum(M4) b, median(M8) pb, count_if(M8 is not null) npb
          from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'NSOST' and ST_GRP = 'OPENED')
    select :asof, 'NSO', h.hd, 'TD', h.n, h.v, t.area, h.b, h.v / nullif(t.area, 0), null from h, t
    union all select :asof, 'NSO', 'ALL', 'TD', n, v, area, b, v / nullif(area, 0), null from t
    union all select :asof, 'NSO', 'PERSTORE', 'TD', n, v / nullif(n, 0), area / nullif(n, 0), b / nullif(n, 0), null, null from t
    union all select :asof, 'NSO', 'PAYBACK', 'TD', npb, null, null, null, pb, null from t
    union all
    select :asof, 'NSO_UC', 'ALL', 'TD', count(*), sum(M11), sum(M12), null, median(M8), null
    from V2RETAIL.PULSE.CEO_CKPT_DRILL where AS_OF = :asof and ENT_TYPE = 'NSOST' and ST_GRP = 'UPC';
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'x_new_stores', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'x_new_stores', 'FAILED', :e);
  end;

  -- x6. freshness of the new rows (same table as the main build)
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_FRESH (AS_OF, ROW_CODE, SRC, SRC_REFRESHED_AT, DATA_DATE)
    with t as (select table_schema || '.' || table_name src, convert_timezone('Asia/Kolkata', last_altered)::timestamp_ntz ts
               from V2RETAIL.information_schema.tables
               where (table_schema, table_name) in (('GOLD', 'PO_PND_REPORT'), ('BRONZE', 'SRM_PPT_ROUTING_PENDING'), ('BRONZE', 'SRM_ASN_READY'),
                     ('BRONZE', 'SRM_VENDOR_PERF_MV'), ('BRONZE', 'ACDOCA'), ('BRONZE', 'BSIK'), ('MIS_REPORTS', 'PO_DELPERF_LINES'), ('BRONZE', 'DAY_WISE_ST_VAR_STOCK'),
                     ('GOLD', 'MIS_STORE_DAY'))),
    dd as (select 'GOLD.PO_PND_REPORT' src, (select max(AS_OF) from V2RETAIL.GOLD.PO_PND_REPORT) d
           union all select 'BRONZE.SRM_PPT_ROUTING_PENDING', (select max(SNAPSHOT_DATE) from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING)
           union all select 'BRONZE.SRM_VENDOR_PERF_MV', (select max(SNAPSHOT_DATE) from V2RETAIL.BRONZE.SRM_VENDOR_PERF_MV)
           union all select 'BRONZE.ACDOCA', (select max(try_to_date(budat, 'YYYYMMDD')) from V2RETAIL.BRONZE.ACDOCA
                                              where rldnr = '0L' and rbukrs = '1100' and racct = '2358000010' and blart = 'DC'
                                                and budat between to_char(dateadd(day, -10, :asof), 'YYYYMMDD') and to_char(:asof, 'YYYYMMDD'))
           union all select 'BRONZE.DAY_WISE_ST_VAR_STOCK', (select max(dt) from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK where dt <= :asof and src = 'ET_STOCK_DATA')
           union all select 'GOLD.MIS_STORE_DAY', (select max(sales_date) from V2RETAIL.GOLD.MIS_STORE_DAY where sales_date <= :asof and sale_v > 0)),
    m as (select column1 r, column2 src from values
          ('POPND', 'GOLD.PO_PND_REPORT'), ('PPT', 'BRONZE.SRM_PPT_ROUTING_PENDING'), ('ASNRDY', 'BRONZE.SRM_ASN_READY'), ('GRADE', 'BRONZE.SRM_VENDOR_PERF_MV'),
          ('BM_SALE', 'GOLD.MIS_STORE_DAY'), ('BM_BUY', 'MIS_REPORTS.PO_DELPERF_LINES'), ('INV_PSF', 'BRONZE.DAY_WISE_ST_VAR_STOCK'),
          ('FIN_BANK', 'BRONZE.ACDOCA'), ('FIN_COLL', 'BRONZE.ACDOCA'), ('FIN_CASH', 'BRONZE.ACDOCA'), ('FIN_PAID', 'BRONZE.ACDOCA'),
          ('FIN_DUE', 'BRONZE.BSIK'), ('FIN_NET', 'BRONZE.ACDOCA'), ('NSO', 'BRONZE.ACDOCA'))
    select :asof, m.r, m.src, t.ts, dd.d from m left join t on t.src = m.src left join dd on dd.src = m.src;
  exception when other then
    e := sqlerrm;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'x_freshness', 'FAILED', :e);
  end;

  commit;
  return 'CEO cockpit extension ' || :asof || ': ' || ok || ' sections ok, ' || bad || ' failed';
end;
$$;
