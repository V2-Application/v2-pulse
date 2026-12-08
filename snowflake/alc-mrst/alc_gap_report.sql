-- MR-ST-MJ-ALC-GAP-REPORT: every data sheet of the template, rebuilt from one ARS session.
-- Column aliases are the template's column letters, so the output pastes straight into the template.
-- Tokens filled by build.py: {S} session id, {RUN} session (run) date, {RD} report date = run date - 1,
-- {SCHDAY} the weekday the SCH-ST sheet checks (MON..SAT, or NONE), {MS} first day of RD's month.
-- Logic follows the row-3 notes and the row-14/15 formulas of each sheet; deviations are marked "TEMPLATE FIX".

-- ---------------------------------------------------------------- 02-ST-MJ (store x major category)
create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_SM as
with g as (select * from V2RETAIL.BRONZE.ALC_ARS_GRID_MJ where SESSION_ID = '{S}' and SEG in ('APP', 'GM')),
st as (select ST_CD, max(ST_STS) ST_STS from V2RETAIL.BRONZE.ALC_GAP_MST_STORE group by 1),
fq as (select ST_CD, max(ALC_FREQ) ALC_FREQ from V2RETAIL.BRONZE.ALC_GAP_MST_ALC_FREQ group by 1),
mj as (select MAJ_CAT, max(SEG) SEG, max(DIV) "DIV", max(SUB_DIV) SUB_DIV, max(SSN) SSN, max(MJ_STS) MJ_STS
       from V2RETAIL.BRONZE.ALC_GAP_MST_MAJCAT group by 1),
bg as (select ST_CD, MAJ_CAT, sum(BGT_GND) BGT_GND, sum(BGT_DISP) BGT_DISP from V2RETAIL.BRONZE.ALC_GAP_MST_BGT_DISP group by 1, 2),
ag as (select ST_CD, MAJ_CAT, sum(ALC_GND) ALC_GND from V2RETAIL.BRONZE.ALC_GAP_MST_ALC_GND group by 1, 2),
ps as (select distinct ST_CD from V2RETAIL.BRONZE.ALC_GAP_MST_PUJA_STORE),
pm as (select distinct MAJ_CAT from V2RETAIL.BRONZE.ALC_GAP_MST_PUJA_MAJCAT),
-- SCH-ST column J: running stores open <= 12 days, UPC and NEW stores are always scheduled; others by weekday flag
sc as (select ST_CD, max(iff(RUNNING_STATUS = 'RUNNING',
              iff(coalesce(datediff(day, ACT_DT, '{RUN}'::date), 999) <= 12 or ST_STATUS in ('UPC', 'NEW'), 1,
                  coalesce(case '{SCHDAY}' when 'MON' then MON when 'TUE' then TUE when 'WED' then WED
                           when 'THU' then THU when 'FRI' then FRI when 'SAT' then SAT end, 0)), 0)) FLAG
       from V2RETAIL.SILVER.TMP_ALCR_SCHED group by 1),
