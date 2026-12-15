-- B&M DASHBOARD (V2Pulse report 6297b3ba, dataset bm_dashboard) - 15-Dec-2026, Pinku.
-- User: "in V2Pulse pending ppt show 112 but buying portal 80 - I want the same data in V2Pulse".
-- Cause: PPT_V_PENDING / PPT_V_HOLD came from PULSE.V_BI_PPT_ROUTING = BRONZE.SRM_PPT_ROUTING_ALL, whose last snapshot is
-- 24-Nov-2026 (the buying-app export of that table stopped), and they counted vendor + app PPTs together.
-- Change (v4 on top of the live v3 - every other column is unchanged, checked by query):
--   PPT_V_PENDING            vendor PPTs (PRES-*) pending in routing (no PO, not rejected / hold / closed) from the fresh daily
--                            BRONZE.SRM_PPT_ROUTING_PENDING (loaded 07:00 IST) = the portal's Vendor Presentation > PENDING PPT
--   PPT_V_HOLD               vendor PPTs on hold (status hold, no PO) from the fresh daily BRONZE.SRM_PRESENTATIONS
--   PPT_PEND_GT3 / 7 / 30    vendor PPTs only (were vendor + app), so they are a part of PENDING PPT
--   Latest REPORT_DATE only (earlier dates NULL), like the other PPT columns.
--   PPT_V_TOTAL / DONE / REJECTED still come from the 24-Nov copy (not shown in the report tables); they need the
--   SRM_PPT_ROUTING_ALL export restarted by the buying-app team.
-- Test (15-Dec, query of the new body): PENDING 63 / ON HOLD 11 vs 112 / 13 before; feed of 07:00 IST, the portal is live
-- (80 / 10 at the time: PPTs received during the day show the next morning). M0_OTB, DC_SHORT and the rest identical.
-- After running: the report reads this view live (dataset cache up to 15 min) - no rebuild needed.
-- Rollback: backup/V_BI_BM_DASHBOARD_20261215_v3.sql. Run as the view owner (PROGRAMMER_DEV_ROLE or a role above it).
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
-- 15-Dec-2026: pending PPTs by upload age (same PENDING rule as V_BI_PPT_ROUTING: no PO, not rejected / hold / closed)
-- 15-Dec-2026 (v4, Pinku: "pending ppt 112 in V2Pulse, 80 in the buying portal"): VENDOR presentations only (PRES-*), as the
-- portal's Vendor Presentation tab; PEND = PENDING PPT now comes from here too (fresh daily) instead of the 24-Nov copy.
pps as (select max(SNAPSHOT_DATE) d from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING),
pag as (
  select upper(trim(r.SUBDIVISION)) sd,
    count(*) pend,
    count_if(datediff(day, convert_timezone('Asia/Kolkata', r.CREATED_AT)::date, r.SNAPSHOT_DATE) > 3)  gt3,
    count_if(datediff(day, convert_timezone('Asia/Kolkata', r.CREATED_AT)::date, r.SNAPSHOT_DATE) > 7)  gt7,
    count_if(datediff(day, convert_timezone('Asia/Kolkata', r.CREATED_AT)::date, r.SNAPSHOT_DATE) > 30) gt30
  from V2RETAIL.BRONZE.SRM_PPT_ROUTING_PENDING r join pps on r.SNAPSHOT_DATE = pps.d
  where r.PPT_NO ilike 'PRES%'
    and trim(coalesce(r.PO_NUMBER, '')) = ''
    and lower(coalesce(r.SRM_STATUS, '')) not in ('rejected', 'hold', 'on_hold', 'closed', 'closed_no_po')
  group by 1),
-- 15-Dec-2026 (v4): ON HOLD vendor PPTs (PRES-*, status hold, no PO) from the fresh daily BRONZE.SRM_PRESENTATIONS
phs as (select max(SNAPSHOT_DATE) d from V2RETAIL.BRONZE.SRM_PRESENTATIONS),
phd as (
  select upper(trim(p.SUB_DIVISION)) sd, count(*) h
  from V2RETAIL.BRONZE.SRM_PRESENTATIONS p join phs on p.SNAPSHOT_DATE = phs.d
  where p.REF_NO ilike 'PRES%' and lower(coalesce(p.STATUS, '')) in ('hold', 'on_hold') and trim(coalesce(p.PO_NUMBER, '')) = ''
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
left join dcs d on d.sd = upper(trim(s.SUB_DIV)) and s.REPORT_DATE = mx.rd;
