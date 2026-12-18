-- B&M DASHBOARD (report 6297b3ba-db95-41b6-b237-12af98ed21f3): PR-PO month columns from the PR vs PO vs GRC vs OTB report.
-- 18-Dec-2026, Pinku: "get INT PR, DEL PND QTY, OTB Q, AUTO OTB Q columns value from pln-var-po-pr-po-mj and add on B&M DASHBOARD
-- REV PR, TTL DEL, OTB, AUTO OTB monthly wise". Same view as live (backup/V_BI_BM_DASHBOARD_20261218.sql) plus CTE pr:
--   M0..M5 REV_PR   = SUM(INT_PR_Q)        / 1000   (INT-PR-Q in the report)
--   M0..M5 DEL_PEND = SUM(DEL_PEND_PO_QTY) / 1000   (DEL-PEND-PO-QTY)
--   M0..M5 OTB      = SUM(OTB_Q)           / 1000   (OTB-Q, signed - negative = more PO than plan)
--   M0..M5 PR_COVERED = REV_PR - OTB (ACH% follows)
--   M0..M5 AUTO_OTB unchanged: already SUM(AUTO_OTB_Q) / 1000 from the same table (15-Dec-2026).
-- BAND_NO 0 = current month = M0 (guarded by the month label, as AUTO OTB). Latest REPORT_DATE only; history rows keep the SP values.
-- Run as ACCOUNTADMIN (or the view owner). Rollback: 36_v_bi_bm_dashboard_prpo_report_ROLLBACK.sql (= the live view of 18-Dec).
-- After running: the V2Pulse copy (mart.ds_bm_dashboard) reloads on its next sync (change detected), or Refresh in V2Pulse admin.
create or replace view V2RETAIL.PULSE.V_BI_BM_DASHBOARD(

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
	PPT_V_REJECTED,
	PPT_PEND_GT3,
	PPT_PEND_GT7,
	PPT_PEND_GT30,
	M0_AUTO_OTB,
	M1_AUTO_OTB,
	M2_AUTO_OTB,
	M3_AUTO_OTB,
	M4_AUTO_OTB,
	M5_AUTO_OTB,
	OVERDUE_PO_QTY,
	OVERDUE_PO_VAL,
	STAT_OVR_AGING_QTY,
	STAT_OVR_AGING_VAL,
	DC_SHORT_QTY,
	DC_SHORT_VAL
) as
with mx as (select max(REPORT_DATE) rd from V2RETAIL.SILVER.V_BI_BM_DASHBOARD_SUBDIV),
-- the dashboard's current month on the latest date (rows of sub-divisions without PR-PO data have no label of their own)
lab as (select max(s.M0_LABEL) m0 from V2RETAIL.SILVER.V_BI_BM_DASHBOARD_SUBDIV s, mx where s.REPORT_DATE = mx.rd),
pa as (select to_varchar(PO_NUMBER) po, to_varchar(VAR_ART) art, max(upper(trim(SUB_DIV))) sd
       from V2RETAIL.GOLD.PO_PND_REPORT where nullif(trim(SUB_DIV), '') is not null group by 1, 2),
pp as (select to_varchar(PO_NUMBER) po, max(upper(trim(SUB_DIV))) sd, count(distinct SUB_DIV) n
       from V2RETAIL.GOLD.PO_PND_REPORT where nullif(trim(SUB_DIV), '') is not null group by 1),
mc as (select upper(trim(MAJ_CAT)) mc, max(upper(trim(SUB_DIV))) sd
       from V2RETAIL.GOLD.PO_PND_REPORT where nullif(trim(SUB_DIV), '') is not null group by 1),
bm as (select upper(trim(SUB_DIV)) sd from V2RETAIL.SILVER.V_BI_BM_DASHBOARD_SUBDIV, mx where REPORT_DATE = mx.rd group by 1),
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
  from V2RETAIL.PULSE.V_BI_PPT_ROUTING group by 1),
