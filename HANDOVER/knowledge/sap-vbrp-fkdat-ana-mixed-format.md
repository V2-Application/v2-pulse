---
name: sap-vbrp-fkdat-ana-mixed-format
description: V2RETAIL.BRONZE.SAP_VBRP.FKDAT_ANA is TEXT with MIXED date formats; plain CAST silently misparses newer rows to 1970
metadata: 
  type: reference
  modified: 2026-07-20T06:42:09.366Z
---

`V2RETAIL.BRONZE.SAP_VBRP` (Snowflake) stores **all columns as TEXT**. The billing-date
column `FKDAT_ANA` contains **two mixed formats**:
- ISO timestamp: `'2024-11-30T00:00:00'` (older rows)
- **`YYYYMMDD`: `'20260719'`** (newer rows)

`CAST(FKDAT_ANA AS DATE)` and `TRY_TO_DATE(FKDAT_ANA)` **silently misparse** the `YYYYMMDD`
form (e.g. `'20260719'` -> epoch day 234 = 1970-08-22) instead of erroring, so recent sales
drop out of any date-windowed query and look like a data gap.

**Always parse it as:**
```sql
COALESCE(TRY_TO_DATE(FKDAT_ANA,'YYYYMMDD'), TRY_TO_TIMESTAMP(FKDAT_ANA)::date)
```
(Same caution applies to other TEXT date-ish columns in SAP_* bronze tables — FBUDA, PRSDT,
ERDAT. Numeric measure columns like FKIMG/NETWR/WAVWR are fine via TRY_TO_DECIMAL.)

**`V2RETAIL.BRONZE.VBRP` has the same problem** (confirmed 2026-12-10): ISO `'2026-02-01T00:00:00'`
for Jan-2025 to Mar-2026, `'YYYYMMDD'` before 2025 and from Mar-2026. A text range filter like
`FKDAT_ANA BETWEEN '20260201' AND '20261031'` silently drops the ISO months (Feb-2026 showed no sale).
Filter both: `(FKDAT_ANA BETWEEN '20260201' AND '20261031' OR FKDAT_ANA BETWEEN '2026-02-01' AND '2026-10-31T99')`.
`\\mis\01-MIS\SQL-TEAM\SALE_STOCK_SOURCES_GUIDE.md` rule 5 does not mention this yet.

Discovered while building [[st-maj-cat-sal-stk-fix-kpi-repro]] — the bug made HA10 look like
its sales stopped 2026-06-19 when July data existed in YYYYMMDD form.
