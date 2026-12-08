create or replace view V2RETAIL.PULSE.V_CEO_DW_STOCK
comment = 'CEO Cockpit: SAP stock by plant x SLoc x article from BRONZE.DAY_WISE_ST_VAR_STOCK (SRC ET_STOCK_DATA; KPI = SLoc), in the column names the cockpit procedure used for SILVER.V_ET_STOCK_ENRICHED. User choice 2026-11-12.'
as select DT as STOCK_DATE, ST_CD, KPI as SLOC, ltrim(ARTICLE_NUMBER::varchar, '0') as MATNR, SEG, MAJ_CAT, STOCK_Q as STK_QTY, STOCK_V as STK_VAL
   from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK where SRC = 'ET_STOCK_DATA';
