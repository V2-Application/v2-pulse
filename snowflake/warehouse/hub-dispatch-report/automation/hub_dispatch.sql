CREATE OR REPLACE TEMPORARY TABLE T_HD_OUT AS
WITH ge AS (   -- one row per gate-exit invoice (latest exit wins)
    SELECT g.*, TRIM(f.VALUE::string) AS INV
    FROM T_HD_ZGEHD g,
         LATERAL FLATTEN(INPUT => ARRAY_CONSTRUCT(g.CHNO, g.CHNO1, g.CHNO2, g.CHNO3, g.CHNO4, g.CHNO5)) f
    WHERE NULLIF(TRIM(f.VALUE::string), '') IS NOT NULL
    QUALIFY ROW_NUMBER() OVER (PARTITION BY INV ORDER BY g.EXDATE DESC, g.EXTIME DESC, g.DOCNO1 DESC) = 1
),
vekp AS (
    SELECT EXIDV, VENUM, 'SF' AS SRC FROM T_HD_SF_VEKP WHERE EXIDV NOT IN (SELECT EXIDV FROM T_HD_LVEKP)
    UNION ALL
    SELECT EXIDV, VENUM, 'SAP' FROM T_HD_LVEKP
),
via AS (       -- the HU leaves the hub on the gate exit of its hub->store invoice
    SELECT v.*, v.STORE_INV AS EXIT_INV
    FROM T_HD_VIA v
    WHERE v.STORE_INV IN (SELECT INV FROM ge)
      -- 17-12-2026: hub out-scan (ZWM_VIA_HUB.STORE_INV) is not proof of dispatch. Keep the HU only if it is packed on the
      -- hub->store delivery (VBFA 'X' link delivery -> VEKP.VENUM). Deliveries with no packing data at all are kept as-is.
      AND (EXISTS (SELECT 1 FROM vekp k JOIN T_HD_PACK p ON p.VENUM = k.VENUM
                    WHERE k.EXIDV = v.EXIDV AND p.DLV = v.STORE_VBELN)
           OR NOT EXISTS (SELECT 1 FROM T_HD_PACK p WHERE p.DLV = v.STORE_VBELN))
    QUALIFY ROW_NUMBER() OVER (PARTITION BY v.EXIDV, v.STORE_INV ORDER BY v.DELIVERY DESC) = 1
),
items AS (
    SELECT k.EXIDV, p.MATNR, TRY_TO_DECIMAL(p.VEMNG::string, 18, 3) AS QTY
    FROM vekp k JOIN V2RETAIL.BRONZE.VEPO p ON p.VENUM = k.VENUM AND k.SRC = 'SF'
    UNION ALL
    SELECT k.EXIDV, LTRIM(p.MATNR, '0'), TRY_TO_DECIMAL(p.VEMNG, 18, 3)   -- live RFC MATNR is zero-padded; MBEW is not
    FROM vekp k JOIN T_HD_LVEPO p ON p.VENUM = k.VENUM AND k.SRC = 'SAP'
),
hu AS (
    SELECT v.EXIDV, v.SWERKS, COUNT(DISTINCT i.MATNR) AS ARTICLES, SUM(i.QTY) AS QTY,
           SUM(i.QTY * COALESCE(TRY_TO_DECIMAL(mb.VERPR::string, 18, 2), 0)) AS VALUE
    FROM (SELECT DISTINCT EXIDV, SWERKS FROM via) v
    JOIN items i ON i.EXIDV = v.EXIDV
    LEFT JOIN V2RETAIL.BRONZE.MBEW mb ON mb.MATNR = i.MATNR AND mb.BWKEY = v.SWERKS
    GROUP BY 1, 2
),
ex AS (SELECT SAP_HU, EXIDV AS EXT_HU FROM V2RETAIL.GOLD.HUB_DISPATCH_EXREF),
plant AS (SELECT WERKS, MAX(NAME1) AS NAME1 FROM V2RETAIL.BRONZE.T001W GROUP BY 1),
bill AS (SELECT VBELN, MAX(FKDAT) AS FKDAT, MAX(FKSTO) AS FKSTO FROM T_HD_VBRK GROUP BY 1)
SELECT
    TRY_TO_DATE(NULLIF(g.EXDATE, '00000000'), 'YYYYMMDD')                       AS GATE_EXIT_DATE,
    IFF(g.EXTIME IN ('', '000000'), NULL,
        SUBSTR(g.EXTIME, 1, 2) || ':' || SUBSTR(g.EXTIME, 3, 2) || ':' || SUBSTR(g.EXTIME, 5, 2)) AS GATE_EXIT_TIME,
    v.RWERKS                                                                     AS HUB_CODE,
    ph.NAME1                                                                     AS HUB_NAME,
    v.STORE_WERKS                                                                AS STORE_CODE,
    ps.NAME1                                                                     AS STORE_NAME,
    v.EXIDV                                                                      AS HU,
    ex.EXT_HU                                                                    AS EXTERNAL_HU,
    h.ARTICLES,
    h.QTY,
    ROUND(h.VALUE, 2)                                                            AS VALUE,
    v.SWERKS                                                                     AS DC_CODE,
    v.DELIVERY                                                                   AS DC_DELIVERY,
    NULLIF(v.INVOICE, '')                                                        AS DC_TO_HUB_INV_NO,
    TRY_TO_DATE(NULLIF(bd.FKDAT, '00000000'), 'YYYYMMDD')                        AS DC_TO_HUB_INV_DATE,
    TRY_TO_DATE(NULLIF(v.GRC_BUDAT, '00000000'), 'YYYYMMDD')                     AS HUB_GRC_DATE,
    NULLIF(v.STORE_VBELN, '')                                                    AS HUB_TO_ST_DELIVERY,
    v.EXIT_INV                                                                   AS HUB_TO_ST_INV_NO,
    TRY_TO_DATE(NULLIF(bs.FKDAT, '00000000'), 'YYYYMMDD')                        AS HUB_TO_ST_INV_DATE,
    IFF(bs.FKSTO = 'X', 'CANCELLED', NULL)                                       AS HUB_TO_ST_INV_STATUS,
    NULLIF(g.DOCNO2, '')                                                         AS GATE_EXIT_NO,
    g.DOCNO1                                                                     AS GATE_DOC_NO,
    NULLIF(LTRIM(g.SNO, '0'), '')                                                AS SEAL_NO,
    NULLIF(g.VLRNO, '')                                                          AS LR_NO,
    NULLIF(g.LRNO, '')                                                           AS VEHICLE_NO,
    NULLIF(g.TNAME, '')                                                          AS TRANSPORTER,
    NULLIF(g.DRNAM, '')                                                          AS DRIVER,
    NULLIF(LTRIM(g.ZJOUR, '0'), '')                                              AS JOURNEY_NO,
    TRY_TO_DATE(NULLIF(v.OUT_SCAN_DT, '00000000'), 'YYYYMMDD')                   AS HUB_OUT_SCAN_DATE,
    CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ         AS REFRESHED_AT,
    vk.VENUM                                                                     AS VENUM
FROM via v
JOIN ge g          ON g.INV = v.EXIT_INV
LEFT JOIN hu h     ON h.EXIDV = v.EXIDV AND h.SWERKS = v.SWERKS
LEFT JOIN ex       ON ex.SAP_HU = v.EXIDV
LEFT JOIN plant ph ON ph.WERKS = v.RWERKS
LEFT JOIN plant ps ON ps.WERKS = v.STORE_WERKS
LEFT JOIN bill bd  ON bd.VBELN = v.INVOICE
LEFT JOIN bill bs  ON bs.VBELN = v.EXIT_INV
LEFT JOIN vekp vk  ON vk.EXIDV = v.EXIDV
