-- 23-Dec-2026 (Finance, Dhyanu): finance's 3.2-AX-LOYALTY VS SAP-RPT (AX-LOYALTY VS MOP-REPORT) for V2Pulse.
-- Loyalty cards sold in Axapta (AX_LOYALTY) against SAP's loyalty-card postings (SAP_LOYALTY, GL 3101000021/22/23 x 1.18),
-- per store-day, from V2RETAIL.PULSE.V_MIS_AXAPTA_VS_SAP (GOLD.MIS_GAP_AXAPTA_VS_SAP, SP_REFRESH_MIS_GAP, 08:15 + 11:15 IST).
-- Every store that has a row in a month gets one row for every day of that month (up to the latest day loaded), so the
-- 01-SUMMARY TD | MTD layout keeps a store that sold nothing on the day picked (finance shows it with TD 0).
-- As finance does: only store-days with loyalty on either side (AX or SAP not 0) are rows (HAS_ROW = Y, the 02-DETAIL page),
-- and only stores with such a day in the month get that month's filled-in days (the 01-SUMMARY store list).
create or replace view V2RETAIL.PULSE.V_FIN_AX_LOYALTY copy grants as
with b as (
  select TRANSDATE, STORE, ST_NAME, ZONE, REGION, CLUSTER, STATE, CLUSTER_HEAD,
         nvl(AX_LOYALTY, 0) as AX_LOY, nvl(SAP_LOYALTY, 0) as SAP_LOY, LAST_REFRESHED
  from V2RETAIL.PULSE.V_MIS_AXAPTA_VS_SAP
  where TRANSDATE >= '2025-04-01'::date
    and (nvl(AX_LOYALTY, 0) <> 0 or nvl(SAP_LOYALTY, 0) <> 0)),
mx as (select max(TRANSDATE) as D, max(LAST_REFRESHED) as LR from b),
cal as (select dateadd(day, seq4(), '2025-04-01'::date) as D from table(generator(rowcount => 2000))),
sm as (select distinct STORE, date_trunc('month', TRANSDATE) as M from b),
attr as (select STORE, ST_NAME, ZONE, REGION, CLUSTER, STATE, CLUSTER_HEAD from b
         qualify row_number() over (partition by STORE order by TRANSDATE desc) = 1),
d as (select c.D as TRANSDATE, sm.STORE from sm join cal c on date_trunc('month', c.D) = sm.M join mx on c.D <= mx.D)
select d.TRANSDATE, d.STORE, a.ST_NAME, a.ZONE, a.REGION, a.CLUSTER, a.STATE, a.CLUSTER_HEAD,
       iff(b.STORE is null, 'N', 'Y') as HAS_ROW,
       round(nvl(b.AX_LOY, 0), 2) as AX_LOYALTY,
       round(nvl(b.SAP_LOY, 0), 2) as SAP_LOYALTY,
       round(nvl(b.AX_LOY, 0) - nvl(b.SAP_LOY, 0), 2) as DIFF_LOYALTY,
       round(sum(nvl(b.AX_LOY, 0)) over (partition by d.STORE, date_trunc('month', d.TRANSDATE) order by d.TRANSDATE
                                         rows between unbounded preceding and current row), 2) as AX_LOYALTY_MTD,
       round(sum(nvl(b.SAP_LOY, 0)) over (partition by d.STORE, date_trunc('month', d.TRANSDATE) order by d.TRANSDATE
                                          rows between unbounded preceding and current row), 2) as SAP_LOYALTY_MTD,
       round(AX_LOYALTY_MTD - SAP_LOYALTY_MTD, 2) as DIFF_LOYALTY_MTD,
       iff(abs(nvl(b.AX_LOY, 0) - nvl(b.SAP_LOY, 0)) >= 1, 'GAP', 'MATCHED') as GAP_FLAG,
       iff(abs(round(AX_LOYALTY_MTD - SAP_LOYALTY_MTD, 2)) >= 1, 'GAP', 'MATCHED') as GAP_FLAG_MTD,
       mx.LR as LAST_REFRESHED
from d
cross join mx
left join b on b.STORE = d.STORE and b.TRANSDATE = d.TRANSDATE
left join attr a on a.STORE = d.STORE;

grant select on view V2RETAIL.PULSE.V_FIN_AX_LOYALTY to role PULSE_SVC_ROLE;
