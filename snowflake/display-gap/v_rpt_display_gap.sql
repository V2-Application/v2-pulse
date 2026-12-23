 create or replace view V2RETAIL.PULSE.V_RPT_DISPLAY_GAP(
	MONTH,
	MONTH_DT,
	MONTH_ID,
	ZONE,
	REG,
	ST_CD,
	STATE,
	ST_NM,
	RDC,
	HUB_NM,
	ST_STATUS,
	SEG,
	DIV,
	SUB_DIV,
	MAJ_CAT,
	SSN,
	ST_CDMJ,
	FIX_PRV,
	FIX_BGT,
	FIX_LYSP,
	FIX_AUTO,
	GAP_FIX_PRV_PCT,
	FLAG_FIX_PRV,
	GAP_FIX_LYSP_PCT,
	FLAG_FIX_LYSP,
	GAP_FIX_AUTO_PCT,
	FLAG_FIX_AUTO,
	DEN_CUR,
	DEN_LAST,
	MBQ_PRV,
	MBQ_BGT,
	MBQ_LYSP,
	MBQ_DIFF,
	GAP_QTY_PCT,
	FLAG_QTY,
	N_GAP_FIX_PRV,
	N_GAP_FIX_LYSP,
	N_GAP_FIX_AUTO,
	N_GAP_QTY,
	PRV_MONTH,
	DEN_LAST_SOURCE,
	BUILT_AT,
	FIX_MODEL,
	GAP_FIX_MODEL_PCT,
	FLAG_FIX_MODEL,
	FIX_AUTO_L7D,
	GAP_FIX_L7D_PCT,
	FLAG_FIX_L7D,
	MBQ_AUTO,
	GAP_QTY_AUTO_PCT,
	FLAG_QTY_AUTO,
	N_GAP_FIX_MODEL,
	N_GAP_FIX_L7D,
	N_GAP_QTY_AUTO,
	FIX_BGT_W_MODEL,
	FIX_BGT_W_L7D,
	MBQ_BGT_W_AUTO,
	FIX_BGT_W_PRV,
	GN_MODEL,
	GN_L7D,
	GN_PRV
) COPY GRANTS COMMENT='V2Pulse Planning > MRST DISPLAY GAP v8 (26-Nov-2026; BGT VS MODEL / L7D / PRV MTH % = VALUE / BGT FIX - 1, + = value above budget, blank when BGT 0 or the value missing, MODEL 0 = no model): rows + BGT FIX + MODEL FIX (ST_MODEL_FIX, report month) + PRV FIX (BGT_FIX of the month before) + MBQ (BGT_DISP_Q) from AKS_GOLD.VW_STORE_BGT_FIX (dedup: latest UPDATED_AT); L7D AUTO FIX from AKS_GOLD.VW_PLAN_STORE_LIVE.AUTO_FIX_L7D of the CURRENT month on every row (= ST-MJ Explorer AUTO-FIX1 L7D, CM; 18-Dec-2026); LYSP / LYSP AUTO from PULSE.V_DGAP_BASE (GOLD.ST_MJ_PLAN);  Months DEC-2026 .. next month. Gap % = ratio x 100; FLAG_* = GAP beyond the threshold.'
 as
