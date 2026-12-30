-- VENDOR WISE MAJ CAT WISE CAPACITY VS PLAN VS PO RAISE (30-Dec-2026, V2Pulse Reports > SOURCING > T&A > VENDOR MANAGEMENT,
-- the MIS Excel grid /mis/vnd-mj-cap, pulse/modules/mis_vnd_mj_cap_explorer.py). Format: the team's Excel
-- "VENDOR WISE MAJ CAT WISE REPORT.xlsx" - one row per vendor x MAJ CAT, 13 months (this month + 12), per month:
-- V2 CAP, V2 PLAN, V2PO, V2 PO GRC, OTB FOR VEND (= PLAN - PO), CAP VS PLAN %, PL VS PO RAISE %, V2 CAP VS PO RAISE %.
--
-- Sources (chosen by the user on 30-Dec-2026; nothing holds capacity or plan per vendor x MAJ CAT x month):
--   V2 CAP     SAP ZVEND_CAPACITY.MONTH_PRD_CAP (pieces / month), one figure per vendor, the same every month.
--              CAP_VND = the vendor's figure (shown on each of its MAJ CAT rows). CAP_SH = that figure split over the vendor's
--              MAJ CATs by their share of its PO qty (basis below), so a row holding several vendors adds each vendor once.
--   V2 PLAN    GOLD.PRPO_OTB.BUDGET (PR budget per MAJ CAT x month) split across vendors by each vendor's share of the MAJ CAT's
--              PO qty (basis below). PRPO_OTB has no month after the 12th, so the 13th month has no plan.
--   V2PO       SAP POs of the 51 series (BSART ZMNB), not deleted: schedule-line qty (EKET.MENGE) by delivery month (EINDT).
--   V2 PO GRC  goods receipts on those POs (EKBE, VGABE 1, 102 / reversals subtracted) by posting month (BUDAT).
--   Share basis: 51-series PO schedule qty with delivery date from 12 months before this month to the end of the 13th month.
--   MAJ CAT / DIVISION / SUB DIVISION: ZMC_MASTER by the PO line's MATKL. Vendor name: LFA1.
-- Run as DATA_PLATFORM_ADMIN. Task: 09:15 and 15:15 IST (after GOLD.TASK_PRPO_OTB, hourly from 06:30).

