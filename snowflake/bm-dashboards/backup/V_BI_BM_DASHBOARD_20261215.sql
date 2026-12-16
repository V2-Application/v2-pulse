-- Backup of V2RETAIL.PULSE.V_BI_BM_DASHBOARD before the 15-Dec-2026 B&M DASHBOARD change (GET_DDL, owner PROGRAMMER_DEV_ROLE, SELECT to PULSE_SVC_ROLE).
-- Roll back: run this file with COPY GRANTS added after 'create or replace view V_BI_BM_DASHBOARD'.
use schema V2RETAIL.PULSE;
create or replace view V_BI_BM_DASHBOARD(
	REPORT_DATE,
	DATA_DATE,
	SEG,
	DIVISION,
	SUB_DIV,
	M0_LABEL,
	M0_REV_PR,
	M0_DEL_PEND,
	M0_OTB,
	M1_LABEL,
	M1_REV_PR,
	M1_DEL_PEND,
	M1_OTB,
	M2_LABEL,
	M2_REV_PR,
	M2_DEL_PEND,
	M2_OTB,
	M3_LABEL,
	M3_REV_PR,
	M3_DEL_PEND,
	M3_OTB,
	M4_LABEL,
	M4_REV_PR,
	M4_DEL_PEND,
	M4_OTB,
	M5_LABEL,
	M5_REV_PR,
	M5_DEL_PEND,
	M5_OTB,
	PO_TTL_QTY,
	PO_TTL_VAL,
	PO_TD_QTY,
	PO_TD_VAL,
	PO_MTH_QTY,
	PO_MTH_VAL,
	GRC_INI_PR,
	GRC_REV_PR,
	REV_PR_15D_MBQ,
	MTD_GRC,
	MIN_GRC_MJ,
	SALE_BGT,
	SALE_MTD,
	SALE_AS_OF,
	DEBTORS,
	CREDITORS,
	LAST_REFRESHED,
	M0_PR_COVERED,
	M1_PR_COVERED,
	M2_PR_COVERED,
	M3_PR_COVERED,
	M4_PR_COVERED,
	M5_PR_COVERED,
	PPT_TTL,
	PPT_REC_MTD,
	PPT_PEND_PASS_GT2,
	PPT_REC_DAY,
	FLR_TTL_PO_CNT,
	FLR_TTL_QTY,
	FLR_TTL_VAL,
	FLR_GT3_PO_CNT,
	FLR_GT3_QTY,
	FLR_GT3_VAL,
	FLR_GT7_PO_CNT,
	FLR_GT7_QTY,
	FLR_GT7_VAL,
	PPT_V_TOTAL,
	PPT_V_PENDING,
	PPT_V_DONE,
	PPT_V_HOLD,
	PPT_V_REJECTED
) as
with mx as (select max(REPORT_DATE) rd from V2RETAIL.SILVER.V_BI_BM_DASHBOARD_SUBDIV),
pa as (select to_varchar(PO_NUMBER) po, to_varchar(VAR_ART) art, max(upper(trim(SUB_DIV))) sd
       from V2RETAIL.GOLD.PO_PND_REPORT where nullif(trim(SUB_DIV), '') is not null group by 1, 2),
pp as (select to_varchar(PO_NUMBER) po, max(upper(trim(SUB_DIV))) sd, count(distinct SUB_DIV) n
       from V2RETAIL.GOLD.PO_PND_REPORT where nullif(trim(SUB_DIV), '') is not null group by 1),
mc as (select upper(trim(MAJ_CAT)) mc, max(upper(trim(SUB_DIV))) sd
       from V2RETAIL.GOLD.PO_PND_REPORT where nullif(trim(SUB_DIV), '') is not null group by 1),
bm as (select distinct upper(trim(SUB_DIV)) sd from V2RETAIL.SILVER.V_BI_BM_DASHBOARD_SUBDIV, mx where REPORT_DATE = mx.rd),
g as (
  select g.PO_NO, g.PENDING_DAYS, coalesce(g.PENDING_QTY, 0) q, coalesce(g.PENDING_VALUE, 0) v,
         coalesce(pa.sd, iff(pp.n = 1, pp.sd, null), mc.sd, b.sd) sd
  from V2RETAIL.GOLD.GE_GRC_PENDING g
  left join pa on pa.po = g.PO_NO and pa.art = g.ARTICLE
  left join pp on pp.po = g.PO_NO
  left join mc on mc.mc = upper(trim(g.MAJ_CATEGORY))
  left join bm b on b.sd = upper(trim(g.SUB_DIVISION))),
flr as (
  select sd,
    count(distinct iff(q > 0, PO_NO, null))                          FLR_TTL_PO_CNT,
    sum(q) / 1e3                                                     FLR_TTL_QTY,
    sum(v) / 1e5                                                     FLR_TTL_VAL,
    count(distinct iff(q > 0 and PENDING_DAYS > 3, PO_NO, null))     FLR_GT3_PO_CNT,
    sum(iff(PENDING_DAYS > 3, q, 0)) / 1e3                           FLR_GT3_QTY,
    sum(iff(PENDING_DAYS > 3, v, 0)) / 1e5                           FLR_GT3_VAL,
    count(distinct iff(q > 0 and PENDING_DAYS > 7, PO_NO, null))     FLR_GT7_PO_CNT,
    sum(iff(PENDING_DAYS > 7, q, 0)) / 1e3                           FLR_GT7_QTY,
    sum(iff(PENDING_DAYS > 7, v, 0)) / 1e5                           FLR_GT7_VAL
  from g where sd is not null group by 1),
-- PPT -> PO Routing page, Vendor Presentation tab (PRES + APP), same buckets as the page tiles
ppt as (
  select upper(trim(SUB_DIVISION)) sd, sum(VEN_TOTAL) t, sum(VEN_PENDING) p, sum(VEN_DONE) d, sum(VEN_HOLD) h, sum(VEN_REJECTED) r
  from V2RETAIL.PULSE.V_BI_PPT_ROUTING group by 1)
select s.*,
  cast(f.FLR_TTL_PO_CNT as number(18,2)) FLR_TTL_PO_CNT, cast(f.FLR_TTL_QTY as number(18,2)) FLR_TTL_QTY, cast(f.FLR_TTL_VAL as number(18,2)) FLR_TTL_VAL,
  cast(f.FLR_GT3_PO_CNT as number(18,2)) FLR_GT3_PO_CNT, cast(f.FLR_GT3_QTY as number(18,2)) FLR_GT3_QTY, cast(f.FLR_GT3_VAL as number(18,2)) FLR_GT3_VAL,
  cast(f.FLR_GT7_PO_CNT as number(18,2)) FLR_GT7_PO_CNT, cast(f.FLR_GT7_QTY as number(18,2)) FLR_GT7_QTY, cast(f.FLR_GT7_VAL as number(18,2)) FLR_GT7_VAL
  ,cast(p.t as number(18,2)) PPT_V_TOTAL, cast(p.p as number(18,2)) PPT_V_PENDING, cast(p.d as number(18,2)) PPT_V_DONE,
  cast(p.h as number(18,2)) PPT_V_HOLD, cast(p.r as number(18,2)) PPT_V_REJECTED
from V2RETAIL.SILVER.V_BI_BM_DASHBOARD_SUBDIV s
cross join mx
left join flr f on f.sd = upper(trim(s.SUB_DIV)) and s.REPORT_DATE = mx.rd
left join ppt p on p.sd = upper(trim(s.SUB_DIV)) and s.REPORT_DATE = mx.rd;