with ver as (select max(BUILT_AT) as DGAP_BUILT from V2RETAIL.PULSE.DGAP_VERSION),
cfg as (select coalesce(try_to_double(max(iff(PARAM = 'GAP_THRESHOLD', VALUE, null))), 0.20) as THR from V2RETAIL.GOLD.ST_MJ_GAP_CONFIG),
bf as (
  select trim(ST_CD) as ST_CD, MAJ_CAT, MONTH_DATE, BGT_FIX, BGT_DISP_Q, ST_MODEL_FIX, UPDATED_AT
  from V2RETAIL.AKS_GOLD.VW_STORE_BGT_FIX
  where MONTH_DATE >= '2026-11-01'
  qualify row_number() over (partition by trim(ST_CD), MAJ_CAT, MONTH_DATE order by UPDATED_AT desc nulls last, BGT_FIX desc nulls last) = 1
),
cur as (
  select c.ST_CD, c.MAJ_CAT, c.MONTH_DATE, c.BGT_FIX as FIX_BGT, c.BGT_DISP_Q as MBQ_BGT, c.ST_MODEL_FIX as FIX_MODEL, c.UPDATED_AT,
         p.BGT_FIX as FIX_PRV, p.BGT_DISP_Q as MBQ_PRV
  from bf c
  left join bf p on p.ST_CD = c.ST_CD and p.MAJ_CAT = c.MAJ_CAT and p.MONTH_DATE = dateadd(month, -1, c.MONTH_DATE)
  where c.MONTH_DATE between '2026-12-01' and dateadd(month, 1, date_trunc(month, current_date))
),
st as (select * from V2RETAIL.PULSE.V_PLN_STORE qualify row_number() over (partition by trim(ST_CD) order by ST_CD) = 1),
old as (select trim(STORE_CODE) ST_CD, MAJOR_CATEGORY MAJ_CAT, to_date(REPORT_MONTH || '-01') MONTH_DATE, FIX_LYSP, FIX_LYSP_AUTO
        from V2RETAIL.PULSE.V_DGAP_BASE qualify row_number() over (partition by trim(STORE_CODE), MAJOR_CATEGORY, REPORT_MONTH order by BUILT_AT desc) = 1),
ost as (select trim(STORE_CODE) ST_CD, any_value(STATE) STATE, any_value(STORE_NAME) ST_NM, any_value(RDC) RDC, any_value(HUB_NAME) HUB_NM, any_value(STORE_STATUS) ST_STATUS
        from V2RETAIL.PULSE.V_DGAP_BASE group by 1),
asl as (select trim(ST_CD) ST_CD, MAJ_CAT, MONTH_DATE, max(L7_AUTO_FIX) L7, any_value(ST_NM) ST_NM, any_value(RDC_CD) RDC
        from V2RETAIL.AKS_GOLD.VW_AUTO_SALE_LIVE where MONTH_DATE >= '2026-12-01' group by 1, 2, 3),
-- 18-Dec-2026 (user: L7D AUTO FIX = ST-MJ Explorer > AUTO-FIX1 > L7D): DFS VW_PLAN_STORE_LIVE.AUTO_FIX_L7D, the same
-- column the ST-MJ build fills L_<yyyymm>__AUTO_FIX_L7D from (ST_CD + MAJ_CAT + month)
psl as (select trim(ST_CD) ST_CD, MAJ_CAT, MONTH_ID, max(AUTO_FIX_L7D) L7
        from V2RETAIL.AKS_GOLD.VW_PLAN_STORE_LIVE where MONTH_ID = to_number(to_char(current_date, 'YYYYMM')) group by 1, 2, 3),
mj as (select MAJ_CAT, any_value(SEG) as SEG, any_value(DIV) as DIV, any_value(SUB_DIV) as SUB_DIV, any_value(SSN) as SSN
       from V2RETAIL.AKS_GOLD.VW_AUTO_SALE_LIVE group by 1),
omj as (select MAJOR_CATEGORY MAJ_CAT, any_value(SEGMENT) as SEG, any_value(DIVISION) as DIV, any_value(SUB_DIVISION) as SUB_DIV, any_value(SEASON) as SSN
        from V2RETAIL.PULSE.V_DGAP_BASE group by 1),
