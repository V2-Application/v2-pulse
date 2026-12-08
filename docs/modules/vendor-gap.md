# Vendor gaps (V2Pulse Gap Reports → Vendor)

Six tabs in the Gap Reports page (`pulse/modules/gap.py`, group "Vendor"), built 2026-10-26.

| Tab | View | Gap rule |
|---|---|---|
| Top Vendors (Value & Frequency) | PULSE.V_GAP_VND_MJ | vendor in the first 80% of the category's PO value |
| Single-Vendor Dependency | V_GAP_VND_MJ | one vendor ≥ 50% of the category value |
| Vendor Capacity | V_GAP_VND_MJ | peak monthly load (period, or open load in the next 3 delivery months) > monthly capacity; top vendor with no capacity on file (APP/GM only) |
| Vendor Delivery (Fill / On Time) | V_GAP_VND_MJ | fill < 85%, on time (delivery date + 7 days) < 70%, or ≥ 20% of the open qty is 30+ days late |
| Vendor Cost & Ordering Pattern | V_GAP_VND_MJ | cost/pc > 115% of category average; 6+ POs averaging < 300 pcs; new vendor's first order ≥ ₹10 lakh; top-5 vendor silent for 90 days while the category is still bought |
| PR vs Vendor Orders | PULSE.V_GAP_VND_PR | PR not ordered (≥ 20% open, next 3 months); ordered beyond PR (PRPO OTB_NEG); no vendor yet; vendor load that month > capacity |

Thresholds: `SILVER.VND_GAP_CONFIG` (one row; edit and the next build uses them).

**Build:** `SILVER.SP_VND_GAP_BUILD()`, about 30 s, run by task `SILVER.TASK_VND_GAP_DAILY` at 09:15 and 15:15 IST (COMPUTE_WH).
The tables are VND_GAP_PERIOD (period bridge), VND_GAP_PO_LINE, VND_GAP_VENDOR, VND_GAP_LOAD, VND_GAP_VND_MJ, VND_GAP_PR and VND_GAP_BUILD_LOG.
The SQL is in `sql/vendor_gap.sql` (proc + config) and `sql/views_task.sql`. Run them with `run.py <file>`, because runsql.py splits `$$` bodies.

**Sources:**
- POs: EKKO/EKPO, BSART ZMNB + ZMNT, not deleted.
- Delivery date: min EKET.EINDT.
- GRC: EKBE VGABE 1, signed by SHKZG.
- Hierarchy: ZMC_MASTER by MATKL.
- Names: LFA1.
- Capacity: ZVEND_CAPACITY.MONTH_PRD_CAP (pcs/month).
- PR: GOLD.PRPO_OTB (months 0–5).

**Tie-out 2026-10-26:**
- L12M PO value ₹4,316.3 Cr, equal to EKKO/EKPO direct. The plant groups add back to All plants.
- PR total 93,607,405 pcs, equal to PRPO_OTB months 0–5.

**Engine change:** a filter with `"required": True` falls back to its default instead of running as "All". The vendor rows are stacked per period and plant group, and "All" would add overlapping periods. `gap/app.js` hides "All" for such filters.
Backup of the pre-change files: `deploy\backup-vendorgap-2026-10-26`.

**Traps:**
- EKET.EINDT and EKBE.BUDAT mix YYYYMMDD and ISO, so parse by shape. try_to_date on 8 digits reads epoch seconds.
- A bare `DIV` alias is a syntax error.
- `asof` is a keyword (time travel), so it can't be a CTE name.
- A correlated VALUES inside LATERAL is rejected.
- The capacity master covers 551 of 1,625 vendors (69% of value). Some entries are implausible (e.g. HIGHLAND CREATION cap 25k vs 1M peak); the tab flags them rather than hiding them.
- PRPO_OTB month-0 BUDGET is the residual PR, so the current month often reads "ordered beyond PR".
