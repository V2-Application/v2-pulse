-- V2Pulse Planning > SALE PLAN (27-Nov-2026, user: "rng seg remove ... in vw bgt cl st-stk from trf in, not op ... update in v2 pulse,
-- remove rng seg and add bgt cl st stk"): pass-through of AKS_GOLD.VW_GRID_MAJ_SALE_DISP_STK_LIVE (sale-plan db-scripts/592:
-- store x maj-cat x month grid sale + disp + TRF-IN BGT CL ST-STK in pieces), same columns. Read by report pln-grid-maj-stk-vw.
-- Replaces the RNG SEG pass-through V_PLN_GRID_RNG_SEG_VW (dropped below). Safe to re-run (run as ACCOUNTADMIN).
CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_PLN_GRID_MAJ_STK_VW
  COMMENT = 'V2Pulse Planning: AKS_GOLD.VW_GRID_MAJ_SALE_DISP_STK_LIVE as is (grid sale + disp + TRF-IN BGT CL ST-STK, store x maj-cat x month)'
AS
SELECT FY, MONTH_YEAR, MONTH_DATE, ST_CD, ST_NM, STATE, RDC_CD, DIV, SUB_DIV, MAJ_CAT,
       BGT_SALE_Q, BGT_SALE_V, BGT_DISP_Q, BGT_DISP_V, BGT_CL_ST_STK_Q, BGT_CL_STK_V
  FROM V2RETAIL.AKS_GOLD.VW_GRID_MAJ_SALE_DISP_STK_LIVE;
GRANT OWNERSHIP ON VIEW V2RETAIL.PULSE.V_PLN_GRID_MAJ_STK_VW TO ROLE DATA_PLATFORM_ADMIN COPY CURRENT GRANTS;
GRANT SELECT ON VIEW V2RETAIL.PULSE.V_PLN_GRID_MAJ_STK_VW TO ROLE PULSE_SVC_ROLE;
DROP VIEW IF EXISTS V2RETAIL.PULSE.V_PLN_GRID_RNG_SEG_VW;
