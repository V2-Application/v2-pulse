# Vendor Performance Report (V2Pulse · B&M)

The user asked on 2026-10-28 for a vendor performance report in B&M built on `V2RETAIL.MIS_REPORTS.V_PO_DELIVERY_PERFORMANCE` (from a WhatsApp screenshot). That view was created by YOGESH on 2026-10-26.

| Object | What it is |
|---|---|
| `SILVER.SP_VND_PERF_BUILD()` → `SILVER.VND_PERF_PO_LINE` | `sql/01_build.sql`. Same columns and logic as the MIS_REPORTS view, external-vendor PO types, POs from 2024-04-01, about 1.22M lines. Build takes about 1 min. |
| `PULSE.V_BI_VND_PERF` | `sql/02_pulse_view.sql`, generated from `vendor_perf.py` (`snowflake_sql()`). |
| `SILVER.TASK_VND_PERF_DAILY` | `sql/03_task.sql`, daily 09:30 IST. **Not created yet:** the auto-mode classifier blocked it, so the user must run it. |
| `pulse/modules/vendor_perf.py` | The dashboard pack: dataset `vendor_perf`, report "Vendor Performance Report" (id `9752fe1b-9c0e-5c64-85f6-31cd061dd5ac`), 6 pages, 37 visuals. Link `dash-vendor-performance` is filed in the dept:SOURCING (B&M) tree beside the PO-PENDING REPORT. |

## Fixes compared with the source view (still needed in MIS_REPORTS)
1. **EBELP padding.** EKPO holds `00010`, while older EKET and EKBE rows hold `10`, and every table mixes lengths 2–5. The view joins the raw values, so POs raised before Jun-2026 get no receipt and no delivery date and show as CLOSED NOT RECEIVED. The build joins on `ltrim(EBELP,'0')`; this creates no duplicates in EKPO, EKET or EKBE.
2. **EINDT format.** EKET.EINDT mixes `YYYYMMDD` with ISO timestamps, and `try_to_date(EINDT,'YYYYMMDD')` returns NULL for the ISO rows. The build parses by shape.

**Tie-out.** POs dated Aug–Oct 2026, where the view's keys line up: GRC qty is identical (59,091,121), with +3 lines and 10 status changes, all of them the fixed rows.

## Rules
- **Due:** the delivery date has passed, or the line is received or closed.
- **OTIF:** the view's ON TIME (fully received by the delivery date), as a share of due value.
- **OTD:** the last receipt came by the delivery date (received or closed lines with a receipt).
- **OTD vs original date:** the same, but against `SILVER.V_PO_DEL_DATE_CHANGE_LOG` CHANGE_NO=1 OLD_DATE. The log is CDPOS from 30-Sep-2025.
- **Fill:** received qty / PO qty on due lines, with receipts capped at the PO qty per line. ZSER service entries book in other units, which pushes raw fill to 300,000%.
- **Grade:** computed over the last 12 months of delivery dates. Score = (OTD + fill) / 2. A 90+, B 75–90, C 60–75, D under 60; vendors with under 20 due lines are not rated.

## FY26-27 to date, merchandise
| Measure | Value |
|---|---|
| OTIF | 78.8% |
| OTD (current date) | 90.0% |
| OTD (original date) | 31.2% |
| Fill | 93.2% |
| Overdue pending | ₹115.7 Cr |

Dates move on about 53% of lines.