b as (
  select g.WERKS "A", coalesce(st.ST_STS, g.ST_STATUS) "B", g.STORE_NAME "C", g.RDC "E", g.HUB "F",
         coalesce(mj.SEG, g.SEG) "G", coalesce(mj."DIV", g.DIV) "H", coalesce(mj.SUB_DIV, g.SUB_DIV) "I", g.MAJ_CAT "J",
         coalesce(mj.MJ_STS, 'NA') "K", coalesce(mj.SSN, g.SSN) "L",
         iff(sc.FLAG = 1, g.WERKS, '0') "N", iff(ps.ST_CD is not null, g.WERKS, '0') "O",
         iff(pm.MAJ_CAT is not null, g.MAJ_CAT, '0') "P", coalesce(fq.ALC_FREQ, '0') "Q", g.WERKS || g.MAJ_CAT "R",
         coalesce(bg.BGT_GND, 0) "T", coalesce(ag.ALC_GND, 0) "U", coalesce(g.ACS_D, 0) "V",
         coalesce(g.L_7_DAYS_SALE_Q, 0) "W", coalesce(g.L_7_DAYS_SALE_Q, 0) / 7 "X", coalesce(g.SAL_PD, 0) "Y",
         coalesce(g.C_0001, 0) "AA", coalesce(g.C_0002, 0) "AB", coalesce(g.C_0004, 0) "AC", 0 "AD", 0 "AE",
         coalesce(g.C_0099, 0) "AF", coalesce(g.HUB_INTRA, 0) "AG", coalesce(g.HUB_PRD_Q, 0) "AH", 0 "AI", 0 "AJ",
         coalesce(g.DH24_STO_QTY_Q, 0) "AK", coalesce(g.DW01_STO_QTY_Q, 0) "AL", 0 "AM",
         coalesce(g.ST_STK_V07_QTY, 0) "AN", coalesce(g.PEND_ALC, 0) "AO",
         coalesce(g.DH24_PTL_V07_Q, 0) "AP", coalesce(g.DH24_PTL_V18_Q, 0) "AQ", coalesce(g.DH24_PTL_V25_Q, 0) "AR",
         coalesce(g.DW01_PTL_V06_Q, 0) "AS", coalesce(g.DW01_PTL_V07_Q, 0) "AT", coalesce(g.DW01_PTL_V18_Q, 0) "AU",
         coalesce(g.DW01_PTL_V25_Q, 0) "AV", coalesce(g.DH24_PTL_V09_Q, 0) "AW", coalesce(g.DW01_PTL_V19_Q, 0) "AX",
         coalesce(g.DW01_PTL_V09_Q, 0) "AY", coalesce(g.DW01_PTL_V23_Q, 0) "AZ", coalesce(g.DW01_PTL_V24_Q, 0) "BA",
         coalesce(g.DW01_PTL_V10_Q, 0) "BB", coalesce(g.DH24_PTL_V06_Q, 0) "BC", coalesce(g.DH24_PTL_V19_Q, 0) "BD",
         coalesce(g.DH24_PTL_V23_Q, 0) "BE", coalesce(g.DH24_PTL_V24_Q, 0) "BF", 0 "BG", 0 "BH",
         coalesce(g.STK_TTL, 0) "BK", coalesce(bg.BGT_DISP, 0) "BM", coalesce(g.DISP_Q, 0) "BN", coalesce(g.ALC_D, 0) "BO",
         g.DISP_GR_DGR "BP", g.LW_ACT_SL_GR_DGR "BQ", g.BGT_SL_GR_DGR "BR", coalesce(g.MBQ, 0) "BT", coalesce(g.STR, 0) "BU",
         coalesce(g.ART_EXCESS_QTY, 0) "BV", 0 "CA", coalesce(g.DH24_ALC_Q, 0) "CB", coalesce(g.DW01_ALC_Q, 0) "CC",
         coalesce(g.DH24_HOLD_OPEN_REM, 0) "CF", 0 "CG", coalesce(g.DH24_HOLD_CONSUMED_TODAY, 0) "CH", 0 "CI",
         coalesce(g.DH24_HOLD_ADDED_TODAY, 0) "CJ", coalesce(g.DH24_HOLD_CLOSE_REM, 0) "CK",
         coalesce(g.DW01_HOLD_OPEN_REM, 0) "CL", 0 "CM", coalesce(g.DW01_HOLD_CONSUMED_TODAY, 0) "CN", 0 "CO",
         coalesce(g.DW01_HOLD_ADDED_TODAY, 0) "CP", coalesce(g.DW01_HOLD_CLOSE_REM, 0) "CQ",
         coalesce(g.HOLD_OPEN_REM, 0) "CR", coalesce(g.ALC_FROM_HOLD_Q, 0) "CS", coalesce(g.HOLD_CONSUMED_TODAY, 0) "CT",
         coalesce(g.HOLD_ALC_Q, 0) "CU", coalesce(g.HOLD_ADDED_TODAY, 0) "CV", coalesce(g.HOLD_CLOSE_REM, 0) "CW",
         coalesce(g.MJ_PER_OPT_MBQ, 0) "DH",
         coalesce(g.DH24_MSA_OP_Q, 0) "DY", coalesce(g.DH24_OP_OPT_CNT_50_PCS, 0) "DZ",
         coalesce(g.DW01_MSA_OP_Q, 0) "EB", coalesce(g.DW01_OP_OPT_CNT_50_PCS, 0) "EC",
         coalesce(g.MSA_OP_Q, 0) "EE", coalesce(g.OP_OPT_CNT_50_PCS, 0) "EF",
         coalesce(g.DH24_CL_OPT_CNT_50_PCS, 0) "EJ", coalesce(g.DW01_CL_OPT_CNT_50_PCS, 0) "EM",
         coalesce(g.MSA_CL_Q, 0) "EO", coalesce(g.CL_OPT_CNT_50_PCS, 0) "EP"
  from g
  left join st on st.ST_CD = g.WERKS left join fq on fq.ST_CD = g.WERKS left join mj on mj.MAJ_CAT = g.MAJ_CAT
  left join bg on bg.ST_CD = g.WERKS and bg.MAJ_CAT = g.MAJ_CAT left join ag on ag.ST_CD = g.WERKS and ag.MAJ_CAT = g.MAJ_CAT
  left join ps on ps.ST_CD = g.WERKS left join pm on pm.MAJ_CAT = g.MAJ_CAT left join sc on sc.ST_CD = g.WERKS),
d1 as (select b.*, "CB" + "CC" + "CA" "CD" from b),
d2 as (select d1.*,
         greatest("AO" - "CD", 0) - "BH" "BI",
         "BM" + "Y" * "BO" "BS",
         greatest("BK" - "CD", 0) - "BH" "BW"
       from d1),
d3 as (select d2.*,
         -- DC PEND-Q: STO + V06 + V07 + the PTL block AP:BB + PND DO-Q; the later DH24 PTL columns BC:BG are not in it
         "AK" + "AL" + "AM" + "AN" + "AP" + "AQ" + "AR" + "AS" + "AT" + "AU" + "AV" + "AW" + "AX" + "AY" + "AZ" + "BA"
           + "BB" + "BI" "BJ",
         div0("BW", "BT") "BX", greatest("BT" - "BW", 0) "BY", "BW" + "CD" "CE"
       from d2)
select d3.*,
       div0("CE", "BT") "CX", div0("AA" + "AB" + "AC" + "AD" + "AE", "BT") "CY", "CE" - "BV" "CZ", least("CE", "BT") "DA",
       greatest("BT" - "CE", 0) "DC", greatest("BS" - "CE", 0) "DD", greatest("CE" - "BT" * 1.1, 0) "DE",
       least(greatest("CE" - "BT" * 1.1, 0), "CD") "DF",
       iff("V" = 0, 0, round("BN" / "V", 0)) "DI", iff("DH" = 0, 0, round(greatest("BT" - "CE", 0) / "DH", 0)) "DO",
       sum("CF") over (partition by "J") "EA", sum("CL") over (partition by "J") "ED",
       sum("CR") over (partition by "J") "EG", sum("CU") over (partition by "J") "EH",
       greatest("DY" - sum("CB") over (partition by "J"), 0) "EI", sum("CK") over (partition by "J") "EK",
       greatest("EB" - sum("CC") over (partition by "J"), 0) "EL", sum("CQ") over (partition by "J") "EN",
       sum("CW") over (partition by "J") "EQ",
       ("CF" - "CG" + "CI") - "CK" "FE",
       round("BN" + "Y" * "BO", 0) * iff("BN" = 0, 0, 1) - "BT" "FF",
       div0("BV", "BT") "FG",
       iff("V" > 0 and "BN" > 0 and "BN" < "V", 'GAP', '') "FH"
from d3;

