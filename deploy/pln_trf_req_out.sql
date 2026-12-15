-- V2Pulse B&M PR vs PO report > PURCHASE button (12-Dec-2026, user: "in purchase trf in out i want, i give already command in
-- dfs"): DFS's transfer-in requirement vs transfer-out, month x RDC x maj-cat x season (AKS_GOLD.VW_MTF_TRF_REQ_VS_OUT_LIVE,
-- DFS script 624), with SEG / DIV / SUB_DIV from the product master (as PULSE.V_PLN_PP) so it drills like the other planning
-- reports. Quantities are already pieces in the DFS view - no x 1000. Read by pulse/modules/mis_pln_explorers.py report
-- "pln-trf-req-out". LEFT JOIN: a maj-cat missing from the product master keeps its row (blank SEG / DIV / SUB_DIV).
CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_PLN_TRF_REQ_OUT
  COMMENT = 'V2Pulse Planning: DFS TRF IN REQ vs TRF OUT (AKS_GOLD.VW_MTF_TRF_REQ_VS_OUT_LIVE) + SEG / DIV / SUB_DIV, month x RDC x maj-cat x season, pieces'
AS
WITH pm AS (SELECT MAJ_CAT AS K, SEG, DIV, SUB_DIV FROM V2RETAIL.AKS_SILVER.SLV_DIM_PRODUCT
             QUALIFY ROW_NUMBER() OVER (PARTITION BY MAJ_CAT ORDER BY 1) = 1)
SELECT t.MONTH_ID, t.MONTH_YEAR, t.RDC_CD, t.RDC_NM, pm.SEG, pm.DIV, pm.SUB_DIV, t.MAJ_CAT, t.SSN, t.STORES,
       t.TRF_IN_REQ_Q, t.CM_TRF_OUT_Q, t.REQ_VS_OUT_DIFF
  FROM V2RETAIL.AKS_GOLD.VW_MTF_TRF_REQ_VS_OUT_LIVE t
  LEFT JOIN pm ON pm.K = t.MAJ_CAT;
GRANT OWNERSHIP ON VIEW V2RETAIL.PULSE.V_PLN_TRF_REQ_OUT TO ROLE DATA_PLATFORM_ADMIN COPY CURRENT GRANTS;
GRANT SELECT ON VIEW V2RETAIL.PULSE.V_PLN_TRF_REQ_OUT TO ROLE PULSE_SVC_ROLE;
