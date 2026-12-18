-- V2Pulse B&M PR vs PO vs GRC vs OTB · MAJ-CAT (DEL MONTH), PR-PO button (15-Dec-2026, user: "DC SHORT HERE CALCULATE BY
-- DC-MBQ - DC-OP-STK FROM PURCHASE PLAN DATA"): the source view's DC-SHORT-QTY is always 0, so the report's DC-SHORT-QTY is now
-- the approved DFS purchase plan's DC MBQ minus its DC opening stock, per maj-cat and month (all RDCs and seasons added up):
--   DC_SHORT_QTY = SUM(BGT_DC_CL_MBQ) - SUM(BGT_DC_OP_STK_Q) from PULSE.V_PLN_PP_MY (pieces - the plan PULSE.V_PP_MONTH_LIVE shows
--   in thousands), month = DEL_MONTH. Negative = the DC opens above its MBQ (no short).
-- A maj-cat x month on two report rows (the same maj-cat under two SEG / DIV / SUB DIV - 24 of 6,732 rows) gets the plan on its
-- first row only, so totals count it once. DC_MBQ_Q / DC_OP_STK_Q are kept beside it; the source's own value stays as
-- DC_SHORT_QTY_SRC. Plan months with no report row (before this month, or maj-cats the report does not carry) are not shown.
-- Undo: the V_PLN_VAR_PO_PR_PO_MJ statement of deploy/pln_var_po_pr_po_mj.sql (SELECT * FROM PULSE.PLN_VAR_PO_PR_PO_MJ).
CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_PLN_VAR_PO_PR_PO_MJ COPY GRANTS
  COMMENT = 'V2Pulse B&M PO RAISING: PR vs PO vs GRC vs OTB maj-cat report rows (PULSE.PLN_VAR_PO_PR_PO_MJ, refreshed every 30 min from SILVER.VW_VAR_PO_PR_PO_MJ_RPT_V); DC_SHORT_QTY = purchase plan DC CL MBQ - DC OP STK (PULSE.V_PLN_PP_MY)'
AS
WITH pp AS (
  SELECT MAJ_CAT, TO_CHAR(MONTH_DATE, 'YYYY-MM') AS DEL_MONTH,
         SUM(BGT_DC_CL_MBQ) AS DC_MBQ_Q, SUM(BGT_DC_OP_STK_Q) AS DC_OP_STK_Q
    FROM V2RETAIL.PULSE.V_PLN_PP_MY
   GROUP BY 1, 2
), t AS (
  SELECT r.*, ROW_NUMBER() OVER (PARTITION BY r.MAJ_CAT, r.DEL_MONTH ORDER BY r.SEG, r.DIV, r.SUB_DIV) AS PP_RN
    FROM V2RETAIL.PULSE.PLN_VAR_PO_PR_PO_MJ r
)
SELECT t.* EXCLUDE (DC_SHORT_QTY, PP_RN),
       IFF(t.PP_RN = 1, p.DC_MBQ_Q - p.DC_OP_STK_Q, NULL)::NUMBER(38, 2) AS DC_SHORT_QTY,
       IFF(t.PP_RN = 1, p.DC_MBQ_Q, NULL)::NUMBER(38, 2) AS DC_MBQ_Q,
       IFF(t.PP_RN = 1, p.DC_OP_STK_Q, NULL)::NUMBER(38, 2) AS DC_OP_STK_Q,
       t.DC_SHORT_QTY AS DC_SHORT_QTY_SRC
  FROM t
  LEFT JOIN pp p ON p.MAJ_CAT = t.MAJ_CAT AND p.DEL_MONTH = t.DEL_MONTH;
GRANT SELECT ON VIEW V2RETAIL.PULSE.V_PLN_VAR_PO_PR_PO_MJ TO ROLE PULSE_SVC_ROLE;