-- flags that need EI
create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_SM2 as
select s.*,
       iff("K" in ('ACT', 'T-ACT'),
           iff("B" in ('OLD', 'UPC'), iff("BN" > 0 and "CD" = 0 and "EI" > 50 and "DC" > 0, 'ALC NOT DONE', 'ALC DONE'), ''),
           'IN-ACT-NO ALC') "EY",
       iff("BX" > 1.1 and "CD" > 0, 'EXCESS ALC', 'OKAY') "EZ",
       iff("EI" > 0 and "DC" > 0, 'MSA STK AVAILABLE VS STORE SHORT (ST_MAJ)', 'OKAY') "FA",
       iff("BN" = 0 and "CD" > 0, 'GAP', 'OKAY') "FB",
       iff("BN" > 0 and "CD" = 0 and "BX" < 0.95 and "EI" > 50, 'GAP', 'OKAY') "FC",
       'NA' "FD"
from V2RETAIL.SILVER.TMP_ALCR_SM s;

-- ---------------------------------------------------------------- 04-CO-ART inputs (generic article x colour)
-- product attributes per generic article + colour
create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_DIM as
select MATNR, GEN_ART_NUMBER_TXT GEN, COLOR CLR, MAJ_CAT, SEG, DIV, SUB_DIV, GEN_ART_DESC, REF_ART, MRP, VENDOR_CODE,
       VENDOR_NAME, MERGE_VENDOR_CODE, MERGE_VENDOR_NAME, VENDOR_DESIGN_NO, M_BUYING_TYPE, REG_SEG, M_FAB_1, M_FAB_2, FIT, SSN
from V2RETAIL.GOLD.DIM_PRODUCT_V2 where SEG in ('APP', 'GM') and GEN_ART_NUMBER_TXT is not null;

create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_MSA as
select MAJ_CAT || GEN_ART_NUMBER || CLR KEY, max(SEG) SEG, max(DIV) "DIV", max(SUB_DIV) SUB_DIV, max(MAJ_CAT) MAJ_CAT,
       max(GEN_ART_NUMBER) GEN, max(CLR) CLR, max(RNG_SEG) RNG_SEG, max(FAB_MVGR_1) FAB1, max(FAB_MVGR_2) FAB2,
       sum(iff(RDC = 'DH24', V02_BEFORE_ALC, 0)) BL, sum(iff(RDC = 'DW01', V02_BEFORE_ALC, 0)) BM,
       sum(HOLD_INT) BO, sum(TD_ALC_FROM_HOLD_Q) BP, sum(TD_HOLD_ALC_Q) BQ, sum(HOLD_AFT_ALC) BR,
       sum(iff(RDC = 'DH24', OP_MSA_Q_USE_IN_ALC, 0)) BS, sum(iff(RDC = 'DW01', OP_MSA_Q_USE_IN_ALC, 0)) BT,
       sum(iff(RDC = 'DH24', ALC_Q, 0)) BV, sum(iff(RDC = 'DW01', ALC_Q, 0)) BW,
       sum(iff(RDC = 'DH24', REM_MSA_Q, 0)) "BY", sum(iff(RDC = 'DW01', REM_MSA_Q, 0)) BZ
from V2RETAIL.BRONZE.ALC_ARS_MSA_OP_CL
where SESSION_ID = '{S}' and LEVEL = 'GEN_CLR' and SEG in ('APP', 'GM')
group by 1;

