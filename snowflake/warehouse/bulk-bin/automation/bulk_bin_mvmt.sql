-- RDC bulk-bin movement report (DH24 + DW01), bin x HU x article.
-- Bulk bins = every LAGP bin (LGNUM V2R, any storage type) with KOBER (picking area) BLK = BULK BIN / BLF = MSA FLOOR BINS.
-- Two kinds of content:
--   WM stock : LQUA_SNAPSHOT quants (CL = latest snapshot, OP = previous), TD/MTD IN/OUT from LTAP, pick pending RFC.
--   HU stock : bin -> pallet (ZCLA_PALETTE) -> HU (ZCLA_HU; external labels resolved via @@EXTMAP@@ from SAP ZWM_EXREF)
--              -> articles (VEKP/VEPO). status from LIKP / ZWM_HU_PGI / EKBE / ZWM_PRD_HUB / SAP ZWM_VIA_HUB (@@VIAHUB@@).
--              Every HU ever tagged to such a pallet is listed with its CURRENT status (RDC-IN PALLET / LOADED / INT /
--              HUB-PRD / STORE RECEIVED ...); only RDC-IN PALLET HUs count as bin closing stock, HU QTY shows all.
--   Pallet   : pallets mapped to a bulk bin with no HU left on them -> one row, HU/article blank.
-- Plant: E01/CLA -> DH24, E03/CL3/GE3 -> DW01 by default; HU rows take the pallet's plant.
WITH p AS (
    SELECT MAX(SNAP_DATE) AS cl_d FROM V2RETAIL.BRONZE.LQUA_SNAPSHOT
    WHERE  WERKS IN ('DH24', 'DW01') AND LGTYP IN ('E01', 'E03')
), p2 AS (
    SELECT cl_d,
           (SELECT MAX(SNAP_DATE) FROM V2RETAIL.BRONZE.LQUA_SNAPSHOT
             WHERE WERKS IN ('DH24', 'DW01') AND LGTYP IN ('E01', 'E03') AND SNAP_DATE < p.cl_d) AS op_d,
           TO_CHAR(cl_d, 'YYYYMMDD')                         AS cl_s,
           TO_CHAR(DATE_TRUNC('month', cl_d), 'YYYYMMDD')    AS mtd_s,
           TO_CHAR(DATEADD(day, -400, cl_d), 'YYYYMMDD')     AS hist_s
    FROM p
), bins AS (
    SELECT LGTYP, LGPLA, MAX(KOBER) AS KOBER, MAX(LPTYP) AS LPTYP,
           IFF(LGTYP IN ('E01', 'CLA'), 'DH24', 'DW01') AS DEF_WERKS,
           CASE LGTYP WHEN 'CLA' THEN 1 WHEN 'CL3' THEN 2 WHEN 'GE3' THEN 3 WHEN 'E01' THEN 4 ELSE 5 END AS PRI
    FROM   V2RETAIL.BRONZE.LAGP
    WHERE  LGNUM = 'V2R' AND KOBER IN ('BLK', 'BLF')
    GROUP BY 1, 2
),
-- ---------------------------------------------------------------- WM stock
snap AS (
    SELECT s.SNAP_DATE, s.WERKS, s.LGTYP, s.LGPLA, LTRIM(s.MATNR, '0') AS ART, s.LGORT,
           TRY_TO_NUMBER(s.GESME, 18, 3) AS QTY, s.WDATU
    FROM   V2RETAIL.BRONZE.LQUA_SNAPSHOT s
    JOIN   bins b ON b.LGTYP = s.LGTYP AND b.LGPLA = s.LGPLA
    CROSS JOIN p2
    WHERE  s.WERKS IN ('DH24', 'DW01') AND s.SNAP_DATE IN (p2.cl_d, p2.op_d)
    QUALIFY s.SRC_RUN_ID = MAX(s.SRC_RUN_ID) OVER (PARTITION BY s.SNAP_DATE, s.WERKS)
), cl AS (
    SELECT s.WERKS, s.LGTYP, s.LGPLA, s.ART, MAX(s.LGORT) AS LGORT, SUM(s.QTY) AS QTY, MAX(s.WDATU) AS WDATU
    FROM snap s, p2 WHERE s.SNAP_DATE = p2.cl_d GROUP BY 1, 2, 3, 4
), op AS (
    SELECT s.WERKS, s.LGTYP, s.LGPLA, s.ART, MAX(s.LGORT) AS LGORT, SUM(s.QTY) AS QTY
    FROM snap s, p2 WHERE s.SNAP_DATE = p2.op_d GROUP BY 1, 2, 3, 4
), mv AS (
    SELECT LGTYP, LGPLA, ART,
           SUM(td_in) AS TD_IN, SUM(td_out) AS TD_OUT,
           SUM(mtd_in) AS MTD_IN, SUM(mtd_out) AS MTD_OUT, MAX(qd) AS LAST_MOV
    FROM (
        SELECT t.NLTYP AS LGTYP, t.NLPLA AS LGPLA, LTRIM(t.MATNR, '0') AS ART, t.QDATU AS qd,
               IFF(t.QDATU = p2.cl_s, TRY_TO_NUMBER(t.NSOLM, 18, 3), 0) AS td_in, 0 AS td_out,
               IFF(t.QDATU >= p2.mtd_s, TRY_TO_NUMBER(t.NSOLM, 18, 3), 0) AS mtd_in, 0 AS mtd_out
        FROM V2RETAIL.BRONZE.LTAP t
        JOIN bins b ON b.LGTYP = t.NLTYP AND b.LGPLA = t.NLPLA
        CROSS JOIN p2
        WHERE t.LGNUM = 'V2R' AND t.QDATU BETWEEN p2.hist_s AND p2.cl_s
        UNION ALL
        SELECT t.VLTYP, t.VLPLA, LTRIM(t.MATNR, '0'), t.QDATU,
               0, IFF(t.QDATU = p2.cl_s, TRY_TO_NUMBER(t.VSOLM, 18, 3), 0),
               0, IFF(t.QDATU >= p2.mtd_s, TRY_TO_NUMBER(t.VSOLM, 18, 3), 0)
        FROM V2RETAIL.BRONZE.LTAP t
        JOIN bins b ON b.LGTYP = t.VLTYP AND b.LGPLA = t.VLPLA
        CROSS JOIN p2
        WHERE t.LGNUM = 'V2R' AND t.QDATU BETWEEN p2.hist_s AND p2.cl_s
    ) GROUP BY 1, 2, 3
), pend_d AS (   -- picking-pending RFC load for the CL date (or the latest one before it), per plant
    SELECT r.PLANT, MAX(r.PUR_DATE) AS pd
    FROM   V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC r, p2
    WHERE  r.PLANT IN ('DH24', 'DW01') AND r.PUR_DATE <= p2.cl_d
    GROUP BY 1
), pend AS (     -- DO qty not yet scanned, per source bulk bin x article (bin type with WM stock for that plant)
    SELECT r.PLANT AS WERKS, b.LGTYP, r.SOURCE_BIN AS LGPLA, LTRIM(r.MATERIAL, '0') AS ART, SUM(r.PEN_QTY) AS PEND_QTY
    FROM   V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC r
    JOIN   pend_d d ON d.PLANT = r.PLANT AND d.pd = r.PUR_DATE
    JOIN   bins b ON b.LGPLA = r.SOURCE_BIN AND b.LGTYP = IFF(r.PLANT = 'DH24', 'E01', 'E03')
    GROUP BY 1, 2, 3, 4
    HAVING SUM(r.PEN_QTY) <> 0
), wm_keys AS (
    SELECT WERKS, LGTYP, LGPLA, ART FROM cl
    UNION SELECT WERKS, LGTYP, LGPLA, ART FROM op
    UNION SELECT IFF(LGTYP = 'E01', 'DH24', 'DW01'), LGTYP, LGPLA, ART FROM mv
          WHERE LGTYP IN ('E01', 'E03') AND (TD_IN <> 0 OR TD_OUT <> 0 OR MTD_IN <> 0 OR MTD_OUT <> 0)
    UNION SELECT WERKS, LGTYP, LGPLA, ART FROM pend
), wm AS (
    SELECT k.WERKS, k.LGTYP, k.LGPLA, CAST(NULL AS VARCHAR) AS HU, CAST(NULL AS VARCHAR) AS PALETTE,
           CAST(NULL AS VARCHAR) AS VHILM, k.ART,
           COALESCE(cl.LGORT, op.LGORT, '0001') AS LGORT,
           COALESCE(op.QTY, 0) AS OP_QTY, COALESCE(cl.QTY, 0) AS CL_QTY,
           COALESCE(mv.TD_IN, 0) AS TD_IN, COALESCE(mv.TD_OUT, 0) AS TD_OUT,
           COALESCE(mv.MTD_IN, 0) AS MTD_IN, COALESCE(mv.MTD_OUT, 0) AS MTD_OUT,
           NULLIF(GREATEST(COALESCE(mv.LAST_MOV, '00000000'), COALESCE(cl.WDATU, '00000000')), '00000000') AS LAST_MOV,
           COALESCE(pd.PEND_QTY, 0) AS PEND_QTY,
           CAST(NULL AS NUMBER(18, 3)) AS HU_QTY, CAST(NULL AS VARCHAR) AS HU_STATUS,
           CAST(NULL AS VARCHAR) AS STATUS_DATE, CAST(NULL AS VARCHAR) AS HU_DEST
    FROM wm_keys k
    LEFT JOIN cl  ON cl.WERKS = k.WERKS AND cl.LGTYP = k.LGTYP AND cl.LGPLA = k.LGPLA AND cl.ART = k.ART
    LEFT JOIN op  ON op.WERKS = k.WERKS AND op.LGTYP = k.LGTYP AND op.LGPLA = k.LGPLA AND op.ART = k.ART
    LEFT JOIN mv  ON mv.LGTYP = k.LGTYP AND mv.LGPLA = k.LGPLA AND mv.ART = k.ART
    LEFT JOIN pend pd ON pd.WERKS = k.WERKS AND pd.LGTYP = k.LGTYP AND pd.LGPLA = k.LGPLA AND pd.ART = k.ART
),
-- ---------------------------------------------------------------- HU stock on pallets
pal AS (         -- pallet location; when the bin name exists in several bulk storage types, prefer one of the pallet's plant
    SELECT z.PALETTE, z.SWERKS, b.LGTYP, b.LGPLA,
           COALESCE(NULLIF(NULLIF(z.AEDAT, '00000000'), ''), NULLIF(NULLIF(z.ERDAT, '00000000'), '')) AS PAL_DATE
    FROM   V2RETAIL.BRONZE.ZCLA_PALETTE z
    JOIN   bins b ON b.LGPLA = z.LGPLA
    WHERE  z.SWERKS IN ('DH24', 'DW01')
    QUALIFY ROW_NUMBER() OVER (PARTITION BY z.PALETTE
                               ORDER BY IFF(b.DEF_WERKS = z.SWERKS, 0, 1), b.PRI) = 1
), hu0 AS (      -- latest pallet assignment per HU label
    SELECT h.SAP_HU AS LABEL, h.PALETTE, NULLIF(NULLIF(h.PUT_DATE, '00000000'), '') AS PUT_DATE, h.ERDAT,
           NULLIF(h.HUB, '') AS FINAL_ST
    FROM   V2RETAIL.BRONZE.ZCLA_HU h
    WHERE  h.PALETTE IN (SELECT PALETTE FROM pal)
    QUALIFY ROW_NUMBER() OVER (PARTITION BY h.SAP_HU ORDER BY h.EXTRACT_DATE DESC, h.ERDAT DESC) = 1
), hu1 AS (      -- external box labels -> SAP HU
    SELECT COALESCE(x.SAP_HU, h.LABEL) AS EXIDV, h.PALETTE, COALESCE(h.PUT_DATE, h.ERDAT) AS PUT_DATE, h.FINAL_ST
    FROM   hu0 h LEFT JOIN @@EXTMAP@@ x ON x.EXT_HU = h.LABEL
    QUALIFY ROW_NUMBER() OVER (PARTITION BY COALESCE(x.SAP_HU, h.LABEL) ORDER BY COALESCE(h.PUT_DATE, h.ERDAT) DESC) = 1
), vk AS (
    SELECT EXIDV, VENUM, VPOBJKEY, VHILM
    FROM   V2RETAIL.BRONZE.VEKP
    WHERE  EXIDV IN (SELECT EXIDV FROM hu1)
    QUALIFY ROW_NUMBER() OVER (PARTITION BY EXIDV ORDER BY _LOADED_AT DESC) = 1
), loaded AS (   -- HU scanned onto a vehicle (ZWM_HU_PGI logs every leg: RDC->hub and hub->store)
    SELECT EXIDV, MIN(ERDAT) AS LOAD_DT
    FROM   V2RETAIL.BRONZE.ZWM_HU_PGI WHERE EXIDV IN (SELECT EXIDV FROM hu1) GROUP BY 1
), vh AS (       -- hub journey (SAP live ZWM_VIA_HUB, staged by the builder)
    SELECT EXIDV, MAX(NULLIF(DELIVERY, '')) AS DELIVERY, MAX(NULLIF(STORE_WERKS, '')) AS STORE_WERKS,
           MAX(NULLIF(STORE_VBELN, '')) AS STORE_VBELN
    FROM   @@VIAHUB@@ GROUP BY 1
), cand AS (     -- candidate RDC deliveries: VEKP's original, every loading delivery, the hub-journey delivery
    SELECT EXIDV, VPOBJKEY AS VBELN FROM vk
    UNION SELECT EXIDV, NULLIF(VBELN, '') FROM V2RETAIL.BRONZE.ZWM_HU_PGI WHERE EXIDV IN (SELECT EXIDV FROM hu1)
    UNION SELECT EXIDV, DELIVERY FROM vh
), lk AS (
    SELECT VBELN, MAX(WBSTK) AS WBSTK, MAX(WERKS) AS RCV, MAX(VSTEL) AS SND,
           MAX(NULLIF(NULLIF(WADAT_IST, '00000000'), '')) AS PGI_DT
    FROM   V2RETAIL.BRONZE.LIKP WHERE VBELN IN (SELECT VBELN FROM cand) GROUP BY 1
), dl AS (       -- first leg = delivery shipped from the RDC; prefer goods-issued, then latest
    SELECT c.EXIDV, lk.VBELN, lk.WBSTK, lk.RCV, lk.PGI_DT
    FROM   cand c JOIN lk ON lk.VBELN = c.VBELN
    WHERE  lk.SND IN ('DH24', 'DW01')
    QUALIFY ROW_NUMBER() OVER (PARTITION BY c.EXIDV ORDER BY IFF(lk.WBSTK = 'C', 0, 1), lk.PGI_DT DESC NULLS LAST, lk.VBELN DESC) = 1
), gr1 AS (      -- goods receipt at the receiving plant (hub or store) against the RDC delivery
    SELECT VBELN_ST AS VBELN, TO_CHAR(MIN(TRY_TO_DATE(LEFT(BUDAT, 10))), 'YYYYMMDD') AS GR_DT
    FROM   V2RETAIL.BRONZE.EKBE WHERE BEWTP = 'E' AND VBELN_ST IN (SELECT VBELN FROM dl) GROUP BY 1
), dl2 AS (
    SELECT VBELN, MAX(WBSTK) AS WBSTK, MAX(NULLIF(NULLIF(WADAT_IST, '00000000'), '')) AS PGI_DT
    FROM   V2RETAIL.BRONZE.LIKP WHERE VBELN IN (SELECT STORE_VBELN FROM vh) GROUP BY 1
), gr2 AS (
    SELECT VBELN_ST AS VBELN, TO_CHAR(MIN(TRY_TO_DATE(LEFT(BUDAT, 10))), 'YYYYMMDD') AS GR_DT
    FROM   V2RETAIL.BRONZE.EKBE WHERE BEWTP = 'E' AND VBELN_ST IN (SELECT STORE_VBELN FROM vh) GROUP BY 1
), prd AS (      -- HU sitting at the hub as Pack Ready for Dispatch (latest daily load)
    SELECT DISTINCT HU AS EXIDV FROM V2RETAIL.BRONZE.ZWM_PRD_HUB
    WHERE PUR_DATE = (SELECT MAX(PUR_DATE) FROM V2RETAIL.BRONZE.ZWM_PRD_HUB)
), hu_stat AS (
    SELECT h.EXIDV,
           CASE
             WHEN COALESCE(dl.WBSTK, '') <> 'C' AND ld.EXIDV IS NULL THEN 'RDC-IN PALLET'
             WHEN COALESCE(dl.WBSTK, '') <> 'C'                      THEN 'RDC-LOADED (PGI PENDING)'
             WHEN g1.VBELN IS NULL AND (sp.ST_TYP = 'DC') THEN 'INT (RDC TO RDC)'
             WHEN g1.VBELN IS NULL AND LEFT(dl.RCV, 1) = 'D' THEN 'INT (RDC TO HUB)'
             WHEN g1.VBELN IS NULL                           THEN 'INT (RDC TO STORE)'
             WHEN sp.ST_TYP = 'DC'                            THEN 'RDC RECEIVED'
             WHEN LEFT(dl.RCV, 1) <> 'D'                      THEN 'STORE RECEIVED'
             WHEN g2.VBELN IS NOT NULL                        THEN 'STORE RECEIVED'
             WHEN d2.WBSTK = 'C'                              THEN 'INT (HUB TO STORE)'
             WHEN vh.STORE_VBELN IS NOT NULL                  THEN 'HUB-PICKED FOR STORE'
             WHEN pr.EXIDV IS NOT NULL                        THEN 'HUB-PRD'
             ELSE 'HUB RECEIVED'
           END AS HU_STATUS,
           CASE
             WHEN COALESCE(dl.WBSTK, '') <> 'C' AND ld.EXIDV IS NULL THEN h.PUT_DATE
             WHEN COALESCE(dl.WBSTK, '') <> 'C'                      THEN ld.LOAD_DT
             WHEN g1.VBELN IS NULL                                   THEN dl.PGI_DT
             WHEN g2.VBELN IS NOT NULL                               THEN g2.GR_DT
             WHEN d2.WBSTK = 'C' AND LEFT(dl.RCV, 1) = 'D'           THEN d2.PGI_DT
             ELSE g1.GR_DT
           END AS STATUS_DATE,
           dl.RCV || IFF(LEFT(dl.RCV, 1) = 'D' AND COALESCE(vh.STORE_WERKS, h.FINAL_ST) IS NOT NULL
                         AND COALESCE(vh.STORE_WERKS, h.FINAL_ST) <> dl.RCV,
                         ' > ' || COALESCE(vh.STORE_WERKS, h.FINAL_ST), '') AS HU_DEST
    FROM   hu1 h
    JOIN   vk ON vk.EXIDV = h.EXIDV
    LEFT JOIN dl ON dl.EXIDV = h.EXIDV
    LEFT JOIN loaded ld ON ld.EXIDV = h.EXIDV
    LEFT JOIN gr1 g1 ON g1.VBELN = dl.VBELN
    LEFT JOIN vh ON vh.EXIDV = h.EXIDV
    LEFT JOIN dl2 d2 ON d2.VBELN = vh.STORE_VBELN
    LEFT JOIN gr2 g2 ON g2.VBELN = vh.STORE_VBELN
    LEFT JOIN prd pr ON pr.EXIDV = h.EXIDV
    LEFT JOIN V2RETAIL.GOLD.STORE_PLANT_MASTER sp ON sp.ST_CD = dl.RCV
), hu_items AS (
    SELECT vk.EXIDV, LTRIM(v.MATNR, '0') AS ART, SUM(TRY_TO_NUMBER(v.VEMNG::VARCHAR, 18, 3)) AS QTY
    FROM   vk JOIN V2RETAIL.BRONZE.VEPO v ON v.VENUM = vk.VENUM
    GROUP BY 1, 2
), hu AS (
    SELECT pal.SWERKS AS WERKS, pal.LGTYP, pal.LGPLA, LTRIM(h.EXIDV, '0') AS HU, h.PALETTE,
           vk.VHILM, i.ART, '0001' AS LGORT,
           0 AS OP_QTY,
           IFF(st.HU_STATUS = 'RDC-IN PALLET', COALESCE(i.QTY, 0), 0) AS CL_QTY,   -- only HUs still in the bin count as bin stock
           0 AS TD_IN, 0 AS TD_OUT, 0 AS MTD_IN, 0 AS MTD_OUT,
           h.PUT_DATE AS LAST_MOV, 0 AS PEND_QTY,
           COALESCE(i.QTY, 0) AS HU_QTY, st.HU_STATUS, st.STATUS_DATE, st.HU_DEST
    FROM   hu1 h
    JOIN   pal ON pal.PALETTE = h.PALETTE
    JOIN   vk ON vk.EXIDV = h.EXIDV        -- labels that are not a real SAP HU are dropped
    JOIN   hu_stat st ON st.EXIDV = h.EXIDV
    LEFT JOIN hu_items i ON i.EXIDV = h.EXIDV
), pal_only AS (  -- pallets mapped to a bulk bin with no HU still parked on them: bin + pallet, HU/article blank
    SELECT pal.SWERKS AS WERKS, pal.LGTYP, pal.LGPLA, NULL AS HU, pal.PALETTE, NULL AS VHILM, NULL AS ART, '0001' AS LGORT,
           0 AS OP_QTY, 0 AS CL_QTY, 0 AS TD_IN, 0 AS TD_OUT, 0 AS MTD_IN, 0 AS MTD_OUT, pal.PAL_DATE AS LAST_MOV, 0 AS PEND_QTY,
           NULL AS HU_QTY, NULL AS HU_STATUS, NULL AS STATUS_DATE, NULL AS HU_DEST
    FROM   pal
    WHERE  pal.PALETTE NOT IN (SELECT PALETTE FROM hu)
),
-- ---------------------------------------------------------------- combine
content AS (
    SELECT *, 'WM' AS SRC FROM wm
    UNION ALL
    SELECT *, 'HU' FROM hu
    UNION ALL
    SELECT *, 'PAL' FROM pal_only
), bin_plant AS (  -- bins without content: plant of the pallets parked there, else the storage-type default
    SELECT b.LGTYP, b.LGPLA, COALESCE(MODE(pal.SWERKS), MAX(b.DEF_WERKS)) AS WERKS
    FROM bins b LEFT JOIN pal ON pal.LGTYP = b.LGTYP AND pal.LGPLA = b.LGPLA
    GROUP BY 1, 2
), all_rows AS (
    SELECT * FROM content
    UNION ALL
    SELECT bp.WERKS, bp.LGTYP, bp.LGPLA, NULL, NULL, NULL, NULL, '0001', 0, 0, 0, 0, 0, 0, NULL, 0, NULL, NULL, NULL, NULL, 'WM'
    FROM bin_plant bp
    WHERE NOT EXISTS (SELECT 1 FROM content c WHERE c.LGTYP = bp.LGTYP AND c.LGPLA = bp.LGPLA)
), bin_tot AS (
    SELECT WERKS, LGTYP, LGPLA, SUM(CL_QTY) AS BIN_QTY FROM all_rows GROUP BY 1, 2, 3
), crate AS (
    SELECT LGTYP, LGPLA, CRATE
    FROM   V2RETAIL.BRONZE.ZWM_CRATE
    WHERE  LGNUM = 'V2R'
    QUALIFY ROW_NUMBER() OVER (PARTITION BY LGTYP, LGPLA ORDER BY EXTRACT_DATE DESC, ERDAT DESC, CRATE DESC) = 1
), price AS (
    SELECT BWKEY, MATNR AS ART, TRY_TO_NUMBER(VERPR, 18, 3) / NULLIF(TRY_TO_NUMBER(PEINH), 0) AS MAP
    FROM   V2RETAIL.BRONZE.MBEW
    WHERE  BWKEY IN ('DH24', 'DW01') AND COALESCE(BWTAR, '') = ''
    QUALIFY ROW_NUMBER() OVER (PARTITION BY BWKEY, MATNR ORDER BY TIMESTAMP DESC) = 1
), art AS (     -- article master first, then DIM_PRODUCT (covers most non-trading articles), then MAKT text
    SELECT ART, DIV, MAJ_CAT, ARTICLE_DESC FROM (
        SELECT VAR_ARTICLE_TXT AS ART, DIV, MAJ_CAT, ARTICLE_DESC, 1 AS pri, MODIFY_DATE AS dt
        FROM V2RETAIL.SILVER.V_VAR_ARTICLE_MASTER
        UNION ALL
        SELECT CAST(ARTICLE_NUMBER AS VARCHAR), DIV, MAJ_CAT, ARTICLE_DESC, 2, NULL
        FROM V2RETAIL.BRONZE.DIM_PRODUCT
        UNION ALL
        SELECT LTRIM(MATNR, '0'), NULL, NULL, MAKTX, 3, NULL
        FROM V2RETAIL.BRONZE.MAKT
    )
    QUALIFY ROW_NUMBER() OVER (PARTITION BY ART ORDER BY pri, dt DESC NULLS LAST) = 1
), pkg AS (     -- HU type = packaging material text
    SELECT LTRIM(MATNR, '0') AS VHILM, MAX(MAKTX) AS PKG_DESC FROM V2RETAIL.BRONZE.MAKT
    WHERE LTRIM(MATNR, '0') IN (SELECT LTRIM(VHILM, '0') FROM hu WHERE VHILM IS NOT NULL)
    GROUP BY 1
)
SELECT
    b.WERKS                                                                  AS RDC_CD,
    IFF(b.WERKS = 'DH24', 'RDC-FRK', 'RDC-KOL')                              AS RDC_NM,
    IFF(LEFT(b.LGPLA, 2) IN ('EW', 'MW', 'SW', 'NW', 'IT', 'NT', '00'), 'NT', 'TRADING') AS LOB,
    b.LGORT,
    IFF(b.LGPLA RLIKE '^[A-Z][0-9]-[0-9]{4}-.*', SUBSTR(b.LGPLA, 2, 1), '')  AS FLR,
    IFF(b.LGPLA RLIKE '^[A-Z][0-9]-[0-9]{4}-.*', LEFT(b.LGPLA, 1), '')       AS SEC,
    IFF(b.LGPLA RLIKE '^[A-Z][0-9]-[0-9]{4}-.*', SUBSTR(b.LGPLA, 4, 2), '')  AS ROW_NO,
    IFF(b.LGPLA RLIKE '^[A-Z][0-9]-[0-9]{4}-.*', SUBSTR(b.LGPLA, 6, 2), '')  AS GND,
    b.LGTYP,
    b.LGPLA,
    IFF(COALESCE(bt.BIN_QTY, 0) > 0, 'Full', 'Empty')                        AS BIN_STATUS,
    COALESCE(g.LPTYP, '')                                                    AS STATUS_GF,
    COALESCE(b.PALETTE, c.CRATE, '')                                         AS PLT,
    b.HU                                                                     AS HU_NO,
    COALESCE(k.PKG_DESC, LTRIM(b.VHILM, '0'))                                AS HU_TYPE,
    a.DIV, a.MAJ_CAT,
    TRY_TO_NUMBER(b.ART)                                                     AS ART_NO,
    a.ARTICLE_DESC,
    TRY_TO_NUMBER(b.LAST_MOV)                                                AS LAST_MOV,
    DATEDIFF(day, TRY_TO_DATE(b.LAST_MOV, 'YYYYMMDD'), p2.cl_d)              AS AGING,
    b.OP_QTY,
    ROUND(b.OP_QTY * pr.MAP, 2)                                              AS OP_VAL,
    b.CL_QTY,
    ROUND(b.CL_QTY * pr.MAP, 2)                                              AS CL_VAL,
    b.TD_IN, b.TD_OUT, b.MTD_IN, b.MTD_OUT,
    b.CL_QTY + b.PEND_QTY                                                    AS TTL_QTY,
    IFF(g.KOBER = 'BLF', 'MSA FLOOR BINS', 'BULK BIN')                       AS BIN_TYPE,
    b.PEND_QTY,
    COALESCE(bt.BIN_QTY, 0)                                                  AS BIN_CL_QTY,
    b.SRC,
    b.HU_QTY, b.HU_STATUS, TRY_TO_NUMBER(b.STATUS_DATE) AS STATUS_DATE, b.HU_DEST,
    p2.cl_d                                                                  AS CL_DATE
FROM all_rows b
CROSS JOIN p2
JOIN bins g ON g.LGTYP = b.LGTYP AND g.LGPLA = b.LGPLA
LEFT JOIN bin_tot bt ON bt.WERKS = b.WERKS AND bt.LGTYP = b.LGTYP AND bt.LGPLA = b.LGPLA
LEFT JOIN crate c  ON c.LGTYP = b.LGTYP AND c.LGPLA = b.LGPLA
LEFT JOIN price pr ON pr.BWKEY = b.WERKS AND pr.ART = b.ART
LEFT JOIN art   a  ON a.ART = b.ART
LEFT JOIN pkg   k  ON k.VHILM = LTRIM(b.VHILM, '0')
ORDER BY b.WERKS, b.LGTYP, b.LGPLA, b.PALETTE NULLS FIRST, b.HU NULLS FIRST, b.ART