b as (
  select c.*, o.FIX_LYSP, o.FIX_LYSP_AUTO, p7.L7 as FIX_AUTO_L7D, cfg.THR, ver.DGAP_BUILT,
    iff(c.FIX_BGT = 0, null, c.MBQ_BGT / c.FIX_BGT) as DEN_CUR,
    iff(c.FIX_PRV = 0, null, c.MBQ_PRV / c.FIX_PRV) as DEN_LAST,
    s.ZONE as S_ZONE, s.REG as S_REG, s.STATE as S_STATE, s.ST_NM as S_ST_NM, s.RDC_CD as S_RDC, s.ST_STAT as S_STAT,
    os.STATE as O_STATE, os.ST_NM as O_ST_NM, os.RDC as O_RDC, os.HUB_NM, os.ST_STATUS as O_STATUS, a.ST_NM as A_ST_NM, a.RDC as A_RDC,
    coalesce(om.SEG, j.SEG) as SEG, coalesce(om.DIV, j.DIV) as DIV, coalesce(om.SUB_DIV, j.SUB_DIV) as SUB_DIV, coalesce(om.SSN, j.SSN) as SSN
  from cur c cross join cfg cross join ver
  left join old o on o.ST_CD = c.ST_CD and o.MAJ_CAT = c.MAJ_CAT and o.MONTH_DATE = c.MONTH_DATE
  left join asl a on a.ST_CD = c.ST_CD and a.MAJ_CAT = c.MAJ_CAT and a.MONTH_DATE = c.MONTH_DATE
  left join psl p7 on p7.ST_CD = c.ST_CD and p7.MAJ_CAT = c.MAJ_CAT   -- the CURRENT month's L7D (ST-MJ M1 = CM) on every row
  left join st s on trim(s.ST_CD) = c.ST_CD
  left join ost os on os.ST_CD = c.ST_CD
  left join omj om on om.MAJ_CAT = c.MAJ_CAT
  left join mj j on j.MAJ_CAT = c.MAJ_CAT
),
x as (
  select b.*,
    -- v1 rule for PRV / LYSP / LYSP AUTO / qty vs LYSP: 0 when the base is 0 or missing
    -- v7 (26-Nov, user): BGT VS PRV MTH / MODEL / L7D % = VALUE / BGT FIX - 1 (+ = the value is above budget, - = below)
    iff(coalesce(FIX_BGT, 0) = 0 or FIX_PRV is null, null, FIX_PRV / FIX_BGT - 1)  as R_PRV,
    iff(coalesce(FIX_LYSP, 0) = 0, 0, zeroifnull(FIX_BGT) / FIX_LYSP - 1)           as R_LYSP,
    iff(coalesce(FIX_LYSP_AUTO, 0) = 0, 0, zeroifnull(FIX_BGT) / FIX_LYSP_AUTO - 1) as R_AUTO,
    zeroifnull(FIX_LYSP) * zeroifnull(DEN_CUR)                                      as MBQ_LYSP,
    -- v2 rule for MODEL / L7D / qty vs auto: blank when there is no base, 0 when the base is 0
    iff(coalesce(FIX_BGT, 0) = 0 or coalesce(FIX_MODEL, 0) = 0, null, FIX_MODEL / FIX_BGT - 1)   as R_MODEL,   -- model 0 = no model
    iff(coalesce(FIX_BGT, 0) = 0 or FIX_AUTO_L7D is null, null, FIX_AUTO_L7D / FIX_BGT - 1)      as R_L7D,
    FIX_AUTO_L7D * zeroifnull(DEN_CUR)                                                                 as MBQ_AUTO_RAW
  from b
),
y as (select x.*,
        iff(coalesce(MBQ_LYSP, 0) = 0, 0, zeroifnull(MBQ_BGT) / MBQ_LYSP - 1) as R_QTY,
        iff(MBQ_AUTO_RAW is null, null, iff(MBQ_AUTO_RAW = 0, 0, zeroifnull(MBQ_BGT) / MBQ_AUTO_RAW - 1)) as R_QTY_AUTO
      from x)