-- 15-Dec-2026: pending PPTs by upload age (same PENDING rule as V_BI_PPT_ROUTING: no PO, not rejected / hold / closed)
-- 15-Dec-2026 (v4, Pinku: "pending ppt 112 in V2Pulse, 80 in the buying portal"): VENDOR presentations only (PRES-*), as the
-- portal's Vendor Presentation tab; PEND = PENDING PPT now comes from here too (fresh daily) instead of the 24-Nov copy.
-- 17-Dec-2026 (Pinku: "pending ppt 66 in V2Pulse, 84 in the buying portal; include APP presentations"): the portal's
-- Vendor Presentation tab lists PRES-* AND APP-* PPTs; the 15-Dec v4 filter kept PRES-* only, so 24 pending and 5 on-hold
-- APP PPTs were missing. pag (PENDING / >3 / >7 / >30 DAYS) and phd (ON HOLD) now take PRES-* and APP-*; V2PD-* (PD tab)
-- stays out.
pps as (select max(SNAPSHOT_DATE) d from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING),
pag as (
  select upper(trim(r.SUBDIVISION)) sd,
    count(*) pend,
    count_if(datediff(day, convert_timezone('Asia/Kolkata', r.CREATED_AT)::date, r.SNAPSHOT_DATE) > 3)  gt3,
    count_if(datediff(day, convert_timezone('Asia/Kolkata', r.CREATED_AT)::date, r.SNAPSHOT_DATE) > 7)  gt7,
    count_if(datediff(day, convert_timezone('Asia/Kolkata', r.CREATED_AT)::date, r.SNAPSHOT_DATE) > 30) gt30
  from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING r join pps on r.SNAPSHOT_DATE = pps.d
  where (r.PPT_NO ilike 'PRES%' or r.PPT_NO ilike 'APP%')
    and trim(coalesce(r.PO_NUMBER, '')) = ''
    and lower(coalesce(r.SRM_STATUS, '')) not in ('rejected', 'hold', 'on_hold', 'closed', 'closed_no_po')
  group by 1),
-- 15-Dec-2026 (v4): ON HOLD vendor PPTs (PRES-*, status hold, no PO) from the fresh daily BRONZE.SRM_PRESENTATIONS
phs as (select max(SNAPSHOT_DATE) d from V2RETAIL.BRONZE.SRM_PRESENTATIONS),
phd as (
  select upper(trim(p.SUB_DIVISION)) sd, count(*) h
  from V2RETAIL.BRONZE.SRM_PRESENTATIONS p join phs on p.SNAPSHOT_DATE = phs.d
  where (p.REF_NO ilike 'PRES%' or p.REF_NO ilike 'APP%') and lower(coalesce(p.STATUS, '')) in ('hold', 'on_hold') and trim(coalesce(p.PO_NUMBER, '')) = ''
  group by 1),
-- 15-Dec-2026 (v2, user: "auto otb data is coming wrong"): AUTO OTB per month and DC SHORT from the PR-PO MJ data behind
-- B&M > PO RAISING (PULSE.PLN_VAR_PO_PR_PO_MJ, copy of SILVER.VW_VAR_PO_PR_PO_MJ_RPT_V every 30 min). Qty in pieces there -> '000;
-- value in rupees -> lakh. BAND_NO 0 = current month (CM) = the dashboard's M0; m0l guards the month alignment.
ao as (
  select upper(trim(SUB_DIV)) sd,
    max(iff(BAND_NO = 0, upper(to_char(to_date(DEL_MONTH || '-01'), 'MON-YY')), null)) m0l,
    sum(iff(BAND_NO = 0, AUTO_OTB_Q, 0)) / 1e3 a0, sum(iff(BAND_NO = 1, AUTO_OTB_Q, 0)) / 1e3 a1,
    sum(iff(BAND_NO = 2, AUTO_OTB_Q, 0)) / 1e3 a2, sum(iff(BAND_NO = 3, AUTO_OTB_Q, 0)) / 1e3 a3,
    sum(iff(BAND_NO = 4, AUTO_OTB_Q, 0)) / 1e3 a4, sum(iff(BAND_NO = 5, AUTO_OTB_Q, 0)) / 1e3 a5
  from V2RETAIL.PULSE.PLN_VAR_PO_PR_PO_MJ
  group by 1),
-- 15-Dec-2026 (v3): DC SHORT = DC MBQ - DC stock, current month, per MAJ_CAT, never below 0 (see header)
dcp as (
  select p.MAJ_CAT, sum(greatest(coalesce(p.BGT_DC_MBQ, 0) - coalesce(p.DC_STK_Q, 0), 0)) * 1000 q
  from V2RETAIL.AKS_GOLD.MTF_PP_PLAN p
  where p.MONTH_ID = to_number(to_char(convert_timezone('Asia/Kolkata', current_timestamp())::date, 'YYYYMM'))
  group by 1),