create or replace procedure V2RETAIL.PULSE.SP_VND_MJ_CAP_PLAN_PO_REFRESH()
returns varchar
language sql
execute as owner
as
$$
declare n number;
begin
  create or replace temporary table T_VND_MJ_CAP as
  with td as (select date_trunc('month', convert_timezone('Asia/Kolkata', current_timestamp())::date) M0),
  win as (select M0, dateadd(month, -12, M0) B0, last_day(dateadd(month, 12, M0)) E12 from td),
  k as (
    select EBELN, ltrim(LIFNR, '0') VND_CD
    from V2RETAIL.BRONZE.EKKO
    where BSART = 'ZMNB' and left(EBELN, 2) = '51' and coalesce(LOEKZ, '') = ''
  ),
  p as (
    select p.EBELN, ltrim(p.EBELP, '0') EBELP, p.MATKL
    from V2RETAIL.BRONZE.EKPO p join k on k.EBELN = p.EBELN
    where coalesce(p.LOEKZ, '') = '' and p.MEINS = 'EA'
  ),
  -- EKET.EINDT and EKBE.BUDAT mix YYYYMMDD and ISO: parse by shape (try_to_date on a bare 8-digit string reads epoch seconds)
  s as (
    select e.EBELN, ltrim(e.EBELP, '0') EBELP,
           date_trunc('month', iff(e.EINDT like '____-__-__%', try_to_date(left(e.EINDT, 10), 'YYYY-MM-DD'), try_to_date(left(e.EINDT, 8), 'YYYYMMDD'))) M,
           try_to_decimal(e.MENGE, 18, 3) Q
    from V2RETAIL.BRONZE.EKET e join k on k.EBELN = e.EBELN
  ),
  g as (
    select b.EBELN, ltrim(b.EBELP, '0') EBELP,
           date_trunc('month', iff(b.BUDAT like '____-__-__%', try_to_date(left(b.BUDAT, 10), 'YYYY-MM-DD'), try_to_date(left(b.BUDAT, 8), 'YYYYMMDD'))) M,
           iff(b.SHKZG = 'H', -1, 1) * try_to_decimal(b.MENGE, 18, 3) Q
    from V2RETAIL.BRONZE.EKBE b join k on k.EBELN = b.EBELN
    where b.VGABE = '1'
  ),
  z as (select MATKL, any_value(DIVISION) DIVISION, any_value(SUB_DIVISION) SUB_DIV, any_value(MAJ_CAT) MAJ_CAT
        from V2RETAIL.BRONZE.ZMC_MASTER group by 1),
  line as (select p.EBELN, p.EBELP, k.VND_CD, coalesce(z.MAJ_CAT, '(NO MC) ' || p.MATKL) MAJ_CAT,
                  coalesce(z.DIVISION, '(NO MC)') DIVISION, coalesce(z.SUB_DIV, '(NO MC)') SUB_DIV
           from p join k on k.EBELN = p.EBELN left join z on z.MATKL = p.MATKL),
  po as (select l.VND_CD, l.MAJ_CAT, any_value(l.DIVISION) DIVISION, any_value(l.SUB_DIV) SUB_DIV, s.M, sum(s.Q) Q
         from s join line l on l.EBELN = s.EBELN and l.EBELP = s.EBELP, win
         where s.M between win.B0 and win.E12 and s.Q > 0
         group by 1, 2, 5),
  grc as (select l.VND_CD, l.MAJ_CAT, any_value(l.DIVISION) DIVISION, any_value(l.SUB_DIV) SUB_DIV, g.M, sum(g.Q) Q
          from g join line l on l.EBELN = g.EBELN and l.EBELP = g.EBELP, win
          where g.M between win.M0 and win.E12
          group by 1, 2, 5),
  -- shares over the basis window
  bas as (select VND_CD, MAJ_CAT, sum(Q) Q from po group by 1, 2),
  sh as (select VND_CD, MAJ_CAT,
                Q / nullif(sum(Q) over (partition by MAJ_CAT), 0) MJ_SHARE,    -- vendor's part of the MAJ CAT (splits PLAN)
                Q / nullif(sum(Q) over (partition by VND_CD), 0) VND_SHARE    -- MAJ CAT's part of the vendor (splits CAP)
         from bas),
  keys as (select VND_CD, MAJ_CAT, any_value(DIVISION) DIVISION, any_value(SUB_DIV) SUB_DIV
           from (select VND_CD, MAJ_CAT, DIVISION, SUB_DIV from po union all select VND_CD, MAJ_CAT, DIVISION, SUB_DIV from grc) group by 1, 2),
  cap as (select ltrim(LIFNR, '0') VND_CD, try_to_decimal(MONTH_PRD_CAP, 18, 0) CAP
          from V2RETAIL.BRONZE.ZVEND_CAPACITY
          qualify row_number() over (partition by ltrim(LIFNR, '0') order by ERDAT desc nulls last) = 1),
  nm as (select ltrim(LIFNR, '0') VND_CD, NAME1 from V2RETAIL.BRONZE.LFA1
         qualify row_number() over (partition by ltrim(LIFNR, '0') order by NAME1 nulls last) = 1),
  bgt as (select MAJ_CAT, to_date(MONTH_KEY || '01', 'YYYYMMDD') M, sum(BUDGET) BUDGET from V2RETAIL.GOLD.PRPO_OTB group by 1, 2),
  mon as (select seq4() I, dateadd(month, seq4(), td.M0) M from td, table(generator(rowcount => 13))),
  cell as (
    select k.VND_CD, k.MAJ_CAT, mon.I,
           b.BUDGET * sh.MJ_SHARE PLAN_Q, po.Q PO_Q, grc.Q GRC_Q
    from keys k cross join mon
    left join sh on sh.VND_CD = k.VND_CD and sh.MAJ_CAT = k.MAJ_CAT
    left join bgt b on b.MAJ_CAT = k.MAJ_CAT and b.M = mon.M
    left join po on po.VND_CD = k.VND_CD and po.MAJ_CAT = k.MAJ_CAT and po.M = mon.M
    left join grc on grc.VND_CD = k.VND_CD and grc.MAJ_CAT = k.MAJ_CAT and grc.M = mon.M
  ),
  wide as (
    select VND_CD, MAJ_CAT,
      sum(iff(I = 0, PLAN_Q, null)) M00_PLAN, sum(iff(I = 0, PO_Q, null)) M00_PO, sum(iff(I = 0, GRC_Q, null)) M00_GRC,
      sum(iff(I = 1, PLAN_Q, null)) M01_PLAN, sum(iff(I = 1, PO_Q, null)) M01_PO, sum(iff(I = 1, GRC_Q, null)) M01_GRC,
      sum(iff(I = 2, PLAN_Q, null)) M02_PLAN, sum(iff(I = 2, PO_Q, null)) M02_PO, sum(iff(I = 2, GRC_Q, null)) M02_GRC,
      sum(iff(I = 3, PLAN_Q, null)) M03_PLAN, sum(iff(I = 3, PO_Q, null)) M03_PO, sum(iff(I = 3, GRC_Q, null)) M03_GRC,
      sum(iff(I = 4, PLAN_Q, null)) M04_PLAN, sum(iff(I = 4, PO_Q, null)) M04_PO, sum(iff(I = 4, GRC_Q, null)) M04_GRC,
      sum(iff(I = 5, PLAN_Q, null)) M05_PLAN, sum(iff(I = 5, PO_Q, null)) M05_PO, sum(iff(I = 5, GRC_Q, null)) M05_GRC,
      sum(iff(I = 6, PLAN_Q, null)) M06_PLAN, sum(iff(I = 6, PO_Q, null)) M06_PO, sum(iff(I = 6, GRC_Q, null)) M06_GRC,
      sum(iff(I = 7, PLAN_Q, null)) M07_PLAN, sum(iff(I = 7, PO_Q, null)) M07_PO, sum(iff(I = 7, GRC_Q, null)) M07_GRC,
      sum(iff(I = 8, PLAN_Q, null)) M08_PLAN, sum(iff(I = 8, PO_Q, null)) M08_PO, sum(iff(I = 8, GRC_Q, null)) M08_GRC,
      sum(iff(I = 9, PLAN_Q, null)) M09_PLAN, sum(iff(I = 9, PO_Q, null)) M09_PO, sum(iff(I = 9, GRC_Q, null)) M09_GRC,
      sum(iff(I = 10, PLAN_Q, null)) M10_PLAN, sum(iff(I = 10, PO_Q, null)) M10_PO, sum(iff(I = 10, GRC_Q, null)) M10_GRC,
      sum(iff(I = 11, PLAN_Q, null)) M11_PLAN, sum(iff(I = 11, PO_Q, null)) M11_PO, sum(iff(I = 11, GRC_Q, null)) M11_GRC,
      sum(iff(I = 12, PLAN_Q, null)) M12_PLAN, sum(iff(I = 12, PO_Q, null)) M12_PO, sum(iff(I = 12, GRC_Q, null)) M12_GRC
    from cell group by 1, 2
  )
  select k.VND_CD, coalesce(nm.NAME1, k.VND_CD) VND_NM, k.DIVISION, k.SUB_DIV, k.MAJ_CAT,
         k.VND_CD || '|' || k.MAJ_CAT LINE_KEY,
         row_number() over (order by try_to_number(k.VND_CD), k.VND_CD, k.DIVISION, k.SUB_DIV, k.MAJ_CAT) S_NO,
         iff(c.CAP > 0, c.CAP, null) CAP_VND,
         iff(c.CAP > 0, round(c.CAP * coalesce(sh.VND_SHARE, 0), 3), null) CAP_SH,
         round(sh.MJ_SHARE * 100, 2) VND_MJ_SHARE_PCT,
         (select M0 from td) M0,
         w.* exclude (VND_CD, MAJ_CAT),
         convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz LAST_REFRESHED
  from keys k
  join wide w on w.VND_CD = k.VND_CD and w.MAJ_CAT = k.MAJ_CAT
  left join sh on sh.VND_CD = k.VND_CD and sh.MAJ_CAT = k.MAJ_CAT
  left join cap c on c.VND_CD = k.VND_CD
  left join nm on nm.VND_CD = k.VND_CD;

  select count(*) into :n from T_VND_MJ_CAP;
  if (n < 1000) then return 'SKIPPED: only ' || n || ' rows'; end if;
  create or replace table V2RETAIL.PULSE.VND_MJ_CAP_PLAN_PO copy grants as select * from T_VND_MJ_CAP;
  return 'OK rows ' || n;
