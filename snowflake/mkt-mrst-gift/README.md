# MKT MRST GIFT SALE vs STOCK (FROM MIS)

View `V2RETAIL.PULSE.V_MKT_MRST_GIFT_SALE_VS_STOCK_DAILY_FROMMIS_V2`: store x article x day gift sale, stock (store + transit),
STO pending, V04 and store columns. Used by V2Pulse master `mkt-mrst-gift-sale-vs-stock-frommis` and dataset
`mkt_mrst_gift_sale_vs_stock_daily_frommis` (dashboard `b013b434-4b4b-4b44-a5ff-82e625341c08`), Marketing > COMMANDMENT.

| File | Change |
|---|---|
| `2026-12-11_sale_vs_stock_stores_only.sql` | 11-Dec-2026: stores only - `STORE_CODE` must be `ST_TYP = 'STORE'` in `AKS_SILVER.SLV_MIS_STORE_MASTER`. Drops RDC / DC / hub codes (DH24, DW01, DK04, DH27, DB05, DK02, DU08, DB03, DL01, DU07, 5800): 488 -> 477 codes; 10-Dec stock value 4,25,46,745 -> 4,25,44,695, sale unchanged. |
| `2026-12-11_sale_vs_stock_stores_only_ROLLBACK.sql` | the view as it was before |

Run as `DATA_PLATFORM_ADMIN` (`copy grants` keeps the PULSE_SVC_ROLE grant). Already applied in Snowflake.