select
  upper(to_char(MONTH_DATE, 'MON-YY')) as MONTH, MONTH_DATE as MONTH_DT, to_number(to_char(MONTH_DATE, 'YYYYMM')) as MONTH_ID,
  coalesce(S_ZONE, 'UPCOMING STORES') as ZONE, S_REG as REG,
  ST_CD, coalesce(to_varchar(S_STATE), to_varchar(O_STATE)) as STATE, coalesce(to_varchar(S_ST_NM), to_varchar(O_ST_NM), to_varchar(A_ST_NM)) as ST_NM,
  coalesce(to_varchar(O_RDC), to_varchar(S_RDC), to_varchar(A_RDC)) as RDC, HUB_NM, coalesce(to_varchar(O_STATUS), to_varchar(S_STAT)) as ST_STATUS,
  SEG, DIV, SUB_DIV, MAJ_CAT, SSN, ST_CD || '' || MAJ_CAT as ST_CDMJ,
  round(FIX_PRV, 4) as FIX_PRV, round(FIX_BGT, 4) as FIX_BGT, round(FIX_LYSP, 4) as FIX_LYSP, round(FIX_LYSP_AUTO, 4) as FIX_AUTO,
  round(R_PRV * 100, 2) as GAP_FIX_PRV_PCT, iff(abs(R_PRV) > THR, 'GAP', '') as FLAG_FIX_PRV,
  round(R_LYSP * 100, 2) as GAP_FIX_LYSP_PCT, iff(abs(R_LYSP) > THR, 'GAP', '') as FLAG_FIX_LYSP,
  round(R_AUTO * 100, 2) as GAP_FIX_AUTO_PCT, iff(coalesce(FIX_LYSP_AUTO, 0) <> 0 and abs(R_AUTO) > THR, 'GAP', '') as FLAG_FIX_AUTO,
  round(DEN_CUR, 4) as DEN_CUR, round(DEN_LAST, 4) as DEN_LAST,
  round(MBQ_PRV, 2) as MBQ_PRV, round(MBQ_BGT, 2) as MBQ_BGT, round(MBQ_LYSP, 2) as MBQ_LYSP,
  round(zeroifnull(MBQ_BGT) - MBQ_LYSP, 2) as MBQ_DIFF, round(R_QTY * 100, 2) as GAP_QTY_PCT, iff(abs(R_QTY) > THR, 'GAP', '') as FLAG_QTY,
  iff(abs(R_PRV) > THR, 1, 0) as N_GAP_FIX_PRV, iff(abs(R_LYSP) > THR, 1, 0) as N_GAP_FIX_LYSP,
  iff(coalesce(FIX_LYSP_AUTO, 0) <> 0 and abs(R_AUTO) > THR, 1, 0) as N_GAP_FIX_AUTO, iff(abs(R_QTY) > THR, 1, 0) as N_GAP_QTY,
  upper(to_char(dateadd(month, -1, MONTH_DATE), 'MON-YY')) as PRV_MONTH, 'VW_STORE_BGT_FIX' as DEN_LAST_SOURCE, greatest(UPDATED_AT, DGAP_BUILT) as BUILT_AT,
  round(FIX_MODEL, 4) as FIX_MODEL,
  round(R_MODEL * 100, 2) as GAP_FIX_MODEL_PCT, iff(abs(R_MODEL) > THR, 'GAP', '') as FLAG_FIX_MODEL,
  round(FIX_AUTO_L7D, 4) as FIX_AUTO_L7D,
  round(R_L7D * 100, 2) as GAP_FIX_L7D_PCT, iff(abs(R_L7D) > THR, 'GAP', '') as FLAG_FIX_L7D,
  round(MBQ_AUTO_RAW, 2) as MBQ_AUTO,
  round(R_QTY_AUTO * 100, 2) as GAP_QTY_AUTO_PCT, iff(abs(R_QTY_AUTO) > THR, 'GAP', '') as FLAG_QTY_AUTO,
  iff(abs(R_MODEL) > THR, 1, 0) as N_GAP_FIX_MODEL, iff(abs(R_L7D) > THR, 1, 0) as N_GAP_FIX_L7D,
  iff(abs(R_QTY_AUTO) > THR, 1, 0) as N_GAP_QTY_AUTO,
  iff(R_MODEL is null, null, round(FIX_BGT, 4)) as FIX_BGT_W_MODEL,
  iff(R_L7D is null, null, round(FIX_BGT, 4)) as FIX_BGT_W_L7D,
  iff(MBQ_AUTO_RAW is null, null, round(MBQ_BGT, 2)) as MBQ_BGT_W_AUTO,
  -- helper columns for the store / total rows in V2Pulse (growth = num / den - 1):
  -- v7: num = VALUE, den = BGT, summed over the rows that have a value -> SUM(VALUE) / SUM(BGT) - 1
  iff(R_PRV is null, null, round(FIX_BGT, 4)) as FIX_BGT_W_PRV,
  iff(R_MODEL is null, null, round(FIX_MODEL, 4)) as GN_MODEL,
  iff(R_L7D is null, null, round(FIX_AUTO_L7D, 4)) as GN_L7D,
  iff(R_PRV is null, null, round(FIX_PRV, 4)) as GN_PRV
from y;