-- size level: pack size, assorted-size MSA and size counts per RDC (#REF! sheet keyed MJ&GEN&CLR, AB = REM MSA)
create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_SZ as
select MAJ_CAT || GEN_ART_NUMBER || CLR KEY, max(PAK_SZ) CF,
       sum(iff(RDC = 'DH24' and SZ in ('A', 'NA'), REM_MSA_Q, 0)) CH, sum(iff(RDC = 'DW01' and SZ in ('A', 'NA'), REM_MSA_Q, 0)) CI,
       count_if(RDC = 'DH24') CK, count_if(RDC = 'DH24' and REM_MSA_Q > 0) CL,
       count_if(RDC = 'DW01') CM, count_if(RDC = 'DW01' and REM_MSA_Q > 0) CN
from V2RETAIL.BRONZE.ALC_ARS_MSA_OP_CL
where SESSION_ID = '{S}' and LEVEL = 'DETAIL' and SEG in ('APP', 'GM')
group by 1;

-- DC stock the run saw: latest bin snapshot before the run day (V01 / V02 storage types, processed GRT) and SLOC 0032
create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_DC as
with sn as (
  select WERKS, left(ARTICLE, 10) GEN, COLOR CLR, MAJ_CAT,
         sum(iff(LGTYP = 'V02', QTY_TOTAL, 0)) V02, sum(iff(LGTYP = 'V01', QTY_TOTAL, 0)) V01,
         sum(iff(STK_STATUS = 'GRT STK', QTY_TOTAL, 0)) GRT
  from V2RETAIL.SILVER.V_DC_BIN_STOCK_CLASS_SNAP
  where WERKS in ('DH24', 'DW01')
    and SNAP_DATE = (select max(SNAP_DATE) from V2RETAIL.SILVER.V_DC_BIN_STOCK_CLASS_SNAP where SNAP_DATE < '{RUN}'::date)
  group by 1, 2, 3, 4),
u as (
  select e.WERKS, d.GEN, d.CLR, d.MAJ_CAT, sum(e.LABST) U32
  from V2RETAIL.BRONZE.ET_STOCK_DATA e join V2RETAIL.SILVER.TMP_ALCR_DIM d on d.MATNR = ltrim(e.MATNR, '0')
  where e.WERKS in ('DH24', 'DW01') and e.LGORT = '0032'
    and e.STOCK_DATE = (select max(STOCK_DATE) from V2RETAIL.BRONZE.ET_STOCK_DATA where STOCK_DATE < '{RUN}'::date)
  group by 1, 2, 3, 4),
a as (
  select coalesce(sn.WERKS, u.WERKS) WERKS, coalesce(sn.GEN, u.GEN) GEN, coalesce(sn.CLR, u.CLR) CLR,
         coalesce(sn.MAJ_CAT, u.MAJ_CAT) MAJ_CAT, coalesce(V02, 0) V02, coalesce(V01, 0) V01, coalesce(GRT, 0) GRT,
         coalesce(U32, 0) U32
  from sn full outer join u on u.WERKS = sn.WERKS and u.GEN = sn.GEN and u.CLR = sn.CLR and u.MAJ_CAT = sn.MAJ_CAT)
select MAJ_CAT || GEN || CLR KEY, max(MAJ_CAT) MAJ_CAT, max(GEN) GEN, max(CLR) CLR,
       sum(iff(WERKS = 'DH24', V02, 0)) BB, sum(iff(WERKS = 'DH24', V01, 0)) BC, sum(iff(WERKS = 'DH24', GRT, 0)) BD,
       sum(iff(WERKS = 'DH24', U32, 0)) BE,
       sum(iff(WERKS = 'DW01', V02, 0)) BG, sum(iff(WERKS = 'DW01', V01, 0)) BH, sum(iff(WERKS = 'DW01', GRT, 0)) BI,
       sum(iff(WERKS = 'DW01', U32, 0)) BJ
from a group by 1;

-- the 04 universe: every gen-colour the run had MSA for, plus every one with DC stock
create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_KEY as
select KEY, MAJ_CAT, GEN, CLR from V2RETAIL.SILVER.TMP_ALCR_MSA
union
select k.KEY, k.MAJ_CAT, k.GEN, k.CLR from V2RETAIL.SILVER.TMP_ALCR_DC k
where k.MAJ_CAT in (select distinct "J" from V2RETAIL.SILVER.TMP_ALCR_SM);

create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_ATTR as
select GEN, CLR, max(MERGE_VENDOR_CODE) A, max(MERGE_VENDOR_NAME) B, max(VENDOR_CODE) C, max(VENDOR_NAME) D,
       max(SEG) E, max(DIV) F, max(SUB_DIV) G, max(GEN_ART_DESC) J, max(REF_ART) K, max(MRP) P, max(VENDOR_DESIGN_NO) Q,
       max(M_BUYING_TYPE) R, max(REG_SEG) T, max(M_FAB_1) U, max(M_FAB_2) V, max(FIT) W, max(SSN) Z
from V2RETAIL.SILVER.TMP_ALCR_DIM
where (GEN, CLR) in (select GEN, CLR from V2RETAIL.SILVER.TMP_ALCR_KEY)
group by 1, 2;

-- store stock at the stores in the run, by SLOC, on the report date (the stock the run used); TRAME = in transit
create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_STSTK as
select d.GEN, d.CLR,
       sum(iff(e.LGORT = '0001', e.LABST, 0)) AL, sum(iff(e.LGORT = '0002', e.LABST, 0)) AM,
       sum(iff(e.LGORT = '0004', e.LABST, 0)) AN, sum(iff(e.LGORT = '0006', e.LABST, 0)) AO,
       sum(iff(e.LGORT = '0009', e.LABST, 0)) AP, sum(iff(e.LGORT = '0017', e.LABST, 0)) AQ, sum(e.TRAME) "AT"
from V2RETAIL.BRONZE.ET_STOCK_DATA e
join V2RETAIL.SILVER.TMP_ALCR_DIM d on d.MATNR = ltrim(e.MATNR, '0')
where e.STOCK_DATE = '{RD}'::date and e.WERKS in (select distinct "A" from V2RETAIL.SILVER.TMP_ALCR_SM)
  and (d.GEN, d.CLR) in (select GEN, CLR from V2RETAIL.SILVER.TMP_ALCR_KEY)
group by 1, 2;

create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_SALE as
select GEN_ART_NUMBER::varchar GEN, COLOR CLR,
       sum(iff(DT = '{RD}'::date, SALE_Q, 0)) AF, sum(iff(DT >= '{MS}'::date, SALE_Q, 0)) AG,
       sum(iff(DT > dateadd(day, -7, '{RD}'::date), SALE_Q, 0)) / 7 AH, sum(SALE_Q) / 30 AI, sum(SALE_Q) AJ
from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE
where DT > least(dateadd(day, -30, '{RD}'::date), dateadd(day, -1, '{MS}'::date)) and DT <= '{RD}'::date
  and SEG in ('APP', 'GM')
group by 1, 2;

-- DC goods receipts (first / last GRC) and the last delivery order created from DH24/DW01, per gen-colour
create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_GRC as
select d.GEN, d.CLR, min(r.BUDAT) FIRST_GRC, max(r.BUDAT) LAST_GRC
from V2RETAIL.BRONZE.ET_GRC_DATA r join V2RETAIL.SILVER.TMP_ALCR_DIM d on d.MATNR = ltrim(r.MATNR, '0')
where r.WERKS in ('DH24', 'DW01') and r.BWART = '101' and r.BUDAT <= '{RD}'::date
  and (d.GEN, d.CLR) in (select GEN, CLR from V2RETAIL.SILVER.TMP_ALCR_KEY)
group by 1, 2;

-- only DOs from the last 30 days matter: DO creation aging is tested only for 0 < days < 15
create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_DO as
select d.GEN, d.CLR, max(to_date(l.ERDAT, 'YYYYMMDD')) LAST_DO
from V2RETAIL.BRONZE.LIPS l join V2RETAIL.SILVER.TMP_ALCR_DIM d on d.MATNR = ltrim(l.MATNR, '0')
where l.WERKS in ('DH24', 'DW01') and l.ERDAT >= to_char(dateadd(day, -30, '{RUN}'::date), 'YYYYMMDD')
  and l.ERDAT <= to_char('{RUN}'::date, 'YYYYMMDD')
group by 1, 2;

create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_CA as
with mjm as (select MAJ_CAT, max(MJ_STS) MJ_STS from V2RETAIL.BRONZE.ALC_GAP_MST_MAJCAT group by 1),
sz as (select MAJ_CAT, max(SZ_APP) SZ_APP from V2RETAIL.BRONZE.ALC_GAP_MST_SZ_APP group by 1),
r as (
  select coalesce(at.A::varchar, '') "A", coalesce(at.B::varchar, '') "B", coalesce(at.C::varchar, '') "C", coalesce(at.D::varchar, '') "D",
         coalesce(m.SEG, at.E) "E", coalesce(m."DIV", at.F) "F", coalesce(m.SUB_DIV, at.G) "G", k.MAJ_CAT "H",
         k.GEN "I", at.J "J", at.K "K", k.CLR "L", k.KEY "M", '' "N", '' "O", at.P "P", at.Q "Q", at.R "R",
         coalesce(sz.SZ_APP, 'NA') "S", coalesce(m.RNG_SEG, at.T) "T", coalesce(m.FAB1, at.U) "U", coalesce(m.FAB2, at.V) "V",
         at.W "W", coalesce(mjm.MJ_STS, '0') "X", '' "Y", at.Z "Z",
         iff(gr.FIRST_GRC is null, null, datediff(day, gr.FIRST_GRC, '{RUN}'::date)) "AA",
         iff(gr.LAST_GRC is null, null, datediff(day, gr.LAST_GRC, '{RUN}'::date)) "AB",
         o.LAST_DO "AC_DATE",
         iff(o.LAST_DO is null, 999, datediff(day, o.LAST_DO, '{RUN}'::date) + iff(o.LAST_DO = '{RUN}'::date, 1, 0)) "AD",
         coalesce(sl.AF, 0) "AF", coalesce(sl.AG, 0) "AG", coalesce(sl.AH, 0) "AH", coalesce(sl.AI, 0) "AI", coalesce(sl.AJ, 0) "AJ",
         coalesce(s.AL, 0) "AL", coalesce(s.AM, 0) "AM", coalesce(s.AN, 0) "AN", coalesce(s.AO, 0) "AO", coalesce(s.AP, 0) "AP",
         coalesce(s.AQ, 0) "AQ", coalesce(s."AT", 0) "AT", 0 "AU", 0 "AV", 0 "AW", 0 "AX",
         coalesce(dc.BB, 0) "BB", coalesce(dc.BC, 0) "BC", coalesce(dc.BD, 0) "BD", coalesce(dc.BE, 0) "BE",
         coalesce(dc.BG, 0) "BG", coalesce(dc.BH, 0) "BH", coalesce(dc.BI, 0) "BI", coalesce(dc.BJ, 0) "BJ",
         coalesce(m.BL, 0) "BL", coalesce(m.BM, 0) "BM", coalesce(m.BO, 0) "BO", coalesce(m.BP, 0) "BP",
         coalesce(m.BQ, 0) "BQ", coalesce(m.BR, 0) "BR", coalesce(m.BS, 0) "BS", coalesce(m.BT, 0) "BT",
         coalesce(m.BV, 0) "BV", coalesce(m.BW, 0) "BW", coalesce(m."BY", 0) "BY", coalesce(m.BZ, 0) "BZ",
         coalesce(z.CF, 0) "CF", coalesce(z.CH, 0) "CH", coalesce(z.CI, 0) "CI", coalesce(z.CK, 0) "CK", coalesce(z.CL, 0) "CL",
         coalesce(z.CM, 0) "CM", coalesce(z.CN, 0) "CN"
  from V2RETAIL.SILVER.TMP_ALCR_KEY k
  left join V2RETAIL.SILVER.TMP_ALCR_MSA m on m.KEY = k.KEY
  left join V2RETAIL.SILVER.TMP_ALCR_DC dc on dc.KEY = k.KEY
  left join V2RETAIL.SILVER.TMP_ALCR_SZ z on z.KEY = k.KEY
  left join V2RETAIL.SILVER.TMP_ALCR_ATTR at on at.GEN = k.GEN and at.CLR = k.CLR
  left join V2RETAIL.SILVER.TMP_ALCR_STSTK s on s.GEN = k.GEN and s.CLR = k.CLR
  left join V2RETAIL.SILVER.TMP_ALCR_SALE sl on sl.GEN = k.GEN and sl.CLR = k.CLR
  left join V2RETAIL.SILVER.TMP_ALCR_GRC gr on gr.GEN = k.GEN and gr.CLR = k.CLR
  left join V2RETAIL.SILVER.TMP_ALCR_DO o on o.GEN = k.GEN and o.CLR = k.CLR
  left join mjm on mjm.MAJ_CAT = k.MAJ_CAT left join sz on sz.MAJ_CAT = k.MAJ_CAT)
select r.*, "AL" + "AM" + "AN" + "AO" + "AP" + "AQ" "AS",
       "AL" + "AM" + "AN" + "AO" + "AP" + "AQ" + "AT" + "AU" + "AV" + "AW" + "AX" "AY",
       "BL" + "BM" "BN", "BS" + "BT" "BU", "BV" + "BW" "BX", "BY" + "BZ" "CA", "BY" + "BZ" + "BR" "CB"
from r;

-- ---------------------------------------------------------------- 03-CO-MJ (company x major category)
create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_MJ as
with sm as (select * from V2RETAIL.SILVER.TMP_ALCR_SM2),
ca as (select "H", sum("BS") CK, count_if("BS" > 50) CM, sum("BT") CN, count_if("BT" > 50) CP,
              sum("BY") CR, count_if("BY" > 50) CT, sum("BZ") CU, count_if("BZ" > 50) CW,
              sum("CH") CY, sum("CI") CZ, sum("BD") DA, sum("BI") DB, count_if("BD" > 50) DD, count_if("BI" > 50) DE,
              sum("BE") DF, sum("BJ") DG, count_if("BE" > 50) DI, count_if("BJ" > 50) DJ
       from V2RETAIL.SILVER.TMP_ALCR_CA group by 1),
mjm as (select MAJ_CAT, max(MJ_STS) MJ_STS from V2RETAIL.BRONZE.ALC_GAP_MST_MAJCAT group by 1),
sz as (select MAJ_CAT, max(SZ_APP) SZ_APP from V2RETAIL.BRONZE.ALC_GAP_MST_SZ_APP group by 1),
a as (
  select max("G") "A", max("H") "B", max("I") "C", max("L") "D", "J" "E", max("K") "F", max("P") "G",
         sum("T") "J", sum("U") "K", sum("X") "L", sum("Y") "M", sum("AA") "O", sum("AB") "P", sum("AC") "Q", sum("AD") "R",
         sum("AE") "S", sum("AF") "T", sum("AG") "U", sum("AH") "V", sum("AI") "W", sum("AJ") "X", sum("AK") "Y", sum("AL") "Z",
         sum("AM") "AA", sum("AN") "AB", sum("AO") "AC", sum("AP") "AD", sum("AQ") "AE", sum("AR") "AF", sum("AS") "AG",
         sum("AT") "AH", sum("AU") "AI", sum("AV") "AJ", sum("AW") "AK", sum("AX") "AL", sum("AY") "AM", sum("AZ") "AN",
         sum("BA") "AO", sum("BB") "AP", sum("BC") "AQ", sum("BD") "AR", sum("BE") "AS", sum("BF") "AT", sum("BG") "AU",
         sum("BI") "AW", sum("BJ") "AX", sum("BK") "AY", sum("BM") "BA", sum("BN") "BB", sum("BS") "BC", sum("BT") "BD",
         sum("BW") "BE", sum("CB") "BG", sum("CC") "BH", sum("CD") "BI", sum("CE") "BJ",
         sum("CR") "BK", sum("CS") "BL", sum("CT") "BM", sum("CU") "BN", sum("CV") "BO", sum("CW") "BP",
         sum(iff("N" <> '0', "DC", 0)) "BS", sum("DC") "BT", sum("DD") "BU", count_if("DC" > 100) "BV",
         sum("DE") "BW", sum("DF") "BX", max("DI") "BZ", max("DO") "CF", count_if("DO" > 0) "CI", sum("CU") "CQ",
         count_if("CD" > 0) "EA"
  from sm group by "J")
select a.*, coalesce(sz.SZ_APP, 'NA') "H",
       div0("BE", "BD") "BF", div0("BJ", "BD") "BQ", div0("O" + "P" + "Q" + "R" + "S", "BD") "BR",
       coalesce(ca.CK, 0) "CK", coalesce(ca.CM, 0) "CM", coalesce(ca.CN, 0) "CN", coalesce(ca.CP, 0) "CP",
       coalesce(ca.CR, 0) "CR", coalesce(ca.CT, 0) "CT", coalesce(ca.CU, 0) "CU", coalesce(ca.CW, 0) "CW",
       coalesce(ca.CR, 0) + coalesce(ca.CU, 0) "CX", coalesce(ca.CY, 0) "CY", coalesce(ca.CZ, 0) "CZ",
       coalesce(ca.DA, 0) "DA", coalesce(ca.DB, 0) "DB", coalesce(ca.DA, 0) + coalesce(ca.DB, 0) "DC",
       coalesce(ca.DD, 0) "DD", coalesce(ca.DE, 0) "DE", coalesce(ca.DF, 0) "DF", coalesce(ca.DG, 0) "DG",
       coalesce(ca.DF, 0) + coalesce(ca.DG, 0) "DH", coalesce(ca.DI, 0) "DI", coalesce(ca.DJ, 0) "DJ", 0 "DK"
from a left join ca on ca."H" = a."E" left join sz on sz.MAJ_CAT = a."E";

create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_MJ2 as
select m.*,
       div0(greatest("AY", 0), greatest("AY", 0) + "CX") "DL", div0("CX", greatest("AY", 0) + "CX") "DM",
       iff("CX" > 0 and "BT" > 0 and "BI" = 0, 'ZERO ALLOC', 'NA') "DN",
       case when "A" = 'APP' and "BT" > 3000 and "CX" < 2000 then 'SHORT DUE TO MSA'
            when "A" = 'GM' and "BT" > 3000 and "CX" < 3000 then 'LOW MSA' else 'OK' end "DO",
       iff("CI" > 10 and "CF" > 1, 'OPTION SHORT', 'OK') "DP",
       iff("CX" > 1000 and "BT" > 1000, 'MANUAL REVIEW', 'NA') "DQ",
       iff("BB" > 0 and "CX" > 1000 and "BI" = 0, 'GAP', 'OKAY') "DR",
       iff("BT" > 1000 and "DC" > 1000, 'NEED PRIORITY OF THESE MAJ-CAT-BINS IN GRT', 'OKAY') "DS",
       iff("BT" > 1000 and "DH" > 1000, 'NEED PRIORITY OF THESE MAJ-CAT-BINS IN GRT', 'OKAY') "DT",
       -- TEMPLATE FIX: the template tests H (size-applicable Y/N) for ACT/T-ACT, so it could never fire; F is MJ status
       iff("F" in ('ACT', 'T-ACT') and "BA" = 0, 'BGT DISP IS ZERO', 'OK') "DX",
       iff("BT" > 500 and "CX" < 500, 'LOW MSA', 'OK') "DY"
from V2RETAIL.SILVER.TMP_ALCR_MJ m;

-- ---------------------------------------------------------------- store level, shared by 01 and 01 CMD
create or replace temporary table V2RETAIL.SILVER.TMP_ALCR_ST as
with st as (select ST_CD, max(ST_STS) ST_STS, max(OP_DT) OP_DT, max(ST_NM) ST_NM from V2RETAIL.BRONZE.ALC_GAP_MST_STORE group by 1),
fx as (select ST_CD, sum(INSTALLED_GND) INSTALLED_GND from V2RETAIL.BRONZE.ALC_GAP_MST_ST_FIXTURE group by 1),
cv as (select ST_CD, max(ALC_COVER_DAYS) COVER from V2RETAIL.BRONZE.ALC_GAP_MST_ALC_COVER group by 1),
s as (
  select "A" ST, max("B") STS, max("C") NM, max("N") SCHLD, max("O") PUJA, max("Q") FREQ,
         sum("T") T, sum("U") U, sum("W") W, sum("X") X, sum("Y") Y, sum("AA") AA, sum("AB") AB, sum("AC") AC, sum("AD") AD,
         sum("AE") AE, sum("AF") AF, sum("AG") AG, sum("AH") AH, sum("AI") AI, sum("AJ") AJ, sum("AK") AK, sum("AL") AL,
         sum("AM") AM, sum("AN") AN, sum("AO") AO, sum("AP") AP, sum("AQ") AQ, sum("AR") AR, sum("AS") "AS", sum("AT") "AT",
         sum("AU") AU, sum("AV") AV, sum("AW") AW, sum("AX") AX, sum("AY") AY, sum("AZ") AZ, sum("BI") BI, sum("BJ") BJ,
         sum("BK") BK, sum("BM") BM, sum("BN") BN, sum("BS") BS, sum("BT") BT, sum("BU") BU, sum("BV") BV, sum("BW") BW,
         sum("BY") "BY", sum("CB") CB, sum("CC") CC, sum("CD") CD, sum("CE") CE,
         sum("CF") CF, sum("CG") CG, sum("CH") CH, sum("CI") CI, sum("CJ") CJ, sum("CK") CK, sum("CL") CL, sum("CM") CM,
         sum("CN") CN, sum("CO") CO, sum("CP") CP, sum("CQ") CQ, sum("CR") CR, sum("CS") CS, sum("CT") CT, sum("CU") CU,
         sum("CV") CV, sum("CW") CW, sum("CZ") CZ, sum("DA") DA, sum("DC") DC, sum("DD") DD, sum("DE") DE, sum("DF") DF,
         count_if("CX" < 0.8 and "K" <> 'IN' and "BN" > 0) LOWFR, count_if("CX" > 1.2 and "K" <> 'IN' and "BN" > 0) HIGHFR,
         count_if("BY" > 5 and "EO" > 50 and "CD" = 0 and "N" = "A") Z_ALC, count_if("BY" > 5 and "EO" < 50 and "N" = "A") Z_MSA,
         count_if("BX" > 1.1 and "CD" > 0 and "N" = "A") EXC, count_if("FH" = 'GAP' and "N" = "A") DISPGAP
  from V2RETAIL.SILVER.TMP_ALCR_SM2 group by "A")
select s.*, coalesce(st.ST_STS, s.STS) STAT, iff(st.OP_DT is null, null, datediff(day, '1899-12-30'::date, st.OP_DT)) OPDT,
       coalesce(st.ST_NM, s.NM) STNM, coalesce(fx.INSTALLED_GND, 0) INST, coalesce(cv.COVER, 0) COVER,
       iff(s.U = 0 or coalesce(fx.INSTALLED_GND, 0) = 0, null, fx.INSTALLED_GND - s.U) INTVSALC
from s left join st on st.ST_CD = s.ST left join fx on fx.ST_CD = s.ST left join cv on cv.ST_CD = s.ST;

-- @sheet 02-ST-MJ
-- ER/ES: processed GRT stock of the major category at DH24 / DW01 (04-CO-ART BD / BI summed by MJ).
-- TEMPLATE FIX: the template's ES sums 04!BD (DH24) again; DW01 is 04!BI.
select s.*, coalesce(mj."DA", 0) "ER", coalesce(mj."DB", 0) "ES"
from V2RETAIL.SILVER.TMP_ALCR_SM2 s left join V2RETAIL.SILVER.TMP_ALCR_MJ2 mj on mj."E" = s."J"
order by s."A", s."G", s."H", s."I", s."J";

-- @sheet 03-CO-MJ
select * from V2RETAIL.SILVER.TMP_ALCR_MJ2 order by "A", "B", "C", "E";

-- @sheet 04-CO-ART
-- AB (days since last DC GRC) is blank when the gen-colour never had a DC GRC; Excel reads a blank as 0, so do we
select c.*, iff(c."AC_DATE" is null, null, datediff(day, '1899-12-30'::date, c."AC_DATE")) "AC",
       c."AY" + c."BX" "AZ",
       coalesce(sh.CC, 0) "CC", coalesce(mj."BT", 0) "CD", coalesce(sh.CE, 0) "CE",
       div0(greatest(c."AY" + c."BX", 0), greatest(c."AY" + c."BX", 0) + c."CA") "CP",
       div0(c."CA", greatest(c."AY" + c."BX", 0) + c."CA") "CQ",
       iff((c."AD" > 0 and c."AD" < 15) or c."BX" > 0 or coalesce(c."AB", 0) <= 5 or c."CA" < 50 or coalesce(mj."BT", 0) < 1,
           'OK', 'GAP') "CS",
       -- RULE CHANGE (allocation team, 2026-10-22): AGING GAP and MANUAL ALC also need remaining MSA (CA) > 0. The
       -- template's rules fired on gen-colours with nothing left at the RDCs (220,806 MANUAL ALC rows, 353 with MSA).
       iff(c."CA" > 0 and coalesce(mj."BT", 0) > 0.5 and coalesce(c."AB", 0) > 15 and c."BX" = 0, 'NEED ALC IN ART', '') "CT",
       case when c."CA" <= 0 then ''
            when c."CA" < 5 and c."D" <> '' and c."BX" = 0 then 'MANUAL ALC'
            when sum(c."CA") over (partition by c."H") < 50 then 'MANUAL ALC' else '' end "CU",
       iff(c."CA" > 0 and c."AY" = 0 and coalesce(c."AB", 0) > 20, 'MSA AGING STOCK NOT DISPATCHED', 'OKAY') "CV",
       iff(c."CA" > 0 and c."AY" = 0 and coalesce(c."AB", 0) < 20, 'MSA AGING STOCK NOT DISPATCHED', 'OKAY') "CW"
from V2RETAIL.SILVER.TMP_ALCR_CA c
left join (select "J", sum(iff("N" <> '0', "DC", 0)) CC, count_if("DC" > 1000) CE from V2RETAIL.SILVER.TMP_ALCR_SM2 group by 1) sh
  on sh."J" = c."H"
left join V2RETAIL.SILVER.TMP_ALCR_MJ2 mj on mj."E" = c."H"
order by c."E", c."F", c."G", c."H", c."I", c."L";

-- @sheet 01-ST-ONE-LINER
select x.ST "A", x.STAT "B", x.OPDT "C", x.STNM "D", x.PUJA "N", x.SCHLD "O", x.FREQ "P", x.T "R", x.U "S", x.INST "T",
       coalesce(x.INTVSALC::varchar, 'NA') "U", x.W "V", x.X "W", x.Y "X", x.AA "Z", x.AB "AA", x.AC "AB", x.AD "AC", x.AE "AD", x.AF "AE",
       x.AG "AF", x.AH "AG", x.AI "AH", x.AJ "AI", x.AK "AJ", x.AL "AK", x.AM "AL", x.AN "AM", x.AO "AN", x.AP "AO", x.AQ "AP", x.AR "AQ",
       x."AS" "AR", x.AU "AS", x.AV "AT", x.AW "AU", x.AX "AV", x.AY "AW", x.AZ "AX", x.BI "AY", x.BJ "AZ", x.BK "BA", x.BM "BC", x.BN "BD", x.COVER "BE",
       x.BS "BI", x.BT "BJ", x.BU "BK", x.BV "BL", x.BW "BM", div0(x.BW, x.BT) "BN", x."BY" "BO", x.CB "BP", x.CC "BQ", x.CD "BR", x.CE "BS",
       x.CF "BT", x.CG "BU", x.CH "BV", x.CI "BW", x.CJ "BX", x.CK "BY", x.CL "BZ", x.CM "CA", x.CN "CB", x.CO "CC", x.CP "CD", x.CQ "CE",
       x.CR "CF", x.CS "CG", x.CT "CH", x.CU "CI", x.CV "CJ", x.CW "CK", div0(x.CE, x.BT) "CL", div0(x.AA + x.AB + x.AC + x.AD + x.AE, x.BT) "CM",
       x.CZ "CN", x.DA "CO", div0(x.DA, x.BT) "CP", x.DC "CR", x.DD "CS", x.DE "CT", x.DF "CU", x.LOWFR "CV", x.HIGHFR "CW",
       iff(x.INST = 0, 0, round(x.BN / x.INST, 0)) "CY", 0 "DE",
       iff(x.INTVSALC is null, 'INSTALLED/ALC-FIX-NOT-GIVEN', iff(abs(x.INTVSALC) > 5, 'GAP', 'OK')) "DY",
       iff(x.STAT = 'UPC', case when div0(x.CE, x.BT) < 0.9 then 'LOW-FR%' when div0(x.CE, x.BT) > 1.1 then 'HIGH-FR%' else 'OK' end, 'NA') "DZ",
       iff(x.STAT = 'OLD', case when div0(x.CE, x.BT) < 0.9 then 'LOW-FR%' when div0(x.CE, x.BT) > 1.1 then 'HIGH-FR%' else 'OK' end, 'NA') "EA",
       iff(x.BN = 0 and x.CD > 0, 'GAP', 'OKAY') "EB", iff(x.BN > 0 and x.CD = 0, 'GAP', 'OKAY') "EC"
from V2RETAIL.SILVER.TMP_ALCR_ST x order by x.ST;

-- @sheet 01-ST-ONE-LINER CMD
select x.ST "A", x.STAT "B", x.OPDT "C", x.STNM "D", x.PUJA "N", x.SCHLD "O", x.FREQ "P", x.T "R", x.U "S", x.T - x.U "T",
       iff(x.T = 0, 0, 1 - x.U / x.T) "U", x.INST "V", coalesce(x.INTVSALC::varchar, 'NA') "W", x.W "X", x.X "Y", x.Y "Z",
       x.AA "AB", x.AB "AC", x.AC "AD", x.AD "AE", x.AE "AF", x.AF "AG", x.AG "AH", x.AH "AI", x.AI "AJ", x.AJ "AK", x.AK "AL", x.AL "AM", x.AM "AN",
       x.AN "AO", x.AO "AP", x.AP "AQ", x.AQ "AR", x.AR "AS", x."AS" "AT", x.AU "AU", x.AV "AV", x.AW "AW", x.AX "AX", x.AY "AY", x.AZ "AZ",
       x.BI "BA", x.BJ "BB", x.BK "BC", x.BM "BE", x.BN "BF", x.COVER "BG", x.BS "BK", x.BT "BL", x.BU "BM", x.BV "BN", x.BW "BO",
       div0(x.BW, x.BT) "BP", x."BY" "BQ", x.CB "BR", x.CC "BS", x.CD "BT", x.CE "BU",
       x.CF "BV", x.CG "BW", x.CH "BX", x.CI "BY", x.CJ "BZ", x.CK "CA", x.CL "CB", x.CM "CC", x.CN "CD", x.CO "CE", x.CP "CF", x.CQ "CG",
       x.CR "CH", x.CS "CI", x.CT "CJ", x.CU "CK", x.CV "CL", x.CW "CM", div0(x.CE, x.BT) "CN", div0(x.AA + x.AB + x.AC + x.AD + x.AE, x.BT) "CO",
       x.CZ "CP", x.DA "CQ", div0(x.DA, x.BT) "CR", x.DC "CT", x.DD "CU", x.DE "CV", x.DF "CW", x.LOWFR "CX", x.HIGHFR "CY",
       x.Z_ALC "CZ", x.Z_MSA "DA", x.EXC "DB", x.DISPGAP "DC", iff(x.INST = 0, 0, round(x.BN / x.INST, 0)) "DJ", 0 "DP",
       iff(x.INTVSALC is null, 'INSTALLED/ALC-FIX-NOT-GIVEN', iff(abs(x.INTVSALC) > 5, 'GAP', 'OK')) "EJ",
       iff(x.STAT = 'UPC', case when div0(x.CE, x.BT) < 0.9 then 'LOW-FR%' when div0(x.CE, x.BT) > 1.1 then 'HIGH-FR%' else 'OK' end, 'NA') "EK",
       iff(x.STAT = 'OLD', case when div0(x.CE, x.BT) < 0.9 then 'LOW-FR%' when div0(x.CE, x.BT) > 1.1 then 'HIGH-FR%' else 'OK' end, 'NA') "EL",
       iff(x.BN = 0 and x.CD > 0, 'GAP', 'OKAY') "EM", iff(x.BN > 0 and x.CD = 0, 'GAP', 'OKAY') "EN"
from V2RETAIL.SILVER.TMP_ALCR_ST x order by x.ST;

-- @sheet DIV-SUMMARY
select "G" "A", "H" "B",
  {DIVSUM}
from V2RETAIL.SILVER.TMP_ALCR_SM2 group by 1, 2 order by 1, 2;
