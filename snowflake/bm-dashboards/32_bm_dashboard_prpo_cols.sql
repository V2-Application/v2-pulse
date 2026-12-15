-- B&M DASHBOARD (V2Pulse report 6297b3ba, dataset bm_dashboard) - 15-Dec-2026, piyush.
-- Adds columns to V2RETAIL.PULSE.V_BI_BM_DASHBOARD. Every existing column is unchanged (same names, same values),
-- so the report keeps working before and after its definition is updated. New columns (latest REPORT_DATE only, like
-- the FLOOR PENDING and PPT_V_* columns; earlier dates get NULL):
--   PPT_PEND_GT3 / _GT7 / _GT30   vendor + app PPTs (PRES*, APP*) still pending in SRM routing, uploaded (CREATED_AT, IST)
--                                 more than 3 / 7 / 30 days before the snapshot. Source BRONZE.SRM_PPT_ROUTING_PENDING
--                                 (latest snapshot; fresh daily - BRONZE.SRM_PPT_ROUTING_ALL behind PPT_V_* stopped 24-Nov).
--   M0_AUTO_OTB .. M5_AUTO_OTB    AUTO OTB per PR-PO month from PULSE.PLN_VAR_PO_PR_PO_MJ (PR-PO MJ, B&M > PO RAISING), '000
--                                 like M*_OTB; only when its current month equals the dashboard's M0 month. (First version
--                                 used GOLD.PROTB_PR_VS_PO - wrong per the user, replaced the same day.)
--   DC_SHORT_QTY / _VAL           DC short of the current month ('000 / lakh). PR-PO MJ has 0 everywhere (its source hard-codes
--                                 it), so per the user (15-Dec) "DC MBQ minus DC stock for now": per MAJ_CAT of the live
--                                 purchase plan AKS_GOLD.MTF_PP_PLAN (RDC 'CO', current month), max(BGT_DC_MBQ - DC_STK_Q, 0),
--                                 x1000 = pieces; MAJ_CAT -> SUB_DIVISION via BRONZE.ZMC_MASTER. Value = qty x ACP
--                                 (GLD_STATE_MAJCAT_FIX, as Planning > DC & CO CF Stock), else the PR-PO MJ PO cost per piece.
--                                 Replace with the MIS report's own DC SHORT once its source is known.
--   OVERDUE_PO_QTY / _VAL         open PO qty ('000) / value (lakh) past the current delivery date (CRNT_DEL_AGING > 0).
--   STAT_OVR_AGING_QTY / _VAL     open PO qty ('000) / value (lakh) whose current T&A status is over its ageing
--                                 (CRNT_STAT_OVER_AGING > 0). Both from GOLD.TNA_GRC_PEND_RPT, latest REPORT_DATE.
-- Rollback: backup/V_BI_BM_DASHBOARD_20261215.sql. Run as the view owner (PROGRAMMER_DEV_ROLE or a role above it).
use schema V2RETAIL.PULSE;
create or replace view V_BI_BM_DASHBOARD copy grants as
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
-- 15-Dec-2026: pending vendor + app PPTs by upload age (same PENDING rule as V_BI_PPT_ROUTING: no PO, not rejected / hold / closed)
pps as (select max(SNAPSHOT_DATE) d from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING),
pag as (
  select upper(trim(r.SUBDIVISION)) sd,
    count_if(datediff(day, convert_timezone('Asia/Kolkata', r.CREATED_AT)::date, r.SNAPSHOT_DATE) > 3)  gt3,
    count_if(datediff(day, convert_timezone('Asia/Kolkata', r.CREATED_AT)::date, r.SNAPSHOT_DATE) > 7)  gt7,
    count_if(datediff(day, convert_timezone('Asia/Kolkata', r.CREATED_AT)::date, r.SNAPSHOT_DATE) > 30) gt30
  from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING r join pps on r.SNAPSHOT_DATE = pps.d
  where (r.PPT_NO ilike 'PRES%' or r.PPT_NO ilike 'APP%')
    and trim(coalesce(r.PO_NUMBER, '')) = ''
    and lower(coalesce(r.SRM_STATUS, '')) not in ('rejected', 'hold', 'on_hold', 'closed', 'closed_no_po')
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
select s.*,
  cast(f.FLR_TTL_PO_CNT as number(18,2)) FLR_TTL_PO_CNT, cast(f.FLR_TTL_QTY as number(18,2)) FLR_TTL_QTY, cast(f.FLR_TTL_VAL as number(18,2)) FLR_TTL_VAL,
  cast(f.FLR_GT3_PO_CNT as number(18,2)) FLR_GT3_PO_CNT, cast(f.FLR_GT3_QTY as number(18,2)) FLR_GT3_QTY, cast(f.FLR_GT3_VAL as number(18,2)) FLR_GT3_VAL,
  cast(f.FLR_GT7_PO_CNT as number(18,2)) FLR_GT7_PO_CNT, cast(f.FLR_GT7_QTY as number(18,2)) FLR_GT7_QTY, cast(f.FLR_GT7_VAL as number(18,2)) FLR_GT7_VAL
  ,cast(p.t as number(18,2)) PPT_V_TOTAL, cast(p.p as number(18,2)) PPT_V_PENDING, cast(p.d as number(18,2)) PPT_V_DONE,
  cast(p.h as number(18,2)) PPT_V_HOLD, cast(p.r as number(18,2)) PPT_V_REJECTED,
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
cross join lab
left join ao a on a.sd = upper(trim(s.SUB_DIV)) and s.REPORT_DATE = mx.rd and a.m0l = lab.m0
left join tna t on t.sd = upper(trim(s.SUB_DIV)) and s.REPORT_DATE = mx.rd
left join dcs d on d.sd = upper(trim(s.SUB_DIV)) and s.REPORT_DATE = mx.rd;
