---
name: sf-bulk-export-via-stage-presigned-url
description: Fastest way to pull big Snowflake results locally - COPY INTO SSE stage + GET_PRESIGNED_URL + curl; beats base64 chunking through sf_query
metadata:
  type: reference
---

No local Snowflake login works non-interactively (scripts need password + TOTP), and `mcp__v2__sf_query`
caps at 500 rows / ~115 KB. For anything big, **unload to a stage and curl it** (verified 2026-09-28, 722,835 rows / 5.3 MB gz in one shot):

```sql
CREATE STAGE IF NOT EXISTS V2RETAIL.PUBLIC.ZZ_EXPORT_STG ENCRYPTION=(TYPE='SNOWFLAKE_SSE');  -- SSE required for presigned URLs
COPY INTO @V2RETAIL.PUBLIC.ZZ_EXPORT_STG/x/x.csv.gz FROM (SELECT ...)
  FILE_FORMAT=(TYPE=CSV COMPRESSION=GZIP FIELD_OPTIONALLY_ENCLOSED_BY='"' NULL_IF=())
  SINGLE=TRUE MAX_FILE_SIZE=500000000 OVERWRITE=TRUE HEADER=TRUE;   -- allow_write=true
SELECT GET_PRESIGNED_URL(@V2RETAIL.PUBLIC.ZZ_EXPORT_STG,'x/x.csv.gz',3600);
```
Then `curl -o` the Azure blob URL. Replaces the LISTAGG/base64 chunk trick in [[east-sep2026-mrst-data-sources]]
(that would have needed ~75 calls for the same data). Build Excel with openpyxl `write_only=True` (xlsxwriter not installed).
