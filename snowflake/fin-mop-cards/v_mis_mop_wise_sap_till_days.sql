-- 31-Dec-2026 (Finance, Dhyanu): 3.2-MOP VS SAP-SALE-RPT cards.
-- Apr-May 2026 have no Axapta tender (MIS_AX_MOP_TMP keeps only complete payment days: the history load before
-- Jun-2026 dropped the cash change lines), so TILL_AMT is null there while SAP_AMT is not. The SAP TENDER card and
-- SAP / Till pct summed SAP over those days too: 01-Apr..28-Dec showed 2686 Cr till vs 3380 Cr SAP (126 pct),
-- 693.71 Cr of it SAP tender with no till to compare.
-- New last column SAP_AMT_TB = SAP tender only where the row has a till basis (TILL_AMT not null). SAP_AMT is unchanged.
-- 31-Dec-2026 later (Finance mail from Ram Kishan, user: "fix it"): SAP tender includes the money the tills took for loyalty
-- cards, which SAP bills separately (not FP / CFP), so the MOP report ran 1.50 Cr above the AXP report for 1-27 Dec.
-- LOYALTY_AMT = Axapta loyalty-card sale of the store-day (GOLD.MIS_GAP_AXAPTA_VS_SAP.AX_LOYALTY), once per store-day on
-- its CASH row (else its first MOP row) so totals never double-count; SAP_LESS_LOY = SAP_AMT_TB less LOYALTY_AMT.
-- Run as PROGRAMMER_DEV_ROLE (owner) with sf_admin.py; copy grants keeps PULSE_SVC_ROLE SELECT.
use secondary roles none;
create or replace view V2RETAIL.PULSE.V_MIS_MOP_WISE(
	TRANSDATE,
	STORE,
	ST_NAME,
	ZONE,
	REGION,
	CLUSTER,
	STATE,
	MOP,
	AX_AMT,
	MPOS_AMT,
	TILL_AMT,
	SAP_AMT,
	AX_VS_SAP,
	ABS_GAP,
	GAP_FLAG,
	LAST_REFRESHED,
	CLUSTER_HEAD,
	POS_GAP,
	NEG_GAP,
	GAP_100,
	SAP_AMT_TB,
	LOYALTY_AMT,
	SAP_LESS_LOY
) copy grants as
  select g.*, h.CLUSTER_HEAD, round(greatest(nvl(g.AX_VS_SAP, 0), 0), 2) as POS_GAP, round(least(nvl(g.AX_VS_SAP, 0), 0), 2) as NEG_GAP,
         case when nvl(g.AX_VS_SAP, 0) >= 100 then 'POSITIVE GAP (>= 100)' when nvl(g.AX_VS_SAP, 0) <= -100 then 'NEGATIVE GAP (<= -100)'
              when abs(nvl(g.AX_VS_SAP, 0)) >= 1 then 'SMALL GAP (< 100)' else 'MATCHED' end as GAP_100,
         iff(g.TILL_AMT is null, null, g.SAP_AMT) as SAP_AMT_TB,
         iff(row_number() over (partition by g.TRANSDATE, g.STORE order by iff(g.MOP = 'CASH', 0, 1), g.MOP) = 1,
             nullif(round(nvl(x.AX_LOYALTY, 0), 2), 0), null) as LOYALTY_AMT,
         round(SAP_AMT_TB - nvl(LOYALTY_AMT, 0), 2) as SAP_LESS_LOY
  from V2RETAIL.GOLD.MIS_GAP_MOP_WISE g
  left join V2RETAIL.PULSE.V_MIS_STORE_HIER h on h.SC = g.STORE
  left join V2RETAIL.GOLD.MIS_GAP_AXAPTA_VS_SAP x on x.TRANSDATE = g.TRANSDATE and x.STORE = g.STORE;