end;
$$;

call V2RETAIL.PULSE.SP_VND_MJ_CAP_PLAN_PO_REFRESH();

create or replace view V2RETAIL.PULSE.V_VND_MJ_CAP_PLAN_PO
  comment = 'V2Pulse: VENDOR WISE MAJ CAT WISE CAPACITY VS PLAN VS PO RAISE (Reports > SOURCING > T&A > VENDOR MANAGEMENT, /mis/vnd-mj-cap). snowflake/vendor-mgmt/vnd_mj_cap_plan_po.sql'
as select * from V2RETAIL.PULSE.VND_MJ_CAP_PLAN_PO;

grant select on table V2RETAIL.PULSE.VND_MJ_CAP_PLAN_PO to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_VND_MJ_CAP_PLAN_PO to role PULSE_SVC_ROLE;

create or replace task V2RETAIL.PULSE.T_VND_MJ_CAP_PLAN_PO_REFRESH
  schedule = 'USING CRON 15 9,15 * * * Asia/Kolkata'
  comment = 'VENDOR WISE MAJ CAT WISE CAPACITY VS PLAN VS PO RAISE - Pulse T&A > VENDOR MANAGEMENT (/mis/vnd-mj-cap), 09:15 and 15:15 IST'
as call V2RETAIL.PULSE.SP_VND_MJ_CAP_PLAN_PO_REFRESH();
alter task V2RETAIL.PULSE.T_VND_MJ_CAP_PLAN_PO_REFRESH resume;
