---
name: sf-et-stock-data-lags-datav2-log
description: "Snowflake ET_STOCK_DATA is a partial/lagging mirror of DataV2 ET_STOCK_DATA_LOG — missing days, frozen stretches, ~11% short"
metadata: 
  type: project
  modified: 2026-07-23T06:00:27.067Z
---

Compared DataV2 (SQL Server) `dbo.ET_STOCK_DATA_LOG` vs Snowflake `V2RETAIL.BRONZE.ET_STOCK_DATA` (identical column layout), whole table, no filters, on 2026-07-23.

**They do NOT match — different tables:**
- MSSQL LOG = complete daily history: **6.31B rows**, every calendar day 2024-07-01 → 2026-07-21.
- Snowflake = sparse/lagging copy: ~1.8B rows; monthly month-end snapshots 2025-03..2026-03 (only 10 days in 2025), daily from 2026-04 onward but WITH GAPS.

**SF defects observed (July 2026, all stores):**
- Missing whole days: 2026-07-06, 07-07 absent in SF (also skips 05-02→05-06).
- Frozen 07-01→07-19: SF qty stuck ~155.8M / ~16.04M rows while MSSQL grows to 177-178M — ~11-13% short, ~20M fewer units/day.
- Big SF refresh landed 2026-07-20: rows 16.04M→17.29M, qty→170.85M, but still ~4% / ~7.5M units short of MSSQL even after.

**Why it matters:** any Snowflake stock KPI inherits this lag/gap. The flat "993" LW stock in [[st-maj-cat-sal-stk-fix-kpi-repro]] for HA10/M_JEANS is caused by this stale snapshot + the proc's LOCF fill on the 2 missing days — NOT a proc bug. DataV2 ET_STOCK_DATA_LOG is authoritative.

**Query note:** MSSQL LOG full-table aggregates time out (6.3B rows); use a `stock_Date` range predicate — covering nonclustered index `stock_Date` (incl LABST, LABST_DMBTR) makes bounded day-wise SUM fast (~25s). Row count via sys.partitions is instant.
