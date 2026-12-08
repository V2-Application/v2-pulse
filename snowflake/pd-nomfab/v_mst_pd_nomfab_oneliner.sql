-- V2RETAIL.PULSE.V_MST_PD_NOMFAB_ONELINER: rows for the 3 NOMINATE one-liner MIS pages (master pd-nomfab-oneliner).
-- As live in Snowflake on 02-Dec-2026 (GET_DDL), including the PO_PRE_PO_NO column added that day.
-- Source: GOLD.PD_NOM_FAB_TO_PO (built by SILVER.V_PD_NOM_FAB_TO_PO_BUILD, task GOLD.TSK_PD_NOM_FAB_TO_PO 11:00 + 16:00 IST).
-- New columns go at the END (masters keep column order; pages read by name). COPY GRANTS keeps PULSE_SVC_ROLE's SELECT.
create or replace view V2RETAIL.PULSE.V_MST_PD_NOMFAB_ONELINER(
	NOM_TYPE,
	FAB_ART_NO,
	WEAVE01,
	FAB_DIV,
	FG_ART_NO,
	FG_DIV,
	FG_SUB_DIV,
	BODY_NO,
	PO_NO,
	PO_QTY,
	LAST_REFRESHED,
	ROW_NO,
	PO_PRE_PO_NO
) COPY GRANTS
COMMENT='Rows for the 3 NOMINATE one-liner MIS pages (/mis/nomfab-weave, /mis/nomfab-div, /mis/nomfab-subdiv; master pd-nomfab-oneliner): every row of GOLD.PD_NOM_FAB_TO_PO (Nominated Fabric report: fabric x FG x PO, TYPE FABRIC NOMINATED / STYLE NOMINATED) with the FG sub division from the Article Creation copy. Pages count distinct BODY_NO / FG_ART_NO / PO_NO (51 series) and sum PO_QTY of 51 POs; PRE-PO = buying-portal pre-PO number of rows with no 51 PO yet (count distinct, sum PO_QTY). Rebuilt with the report (11:00 + 16:00 IST). 01-Dec-2026 piyush; 02-Dec-2026 + PO_PRE_PO_NO.'
as
WITH sd AS (SELECT TRIM("article_number") A, MAX(UPPER(TRIM("sub_division"))) SUB_DIV FROM V2RETAIL.BRONZE.ARTICLE_CREATION_EXTRACTION_RESULTS_FLAT WHERE "approval_status" = 'APPROVED' GROUP BY 1)
SELECT r.NOM_TYPE, r.FAB_ART_NO, COALESCE(NULLIF(TRIM(r.FAB_WEAVE01), ''), 'BLANK') AS WEAVE01, r.FAB_DIV,
  r.FG_ART_NO, COALESCE(NULLIF(TRIM(r.FG_DIV), ''), IFF(r.FG_ART_NO IS NULL, 'NO FG YET', 'BLANK')) AS FG_DIV,
  COALESCE(NULLIF(sd.SUB_DIV, ''), IFF(r.FG_ART_NO IS NULL, 'NO FG YET', 'BLANK')) AS FG_SUB_DIV,
  r.BODY_NO, r.PO_NO, r.PO_QTY, TO_CHAR(r.LAST_REFRESHED, 'DD-Mon-YYYY HH24:MI') || ' IST' AS LAST_REFRESHED, r.ROW_NO, r.PO_PRE_PO_NO
FROM V2RETAIL.GOLD.PD_NOM_FAB_TO_PO r LEFT JOIN sd ON sd.A = r.FG_ART_NO;
