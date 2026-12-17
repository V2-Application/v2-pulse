CREATE OR REPLACE VIEW V2RETAIL.GOLD.V_RDC_BIN_ART_MVMT COPY GRANTS
COMMENT = 'RDC bin x article movement report (DH24/E01 FRK, DW01/E03 KOL). CL = latest BRONZE.LQUA_SNAPSHOT, OP = previous snapshot, TD IN/OUT = LTAP confirmed on CL date, VAL = qty x MBEW.VERPR, PICK PEND = ZWM_PICKING_PEN_PRD_RFC for CL date. Same logic as build_bin_art_report.py'
AS
SELECT * FROM (
WITH p AS (
    SELECT MAX(SNAP_DATE) AS cl_d
    FROM   V2RETAIL.BRONZE.LQUA_SNAPSHOT
    WHERE  WERKS = 'DH24' AND LGTYP = 'E01'
), p2 AS (
    SELECT cl_d,
           (SELECT MAX(SNAP_DATE) FROM V2RETAIL.BRONZE.LQUA_SNAPSHOT
             WHERE WERKS = 'DH24' AND LGTYP = 'E01' AND SNAP_DATE < p.cl_d) AS op_d,
           TO_CHAR(cl_d, 'YYYYMMDD')                    AS cl_s,
           TO_CHAR(DATEADD(day, -400, cl_d), 'YYYYMMDD') AS hist_s
    FROM p
), snap AS (
    SELECT s.SNAP_DATE, s.LGPLA, LTRIM(s.MATNR, '0') AS ART, s.LGORT,
           TRY_TO_NUMBER(s.GESME, 18, 3) AS QTY, s.WDATU
    FROM   V2RETAIL.BRONZE.LQUA_SNAPSHOT s, p2
    WHERE  s.WERKS = 'DH24' AND s.LGTYP = 'E01'
      AND  s.LGPLA IN (SELECT LGPLA FROM V2RETAIL.BRONZE.LAGP WHERE LGNUM = 'V2R' AND LGTYP = 'E01'
                        AND COALESCE(KOBER, '') NOT IN ('BLK', 'BLF'))   -- skip bulk (BLK) / MSA floor (BLF) bins
      AND  s.SNAP_DATE IN (p2.cl_d, p2.op_d)
    QUALIFY s.SRC_RUN_ID = MAX(s.SRC_RUN_ID) OVER (PARTITION BY s.SNAP_DATE)
), cl AS (
    SELECT s.LGPLA, s.ART, MAX(s.LGORT) AS LGORT, SUM(s.QTY) AS QTY, MAX(s.WDATU) AS WDATU
    FROM snap s, p2 WHERE s.SNAP_DATE = p2.cl_d GROUP BY 1, 2
), op AS (
    SELECT s.LGPLA, s.ART, MAX(s.LGORT) AS LGORT, SUM(s.QTY) AS QTY
    FROM snap s, p2 WHERE s.SNAP_DATE = p2.op_d GROUP BY 1, 2
), mv AS (
    SELECT LGPLA, ART,
           SUM(td_in) AS TD_IN, SUM(td_out) AS TD_OUT, MAX(qd) AS LAST_MOV
    FROM (
        SELECT t.NLPLA AS LGPLA, LTRIM(t.MATNR, '0') AS ART, t.QDATU AS qd,
               IFF(t.QDATU = p2.cl_s, TRY_TO_NUMBER(t.NSOLM, 18, 3), 0) AS td_in, 0 AS td_out
        FROM V2RETAIL.BRONZE.LTAP t, p2
        WHERE t.LGNUM = 'V2R' AND t.NLTYP = 'E01' AND t.QDATU BETWEEN p2.hist_s AND p2.cl_s
        UNION ALL
        SELECT t.VLPLA, LTRIM(t.MATNR, '0'), t.QDATU,
               0, IFF(t.QDATU = p2.cl_s, TRY_TO_NUMBER(t.VSOLM, 18, 3), 0)
        FROM V2RETAIL.BRONZE.LTAP t, p2
        WHERE t.LGNUM = 'V2R' AND t.VLTYP = 'E01' AND t.QDATU BETWEEN p2.hist_s AND p2.cl_s
    ) GROUP BY 1, 2
), pend_d AS (   -- picking-pending RFC load for the CL date (or the latest one before it)
    SELECT MAX(r.PUR_DATE) AS pd
    FROM   V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC r, p2
    WHERE  r.PLANT = 'DH24' AND r.PUR_DATE <= p2.cl_d
), pend AS (   -- DO qty not yet scanned, per source bin x article (this storage type's bins only)
    SELECT r.SOURCE_BIN AS LGPLA, LTRIM(r.MATERIAL, '0') AS ART, SUM(r.PEN_QTY) AS PEND_QTY
    FROM   V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC r, pend_d
    WHERE  r.PLANT = 'DH24' AND r.PUR_DATE = pend_d.pd
      AND  r.SOURCE_BIN IN (SELECT LGPLA FROM V2RETAIL.BRONZE.LAGP WHERE LGNUM = 'V2R' AND LGTYP = 'E01')
    GROUP BY 1, 2
    HAVING SUM(r.PEN_QTY) <> 0
), keys AS (   -- every bin x article with closing stock, opening stock, movement on the CL date or picking pending
    SELECT LGPLA, ART FROM cl
    UNION SELECT LGPLA, ART FROM op
    UNION SELECT LGPLA, ART FROM mv WHERE TD_IN <> 0 OR TD_OUT <> 0
    UNION SELECT LGPLA, ART FROM pend
), bin_tot AS (
    SELECT LGPLA, SUM(QTY) AS BIN_QTY FROM cl GROUP BY 1
), art_tot AS (
    SELECT ART, SUM(QTY) AS ART_QTY FROM cl GROUP BY 1
), lagp AS (
    SELECT LGPLA, MAX(LPTYP) AS LPTYP
    FROM V2RETAIL.BRONZE.LAGP WHERE LGNUM = 'V2R' AND LGTYP = 'E01'
      AND COALESCE(KOBER, '') NOT IN ('BLK', 'BLF') GROUP BY 1
), crate AS (
    SELECT LGPLA, CRATE
    FROM   V2RETAIL.BRONZE.ZWM_CRATE
    WHERE  LGNUM = 'V2R' AND LGTYP = 'E01'
    QUALIFY ROW_NUMBER() OVER (PARTITION BY LGPLA ORDER BY EXTRACT_DATE DESC, ERDAT DESC, CRATE DESC) = 1
), price AS (
    SELECT MATNR AS ART, TRY_TO_NUMBER(VERPR, 18, 3) / NULLIF(TRY_TO_NUMBER(PEINH), 0) AS MAP
    FROM   V2RETAIL.BRONZE.MBEW
    WHERE  BWKEY = 'DH24' AND COALESCE(BWTAR, '') = ''
    QUALIFY ROW_NUMBER() OVER (PARTITION BY MATNR ORDER BY TIMESTAMP DESC) = 1
), art AS (
    SELECT VAR_ARTICLE_TXT AS ART, SEG, DIV, SUB_DIV, MAJ_CAT, SSN, MC_CODE, MC_DESC,
           GEN_ART_NUMBER_TXT AS GEN_ART, GEN_ART_DESC, ARTICLE_DESC, MRP, SIZE_1, COLOR,
           M_MACRO_MVGR, M_MAIN_MVGR, M_FAB
    FROM V2RETAIL.SILVER.V_VAR_ARTICLE_MASTER
    QUALIFY ROW_NUMBER() OVER (PARTITION BY VAR_ARTICLE_TXT ORDER BY MODIFY_DATE DESC NULLS LAST) = 1
), base AS (
    SELECT k.LGPLA, k.ART,
           COALESCE(cl.LGORT, op.LGORT, '0001') AS LGORT,
           COALESCE(op.QTY, 0) AS OP_QTY,
           COALESCE(cl.QTY, 0) AS CL_QTY,
           COALESCE(mv.TD_IN, 0) AS TD_IN,
           COALESCE(mv.TD_OUT, 0) AS TD_OUT,
           NULLIF(GREATEST(COALESCE(mv.LAST_MOV, '00000000'), COALESCE(cl.WDATU, '00000000')), '00000000') AS LAST_MOV,
           COALESCE(pd.PEND_QTY, 0) AS PEND_QTY
    FROM keys k
    LEFT JOIN cl  ON cl.LGPLA = k.LGPLA AND cl.ART = k.ART
    LEFT JOIN op  ON op.LGPLA = k.LGPLA AND op.ART = k.ART
    LEFT JOIN mv  ON mv.LGPLA = k.LGPLA AND mv.ART = k.ART
    LEFT JOIN pend pd ON pd.LGPLA = k.LGPLA AND pd.ART = k.ART
)
SELECT
    'DH24'                                                                 AS RDC_CD,
    'FRK-RDC'                                                              AS NAME1,
    b.LGORT                                                                AS LGORT,
    IFF(b.LGPLA RLIKE '^[A-Z][0-9]-[0-9]{4}-.*', SUBSTR(b.LGPLA, 2, 1), '') AS FLR,
    IFF(b.LGPLA RLIKE '^[A-Z][0-9]-[0-9]{4}-.*', LEFT(b.LGPLA, 1), '')      AS SEC,
    IFF(b.LGPLA RLIKE '^[A-Z][0-9]-[0-9]{4}-.*', SUBSTR(b.LGPLA, 4, 2), '') AS ROW_NO,
    IFF(b.LGPLA RLIKE '^[A-Z][0-9]-[0-9]{4}-.*', SUBSTR(b.LGPLA, 6, 2), '') AS GND,
    'E01'                                                                  AS LGTYP,
    b.LGPLA                                                                AS SOURCE_BIN,
    IFF(COALESCE(bt.BIN_QTY, 0) > 0, 'FULL', 'EMPTY')                      AS STATUS_FE,
    COALESCE(c.CRATE, '')                                                  AS CRATE,
    COALESCE(l.LPTYP, '')                                                  AS STATUS_GF,
    a.SEG, a.DIV, a.SUB_DIV, a.MAJ_CAT, a.SSN,
    TRY_TO_NUMBER(a.MC_CODE)                                               AS MC_CODE,
    a.MC_DESC,
    TRY_TO_NUMBER(a.GEN_ART)                                               AS GEN_ART_NUMBER,
    a.GEN_ART_DESC,
    TRY_TO_NUMBER(b.ART)                                                   AS VAR_ART,
    a.ARTICLE_DESC,
    a.MRP,
    a.SIZE_1                                                               AS SZ,
    a.COLOR                                                                AS CLR,
    a.M_MACRO_MVGR                                                         AS MACRO_MVGR,
    a.M_MAIN_MVGR                                                          AS MAIN_MVGR,
    a.M_FAB                                                                AS M_FAB_1,
    TRY_TO_DATE(b.LAST_MOV, 'YYYYMMDD')                                    AS LAST_MOV,
    DATEDIFF(day, TRY_TO_DATE(b.LAST_MOV, 'YYYYMMDD'), DATEADD(day, 1, p2.cl_d)) AS BIN_LAST_AGING,
    b.OP_QTY                                                               AS DAY_OP_STK_QTY,
    ROUND(b.OP_QTY * pr.MAP, 2)                                            AS DAY_OP_STK_VAL,
    b.CL_QTY                                                               AS DAY_CL_STK_QTY,
    ROUND(b.CL_QTY * pr.MAP, 2)                                            AS DAY_CL_STK_VAL,
    b.PEND_QTY                                                             AS PEN_QTY,
    b.CL_QTY + b.PEND_QTY                                                  AS TTL_QTY,
    b.TD_IN                                                                AS TD_IN_Q,
    b.TD_OUT                                                               AS TD_OUT_Q,
    COALESCE(bt.BIN_QTY, 0)                                                AS BIN_DAY_CL_STK_QTY,
    at.ART_QTY                                                             AS ART_QTY,
    p2.cl_d                                                                AS CL_DATE
FROM base b
CROSS JOIN p2
LEFT JOIN bin_tot bt ON bt.LGPLA = b.LGPLA
LEFT JOIN art_tot at ON at.ART = b.ART
JOIN      lagp  l  ON l.LGPLA = b.LGPLA   -- bin must be in the storage type bin master (E01 / E03)
LEFT JOIN crate c  ON c.LGPLA = b.LGPLA
LEFT JOIN price pr ON pr.ART = b.ART
LEFT JOIN art   a  ON a.ART = b.ART
)
UNION ALL
SELECT * FROM (
WITH p AS (
    SELECT MAX(SNAP_DATE) AS cl_d
    FROM   V2RETAIL.BRONZE.LQUA_SNAPSHOT
    WHERE  WERKS = 'DW01' AND LGTYP = 'E03'
), p2 AS (
    SELECT cl_d,
           (SELECT MAX(SNAP_DATE) FROM V2RETAIL.BRONZE.LQUA_SNAPSHOT
             WHERE WERKS = 'DW01' AND LGTYP = 'E03' AND SNAP_DATE < p.cl_d) AS op_d,
           TO_CHAR(cl_d, 'YYYYMMDD')                    AS cl_s,
           TO_CHAR(DATEADD(day, -400, cl_d), 'YYYYMMDD') AS hist_s
    FROM p
), snap AS (
    SELECT s.SNAP_DATE, s.LGPLA, LTRIM(s.MATNR, '0') AS ART, s.LGORT,
           TRY_TO_NUMBER(s.GESME, 18, 3) AS QTY, s.WDATU
    FROM   V2RETAIL.BRONZE.LQUA_SNAPSHOT s, p2
    WHERE  s.WERKS = 'DW01' AND s.LGTYP = 'E03'
      AND  s.LGPLA IN (SELECT LGPLA FROM V2RETAIL.BRONZE.LAGP WHERE LGNUM = 'V2R' AND LGTYP = 'E03'
                        AND COALESCE(KOBER, '') NOT IN ('BLK', 'BLF'))   -- skip bulk (BLK) / MSA floor (BLF) bins
      AND  s.SNAP_DATE IN (p2.cl_d, p2.op_d)
    QUALIFY s.SRC_RUN_ID = MAX(s.SRC_RUN_ID) OVER (PARTITION BY s.SNAP_DATE)
), cl AS (
    SELECT s.LGPLA, s.ART, MAX(s.LGORT) AS LGORT, SUM(s.QTY) AS QTY, MAX(s.WDATU) AS WDATU
    FROM snap s, p2 WHERE s.SNAP_DATE = p2.cl_d GROUP BY 1, 2
), op AS (
    SELECT s.LGPLA, s.ART, MAX(s.LGORT) AS LGORT, SUM(s.QTY) AS QTY
    FROM snap s, p2 WHERE s.SNAP_DATE = p2.op_d GROUP BY 1, 2
), mv AS (
    SELECT LGPLA, ART,
           SUM(td_in) AS TD_IN, SUM(td_out) AS TD_OUT, MAX(qd) AS LAST_MOV
    FROM (
        SELECT t.NLPLA AS LGPLA, LTRIM(t.MATNR, '0') AS ART, t.QDATU AS qd,
               IFF(t.QDATU = p2.cl_s, TRY_TO_NUMBER(t.NSOLM, 18, 3), 0) AS td_in, 0 AS td_out
        FROM V2RETAIL.BRONZE.LTAP t, p2
        WHERE t.LGNUM = 'V2R' AND t.NLTYP = 'E03' AND t.QDATU BETWEEN p2.hist_s AND p2.cl_s
        UNION ALL
        SELECT t.VLPLA, LTRIM(t.MATNR, '0'), t.QDATU,
               0, IFF(t.QDATU = p2.cl_s, TRY_TO_NUMBER(t.VSOLM, 18, 3), 0)
        FROM V2RETAIL.BRONZE.LTAP t, p2
        WHERE t.LGNUM = 'V2R' AND t.VLTYP = 'E03' AND t.QDATU BETWEEN p2.hist_s AND p2.cl_s
    ) GROUP BY 1, 2
), pend_d AS (   -- picking-pending RFC load for the CL date (or the latest one before it)
    SELECT MAX(r.PUR_DATE) AS pd
    FROM   V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC r, p2
    WHERE  r.PLANT = 'DW01' AND r.PUR_DATE <= p2.cl_d
), pend AS (   -- DO qty not yet scanned, per source bin x article (this storage type's bins only)
    SELECT r.SOURCE_BIN AS LGPLA, LTRIM(r.MATERIAL, '0') AS ART, SUM(r.PEN_QTY) AS PEND_QTY
    FROM   V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC r, pend_d
    WHERE  r.PLANT = 'DW01' AND r.PUR_DATE = pend_d.pd
      AND  r.SOURCE_BIN IN (SELECT LGPLA FROM V2RETAIL.BRONZE.LAGP WHERE LGNUM = 'V2R' AND LGTYP = 'E03')
    GROUP BY 1, 2
    HAVING SUM(r.PEN_QTY) <> 0
), keys AS (   -- every bin x article with closing stock, opening stock, movement on the CL date or picking pending
    SELECT LGPLA, ART FROM cl
    UNION SELECT LGPLA, ART FROM op
    UNION SELECT LGPLA, ART FROM mv WHERE TD_IN <> 0 OR TD_OUT <> 0
    UNION SELECT LGPLA, ART FROM pend
), bin_tot AS (
    SELECT LGPLA, SUM(QTY) AS BIN_QTY FROM cl GROUP BY 1
), art_tot AS (
    SELECT ART, SUM(QTY) AS ART_QTY FROM cl GROUP BY 1
), lagp AS (
    SELECT LGPLA, MAX(LPTYP) AS LPTYP
    FROM V2RETAIL.BRONZE.LAGP WHERE LGNUM = 'V2R' AND LGTYP = 'E03'
      AND COALESCE(KOBER, '') NOT IN ('BLK', 'BLF') GROUP BY 1
), crate AS (
    SELECT LGPLA, CRATE
    FROM   V2RETAIL.BRONZE.ZWM_CRATE
    WHERE  LGNUM = 'V2R' AND LGTYP = 'E03'
    QUALIFY ROW_NUMBER() OVER (PARTITION BY LGPLA ORDER BY EXTRACT_DATE DESC, ERDAT DESC, CRATE DESC) = 1
), price AS (
    SELECT MATNR AS ART, TRY_TO_NUMBER(VERPR, 18, 3) / NULLIF(TRY_TO_NUMBER(PEINH), 0) AS MAP
    FROM   V2RETAIL.BRONZE.MBEW
    WHERE  BWKEY = 'DW01' AND COALESCE(BWTAR, '') = ''
    QUALIFY ROW_NUMBER() OVER (PARTITION BY MATNR ORDER BY TIMESTAMP DESC) = 1
), art AS (
    SELECT VAR_ARTICLE_TXT AS ART, SEG, DIV, SUB_DIV, MAJ_CAT, SSN, MC_CODE, MC_DESC,
           GEN_ART_NUMBER_TXT AS GEN_ART, GEN_ART_DESC, ARTICLE_DESC, MRP, SIZE_1, COLOR,
           M_MACRO_MVGR, M_MAIN_MVGR, M_FAB
    FROM V2RETAIL.SILVER.V_VAR_ARTICLE_MASTER
    QUALIFY ROW_NUMBER() OVER (PARTITION BY VAR_ARTICLE_TXT ORDER BY MODIFY_DATE DESC NULLS LAST) = 1
), base AS (
    SELECT k.LGPLA, k.ART,
           COALESCE(cl.LGORT, op.LGORT, '0001') AS LGORT,
           COALESCE(op.QTY, 0) AS OP_QTY,
           COALESCE(cl.QTY, 0) AS CL_QTY,
           COALESCE(mv.TD_IN, 0) AS TD_IN,
           COALESCE(mv.TD_OUT, 0) AS TD_OUT,
           NULLIF(GREATEST(COALESCE(mv.LAST_MOV, '00000000'), COALESCE(cl.WDATU, '00000000')), '00000000') AS LAST_MOV,
           COALESCE(pd.PEND_QTY, 0) AS PEND_QTY
    FROM keys k
    LEFT JOIN cl  ON cl.LGPLA = k.LGPLA AND cl.ART = k.ART
    LEFT JOIN op  ON op.LGPLA = k.LGPLA AND op.ART = k.ART
    LEFT JOIN mv  ON mv.LGPLA = k.LGPLA AND mv.ART = k.ART
    LEFT JOIN pend pd ON pd.LGPLA = k.LGPLA AND pd.ART = k.ART
)
SELECT
    'DW01'                                                                 AS RDC_CD,
    'KOL-RDC'                                                              AS NAME1,
    b.LGORT                                                                AS LGORT,
    IFF(b.LGPLA RLIKE '^[A-Z][0-9]-[0-9]{4}-.*', SUBSTR(b.LGPLA, 2, 1), '') AS FLR,
    IFF(b.LGPLA RLIKE '^[A-Z][0-9]-[0-9]{4}-.*', LEFT(b.LGPLA, 1), '')      AS SEC,
    IFF(b.LGPLA RLIKE '^[A-Z][0-9]-[0-9]{4}-.*', SUBSTR(b.LGPLA, 4, 2), '') AS ROW_NO,
    IFF(b.LGPLA RLIKE '^[A-Z][0-9]-[0-9]{4}-.*', SUBSTR(b.LGPLA, 6, 2), '') AS GND,
    'E03'                                                                  AS LGTYP,
    b.LGPLA                                                                AS SOURCE_BIN,
    IFF(COALESCE(bt.BIN_QTY, 0) > 0, 'FULL', 'EMPTY')                      AS STATUS_FE,
    COALESCE(c.CRATE, '')                                                  AS CRATE,
    COALESCE(l.LPTYP, '')                                                  AS STATUS_GF,
    a.SEG, a.DIV, a.SUB_DIV, a.MAJ_CAT, a.SSN,
    TRY_TO_NUMBER(a.MC_CODE)                                               AS MC_CODE,
    a.MC_DESC,
    TRY_TO_NUMBER(a.GEN_ART)                                               AS GEN_ART_NUMBER,
    a.GEN_ART_DESC,
    TRY_TO_NUMBER(b.ART)                                                   AS VAR_ART,
    a.ARTICLE_DESC,
    a.MRP,
    a.SIZE_1                                                               AS SZ,
    a.COLOR                                                                AS CLR,
    a.M_MACRO_MVGR                                                         AS MACRO_MVGR,
    a.M_MAIN_MVGR                                                          AS MAIN_MVGR,
    a.M_FAB                                                                AS M_FAB_1,
    TRY_TO_DATE(b.LAST_MOV, 'YYYYMMDD')                                    AS LAST_MOV,
    DATEDIFF(day, TRY_TO_DATE(b.LAST_MOV, 'YYYYMMDD'), DATEADD(day, 1, p2.cl_d)) AS BIN_LAST_AGING,
    b.OP_QTY                                                               AS DAY_OP_STK_QTY,
    ROUND(b.OP_QTY * pr.MAP, 2)                                            AS DAY_OP_STK_VAL,
    b.CL_QTY                                                               AS DAY_CL_STK_QTY,
    ROUND(b.CL_QTY * pr.MAP, 2)                                            AS DAY_CL_STK_VAL,
    b.PEND_QTY                                                             AS PEN_QTY,
    b.CL_QTY + b.PEND_QTY                                                  AS TTL_QTY,
    b.TD_IN                                                                AS TD_IN_Q,
    b.TD_OUT                                                               AS TD_OUT_Q,
    COALESCE(bt.BIN_QTY, 0)                                                AS BIN_DAY_CL_STK_QTY,
    at.ART_QTY                                                             AS ART_QTY,
    p2.cl_d                                                                AS CL_DATE
FROM base b
CROSS JOIN p2
LEFT JOIN bin_tot bt ON bt.LGPLA = b.LGPLA
LEFT JOIN art_tot at ON at.ART = b.ART
JOIN      lagp  l  ON l.LGPLA = b.LGPLA   -- bin must be in the storage type bin master (E01 / E03)
LEFT JOIN crate c  ON c.LGPLA = b.LGPLA
LEFT JOIN price pr ON pr.ART = b.ART
LEFT JOIN art   a  ON a.ART = b.ART
);
