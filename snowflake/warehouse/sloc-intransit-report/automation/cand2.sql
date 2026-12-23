-- Deliveries holding @@STORE@@ HUs in transit / packed, both directions: to the store (direct or via its hub / an RDC acting
-- as hub) and from the store (returns, store-to-store). Output feeds the live-SAP VEKP pull for a single-store sample.
WITH dl AS (
  SELECT k.VBELN FROM V2RETAIL.BRONZE.LIKP k
  WHERE TRY_TO_DATE(LEFT(k.ERDAT,8),'YYYYMMDD') >= DATEADD(day, -90, CURRENT_DATE())
    AND (k.KUNNR = '@@STORE@@' OR k.VSTEL = '@@STORE@@'
         OR EXISTS (SELECT 1 FROM V2RETAIL.BRONZE.LIPS p JOIN V2RETAIL.BRONZE.EKKO e ON e.EBELN = p.VGBEL
                    WHERE p.VBELN = k.VBELN AND e.SUBMI = '@@STORE@@'))
), h AS (
  SELECT DISTINCT HANDLE FROM V2RETAIL.BRONZE.VEVW WHERE OBJECT = '01' AND OBJKEY IN (SELECT VBELN FROM dl)
), j AS (
  SELECT v.HANDLE,
         MAX_BY(v.OBJECT, v.TSTAMP || v.OBJECT) AS LAST_OBJ,
         MAX_BY(IFF(v.OBJECT = '01', v.OBJKEY, NULL), IFF(v.OBJECT = '01', v.TSTAMP, NULL)) AS CUR_DLV
  FROM V2RETAIL.BRONZE.VEVW v JOIN h ON h.HANDLE = v.HANDLE
  GROUP BY 1
)
SELECT DISTINCT CUR_DLV FROM j
WHERE LAST_OBJ IN ('WA','01') AND CUR_DLV IN (SELECT VBELN FROM dl)
ORDER BY 1