dmj as (select MAJ_CAT, max(SUB_DIVISION) sd from V2RETAIL.BRONZE.ZMC_MASTER group by 1),
dap as (select PERIOD from V2RETAIL.AKS_GOLD.GLD_STATE_MAJCAT_FIX where ACP > 0 group by 1 order by max(BUILT_AT) desc limit 1),
dac as (select MAJ_CAT, avg(ACP) r from V2RETAIL.AKS_GOLD.GLD_STATE_MAJCAT_FIX where ACP > 0 and PERIOD = (select PERIOD from dap) group by 1),
daa as (select MAJ_CAT, avg(ACP) r from V2RETAIL.AKS_GOLD.GLD_STATE_MAJCAT_FIX where ACP > 0 group by 1),
dpo as (select upper(trim(MAJ_CAT)) MAJ_CAT, sum(TOTAL_PO_RAISED_VAL) / nullif(sum(TOTAL_PO_RAISED_QTY), 0) r
        from V2RETAIL.PULSE.PLN_VAR_PO_PR_PO_MJ where TOTAL_PO_RAISED_QTY > 0 and TOTAL_PO_RAISED_VAL > 0 group by 1),
dcs as (
  select upper(trim(dmj.sd)) sd, sum(dcp.q) / 1e3 dcs_q, sum(dcp.q * coalesce(dac.r, daa.r, dpo.r, 0)) / 1e5 dcs_v
  from dcp join dmj on dmj.MAJ_CAT = dcp.MAJ_CAT
  left join dac on dac.MAJ_CAT = dcp.MAJ_CAT left join daa on daa.MAJ_CAT = dcp.MAJ_CAT
  left join dpo on dpo.MAJ_CAT = upper(trim(dcp.MAJ_CAT))
  group by 1),
-- 18-Dec-2026 (Pinku: "get INT PR, DEL PND QTY, OTB Q, AUTO OTB Q from pln-var-po-pr-po-mj and add on B&M DASHBOARD REV PR,
-- TTL DEL, OTB, AUTO OTB month wise"): REV PR = INT_PR_Q, TTL DEL PEN = DEL_PEND_PO_QTY, OTB = OTB_Q (signed, as the report's
-- OTB-Q total and as AUTO OTB) from PULSE.PLN_VAR_PO_PR_PO_MJ (copy of SILVER.VW_VAR_PO_PR_PO_MJ_RPT_V every 30 min), '000 pieces;
-- PR_COVERED = REV PR - OTB again. Latest REPORT_DATE only, sub-divisions the report has; older dates / others keep the SP's values.
pr as (
  select upper(trim(SUB_DIV)) sd,
    max(iff(BAND_NO = 0, upper(to_char(to_date(DEL_MONTH || '-01'), 'MON-YY')), null)) m0l,
    sum(iff(BAND_NO = 0, INT_PR_Q, 0)) / 1e3 r0, sum(iff(BAND_NO = 0, DEL_PEND_PO_QTY, 0)) / 1e3 d0, sum(iff(BAND_NO = 0, OTB_Q, 0)) / 1e3 o0,
    sum(iff(BAND_NO = 1, INT_PR_Q, 0)) / 1e3 r1, sum(iff(BAND_NO = 1, DEL_PEND_PO_QTY, 0)) / 1e3 d1, sum(iff(BAND_NO = 1, OTB_Q, 0)) / 1e3 o1,
    sum(iff(BAND_NO = 2, INT_PR_Q, 0)) / 1e3 r2, sum(iff(BAND_NO = 2, DEL_PEND_PO_QTY, 0)) / 1e3 d2, sum(iff(BAND_NO = 2, OTB_Q, 0)) / 1e3 o2,
    sum(iff(BAND_NO = 3, INT_PR_Q, 0)) / 1e3 r3, sum(iff(BAND_NO = 3, DEL_PEND_PO_QTY, 0)) / 1e3 d3, sum(iff(BAND_NO = 3, OTB_Q, 0)) / 1e3 o3,
    sum(iff(BAND_NO = 4, INT_PR_Q, 0)) / 1e3 r4, sum(iff(BAND_NO = 4, DEL_PEND_PO_QTY, 0)) / 1e3 d4, sum(iff(BAND_NO = 4, OTB_Q, 0)) / 1e3 o4,
    sum(iff(BAND_NO = 5, INT_PR_Q, 0)) / 1e3 r5, sum(iff(BAND_NO = 5, DEL_PEND_PO_QTY, 0)) / 1e3 d5, sum(iff(BAND_NO = 5, OTB_Q, 0)) / 1e3 o5
  from V2RETAIL.PULSE.PLN_VAR_PO_PR_PO_MJ
  group by 1),
