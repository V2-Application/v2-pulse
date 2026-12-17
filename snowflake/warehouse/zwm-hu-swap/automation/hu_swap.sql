WITH s AS (
    SELECT * FROM V2RETAIL.BRONZE.ZWM_HU_SWAP
),
dlv AS (
    SELECT LTRIM(VBELN, '0') AS DO_NO, WBSTK, NULLIF(NULLIF(REPLACE(LEFT(WADAT_IST, 10), '-', ''), ''), '00000000') AS PGI_DT, WERKS AS RECV_PLANT
    FROM V2RETAIL.BRONZE.LIKP
    WHERE LTRIM(VBELN, '0') IN (SELECT LTRIM(NEW_DO, '0') FROM s WHERE NEW_DO <> '')
    QUALIFY ROW_NUMBER() OVER (PARTITION BY LTRIM(VBELN, '0') ORDER BY REPLACE(LEFT(ERDAT, 10), '-', '') DESC) = 1
),
grn AS (
    SELECT LTRIM(VBELN_ST, '0') AS DO_NO, MIN(LEFT(REPLACE(BUDAT, '-', ''), 8)) AS GRN_DT
    FROM V2RETAIL.BRONZE.EKBE
    WHERE BEWTP = 'E' AND LTRIM(VBELN_ST, '0') IN (SELECT LTRIM(NEW_DO, '0') FROM s WHERE NEW_DO <> '')
    GROUP BY 1
),
pl AS (
    SELECT WERKS AS STORE_CODE, ANY_VALUE(NAME1) AS NM FROM V2RETAIL.BRONZE.T001W GROUP BY 1
)
SELECT
    TRY_TO_DATE(s.HU_CR_ON, 'YYYYMMDD')                         AS SWAP_DATE,
    TRY_TO_TIME(s.HU_CR_AT, 'HH24MISS')                         AS SWAP_TIME,
    s.HU_CR_BY                                                  AS SWAP_BY,
    s.SOURCE                                                    AS RDC,
    LTRIM(s.EXIDV_OLD, '0')                                     AS OLD_HU,
    TRY_TO_NUMBER(s.VEMNG_OLD, 15, 3)                           AS OLD_HU_QTY,
    LTRIM(s.EXIDV_NEW, '0')                                     AS NEW_HU,
    TRY_TO_NUMBER(s.VEMNG_NEW, 15, 3)                           AS NEW_HU_QTY,
    LTRIM(s.EXT_HU, '0')                                        AS EXT_HU_LABEL,
    s.OLD_DES                                                   AS OLD_DEST,
    po.NM                                                       AS OLD_DEST_NAME,
    s.NEW_DES                                                   AS NEW_DEST,
    pn.NM                                                       AS NEW_DEST_NAME,
    NULLIF(s.VIA, '')                                           AS VIA_HUB,
    pv.NM                                                       AS VIA_HUB_NAME,
    IFF(s.OLD_DES = s.NEW_DES, 'SAME DEST', 'DEST CHANGED')     AS DEST_CHANGE,
    NULLIF(s.OLD_STO, '')                                       AS OLD_STO,
    NULLIF(s.OLD_DO, '')                                        AS OLD_DO,
    s.OLD_HU_UNASSIGN, s.OLD_HU_DEL, s.OLD_TO_REV,
    NULLIF(s.NEW_STO, '')                                       AS NEW_STO,
    NULLIF(s.NEW_DO, '')                                        AS NEW_DO,
    NULLIF(LTRIM(s.NEW_TO, '0'), '')                            AS NEW_TO,
    s.NEW_HU_ASSIGN,
    CASE
        WHEN NULLIF(s.NEW_STO, '') IS NULL THEN 'NEW STO NOT CREATED'
        WHEN NULLIF(s.NEW_DO, '') IS NULL THEN 'NEW DO NOT CREATED'
        WHEN s.NEW_HU_ASSIGN <> 'X' THEN 'NEW HU NOT ASSIGNED'
        WHEN s.OLD_TO_REV <> 'X' THEN 'OLD TO NOT REVERSED'
        ELSE 'SWAP COMPLETE'
    END                                                         AS SWAP_STATUS,
    d.RECV_PLANT                                                AS NEW_DO_RECV_PLANT,
    CASE
        WHEN NULLIF(s.NEW_DO, '') IS NULL THEN 'NO NEW DO'
        WHEN g.GRN_DT IS NOT NULL THEN 'RECEIVED'
        WHEN d.WBSTK = 'C' THEN 'PGI DONE - IN TRANSIT'
        WHEN d.DO_NO IS NOT NULL THEN 'PGI PENDING'
        ELSE 'DO NOT FOUND'
    END                                                         AS NEW_DO_STATUS,
    TRY_TO_DATE(d.PGI_DT, 'YYYYMMDD')                           AS NEW_DO_PGI_DATE,
    TRY_TO_DATE(g.GRN_DT, 'YYYYMMDD')                           AS NEW_DO_GRN_DATE,
    DATEDIFF('day', TRY_TO_DATE(s.HU_CR_ON, 'YYYYMMDD'), CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE) AS DAYS_SINCE_SWAP
FROM s
LEFT JOIN dlv d ON d.DO_NO = LTRIM(s.NEW_DO, '0')
LEFT JOIN grn g ON g.DO_NO = LTRIM(s.NEW_DO, '0')
LEFT JOIN pl po ON po.STORE_CODE = s.OLD_DES
LEFT JOIN pl pn ON pn.STORE_CODE = s.NEW_DES
LEFT JOIN pl pv ON pv.STORE_CODE = s.VIA
ORDER BY SWAP_DATE DESC, SWAP_TIME DESC
