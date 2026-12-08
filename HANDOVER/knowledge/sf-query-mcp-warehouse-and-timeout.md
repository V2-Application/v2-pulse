---
name: sf-query-mcp-warehouse-and-timeout
description: "mcp__v2__sf_query gotchas: session WH is COMPUTE_WH (X-Small) not V2_WH, and slow queries return empty instead of erroring"
metadata: 
  type: reference
  modified: 2026-11-05T08:26:57.950Z
---

Two `mcp__v2__sf_query` behaviours that cost real debugging time (seen 2026-07-29):

1. **The session's current warehouse is COMPUTE_WH (X-Small)** even though the tool
   description says "Defaults: V2RETAIL.PUBLIC + V2_WH". Confirmed via
   `SHOW WAREHOUSES` (`is_current=Y` on COMPUTE_WH). Pass `warehouse: "V2_WH"`
   (Large, up to 8 clusters) explicitly for anything touching big bronze tables —
   the same fleet-wide build took 802s on COMPUTE_WH vs 48s on V2_WH.

2. **Slow queries return `{"columns":[],"row_count":0,"rows":[]}` instead of an
   error.** The bridge gives up after roughly a minute; the query usually keeps
   running and COMMITS server-side. So an "empty" result is NOT evidence of a logic
   bug or of zero rows. To tell them apart, check
   `TABLE(V2RETAIL.INFORMATION_SCHEMA.QUERY_HISTORY(RESULT_LIMIT=>N))` for
   EXECUTION_STATUS / TOTAL_ELAPSED_TIME, or re-query the target table a bit later.
   Note the row cap behaves correctly and differently — it returns 500 rows plus
   `capped_at: 500`, so a cap is never the cause of an empty result.

3. **DATE columns come back as epoch-day integers** (e.g. `"7498"` = 1990-07-13),
   even for `DATEADD(...)::date` literals. Wrap in `TO_CHAR(col,'YYYY-MM-DD')`
   to get readable dates (seen 2026-11-05 on PULSE.V_HR_EMPLOYEE_MASTER.DOB).

Also: `CREATE PROCEDURE` needs `COMMENT =` AFTER `LANGUAGE SQL`, and
`RETURN TABLE(...)` only accepts a RESULTSET variable, not an inline SELECT.