-- 15-Dec-2026: overdue and status-over-ageing open POs from T&A (GOLD.TNA_GRC_PEND_RPT, latest REPORT_DATE)
tna as (
  select upper(trim(SUB_DIV)) sd,
    sum(iff(CRNT_DEL_AGING > 0, PEND_PO_QTY, 0)) / 1e3        od_q,
    sum(iff(CRNT_DEL_AGING > 0, PEND_PO_VAL, 0)) / 1e5        od_v,
    sum(iff(CRNT_STAT_OVER_AGING > 0, PEND_PO_QTY, 0)) / 1e3  so_q,
    sum(iff(CRNT_STAT_OVER_AGING > 0, PEND_PO_VAL, 0)) / 1e5  so_v
  from V2RETAIL.GOLD.TNA_GRC_PEND_RPT
  where REPORT_DATE = (select max(REPORT_DATE) from V2RETAIL.GOLD.TNA_GRC_PEND_RPT)
  group by 1)
select
  s.REPORT_DATE, s.DATA_DATE, s.SEG, s.DIVISION, s.SUB_DIV, s.M0_LABEL, cast(iff(r.sd is not null, r.r0, s.M0_REV_PR) as number(18,2)) M0_REV_PR,
  cast(iff(r.sd is not null, r.d0, s.M0_DEL_PEND) as number(18,2)) M0_DEL_PEND, cast(iff(r.sd is not null, r.o0, s.M0_OTB) as number(18,2)) M0_OTB,
  s.M1_LABEL, cast(iff(r.sd is not null, r.r1, s.M1_REV_PR) as number(18,2)) M1_REV_PR,
  cast(iff(r.sd is not null, r.d1, s.M1_DEL_PEND) as number(18,2)) M1_DEL_PEND, cast(iff(r.sd is not null, r.o1, s.M1_OTB) as number(18,2)) M1_OTB,
  s.M2_LABEL, cast(iff(r.sd is not null, r.r2, s.M2_REV_PR) as number(18,2)) M2_REV_PR,
  cast(iff(r.sd is not null, r.d2, s.M2_DEL_PEND) as number(18,2)) M2_DEL_PEND, cast(iff(r.sd is not null, r.o2, s.M2_OTB) as number(18,2)) M2_OTB,
  s.M3_LABEL, cast(iff(r.sd is not null, r.r3, s.M3_REV_PR) as number(18,2)) M3_REV_PR,
  cast(iff(r.sd is not null, r.d3, s.M3_DEL_PEND) as number(18,2)) M3_DEL_PEND, cast(iff(r.sd is not null, r.o3, s.M3_OTB) as number(18,2)) M3_OTB,
  s.M4_LABEL, cast(iff(r.sd is not null, r.r4, s.M4_REV_PR) as number(18,2)) M4_REV_PR,
  cast(iff(r.sd is not null, r.d4, s.M4_DEL_PEND) as number(18,2)) M4_DEL_PEND, cast(iff(r.sd is not null, r.o4, s.M4_OTB) as number(18,2)) M4_OTB,
  s.M5_LABEL, cast(iff(r.sd is not null, r.r5, s.M5_REV_PR) as number(18,2)) M5_REV_PR,
  cast(iff(r.sd is not null, r.d5, s.M5_DEL_PEND) as number(18,2)) M5_DEL_PEND, cast(iff(r.sd is not null, r.o5, s.M5_OTB) as number(18,2)) M5_OTB,
  s.PO_TTL_QTY, s.PO_TTL_VAL, s.PO_TD_QTY, s.PO_TD_VAL, s.PO_MTH_QTY, s.PO_MTH_VAL, s.GRC_INI_PR, s.GRC_REV_PR, s.REV_PR_15D_MBQ, s.MTD_GRC,
  s.MIN_GRC_MJ, s.SALE_BGT, s.SALE_MTD, s.SALE_AS_OF, s.DEBTORS, s.CREDITORS, s.LAST_REFRESHED,
  cast(iff(r.sd is not null, r.r0 - r.o0, s.M0_PR_COVERED) as number(18,2)) M0_PR_COVERED,
  cast(iff(r.sd is not null, r.r1 - r.o1, s.M1_PR_COVERED) as number(18,2)) M1_PR_COVERED,
  cast(iff(r.sd is not null, r.r2 - r.o2, s.M2_PR_COVERED) as number(18,2)) M2_PR_COVERED,
  cast(iff(r.sd is not null, r.r3 - r.o3, s.M3_PR_COVERED) as number(18,2)) M3_PR_COVERED,
  cast(iff(r.sd is not null, r.r4 - r.o4, s.M4_PR_COVERED) as number(18,2)) M4_PR_COVERED,
  cast(iff(r.sd is not null, r.r5 - r.o5, s.M5_PR_COVERED) as number(18,2)) M5_PR_COVERED, s.PPT_TTL, s.PPT_REC_MTD, s.PPT_PEND_PASS_GT2,
  s.PPT_REC_DAY,
  cast(f.FLR_TTL_PO_CNT as number(18,2)) FLR_TTL_PO_CNT, cast(f.FLR_TTL_QTY as number(18,2)) FLR_TTL_QTY, cast(f.FLR_TTL_VAL as number(18,2)) FLR_TTL_VAL,
  cast(f.FLR_GT3_PO_CNT as number(18,2)) FLR_GT3_PO_CNT, cast(f.FLR_GT3_QTY as number(18,2)) FLR_GT3_QTY, cast(f.FLR_GT3_VAL as number(18,2)) FLR_GT3_VAL,
  cast(f.FLR_GT7_PO_CNT as number(18,2)) FLR_GT7_PO_CNT, cast(f.FLR_GT7_QTY as number(18,2)) FLR_GT7_QTY, cast(f.FLR_GT7_VAL as number(18,2)) FLR_GT7_VAL
  ,cast(p.t as number(18,2)) PPT_V_TOTAL, cast(iff(s.REPORT_DATE = mx.rd, coalesce(pg.pend, 0), null) as number(18,2)) PPT_V_PENDING, cast(p.d as number(18,2)) PPT_V_DONE,
  cast(iff(s.REPORT_DATE = mx.rd, coalesce(ph.h, 0), null) as number(18,2)) PPT_V_HOLD, cast(p.r as number(18,2)) PPT_V_REJECTED,
  -- 15-Dec-2026 additions (latest REPORT_DATE only)
  cast(iff(s.REPORT_DATE = mx.rd, coalesce(pg.gt3, 0), null) as number(18,2))  PPT_PEND_GT3,
  cast(iff(s.REPORT_DATE = mx.rd, coalesce(pg.gt7, 0), null) as number(18,2))  PPT_PEND_GT7,
  cast(iff(s.REPORT_DATE = mx.rd, coalesce(pg.gt30, 0), null) as number(18,2)) PPT_PEND_GT30,
  cast(a.a0 as number(18,2)) M0_AUTO_OTB, cast(a.a1 as number(18,2)) M1_AUTO_OTB, cast(a.a2 as number(18,2)) M2_AUTO_OTB,
  cast(a.a3 as number(18,2)) M3_AUTO_OTB, cast(a.a4 as number(18,2)) M4_AUTO_OTB, cast(a.a5 as number(18,2)) M5_AUTO_OTB,
  cast(t.od_q as number(18,2)) OVERDUE_PO_QTY, cast(t.od_v as number(18,2)) OVERDUE_PO_VAL,
  cast(t.so_q as number(18,2)) STAT_OVR_AGING_QTY, cast(t.so_v as number(18,2)) STAT_OVR_AGING_VAL,
  cast(iff(s.REPORT_DATE = mx.rd, coalesce(d.dcs_q, 0), null) as number(18,2)) DC_SHORT_QTY,
  cast(iff(s.REPORT_DATE = mx.rd, coalesce(d.dcs_v, 0), null) as number(18,2)) DC_SHORT_VAL
from V2RETAIL.SILVER.V_BI_BM_DASHBOARD_SUBDIV s
cross join mx
left join flr f on f.sd = upper(trim(s.SUB_DIV)) and s.REPORT_DATE = mx.rd
left join ppt p on p.sd = upper(trim(s.SUB_DIV)) and s.REPORT_DATE = mx.rd
left join pag pg on pg.sd = upper(trim(s.SUB_DIV)) and s.REPORT_DATE = mx.rd
left join phd ph on ph.sd = upper(trim(s.SUB_DIV)) and s.REPORT_DATE = mx.rd
cross join lab
left join ao a on a.sd = upper(trim(s.SUB_DIV)) and s.REPORT_DATE = mx.rd and a.m0l = lab.m0
left join tna t on t.sd = upper(trim(s.SUB_DIV)) and s.REPORT_DATE = mx.rd
left join dcs d on d.sd = upper(trim(s.SUB_DIV)) and s.REPORT_DATE = mx.rd
left join pr r on r.sd = upper(trim(s.SUB_DIV)) and s.REPORT_DATE = mx.rd and r.m0l = lab.m0;
