# Carry bag consumption - Finance Hub (Inventory report)

V2Pulse report **CARRY BAG CONSUMPTION - FINANCE HUB**: the carry bag numbers Finance Hub shows (free bags issued at POS,
posted to SAP, not posted with reason), per store, day and bag article. It is filed in the Inventory library folder
`3ea8ef20-c65b-4e6b-8e89-666f0411bf19`, Report > Detailed section.

**It is a one-time copy, not a live feed.** Finance Hub (Supabase `FinanceHUB`, table `public.carry_bag_post_lines`) was
read once on 02-Dec-2026 10:50 IST (env `prod`, `testrun = false`, latest row per store + day + article; 21-Aug to 01-Dec-2026).
Nothing refreshes it. A daily feed would need a token-gated read-only export from Finance Hub (Akash) and a Snowflake
external access integration (Snowflake admin).

| Object | What |
|---|---|
| `V2RETAIL.BRONZE.FH_CARRY_BAG_LINES` | The snapshot lines (`01_tables.sql`). Filled once by the snapshot load below. |
| `V2RETAIL.BRONZE.FH_CARRY_BAG_ARTICLE` | 68 bag descriptions (`01_tables.sql`, `02_articles.sql`). |
| `V2RETAIL.PULSE.V_BI_FH_CARRY_BAG` | Report view: store details from `PULSE.AX_SAP_CBAG_GAP`, bag type, post status, reasons (`03_v_bi_fh_carry_bag.sql`). |
| BI dataset `inv_fh_carry_bag`, the report, the folder link | Postgres, `db/migrations/0028_inv_fh_carry_bag_report.sql` |

Measures: issued at POS = Finance Hub `demand`; posted to SAP = `posted + already`; not posted = `short`, split into
no stock (`SKIP_NO_STOCK`), low stock (`POSTED_PARTIAL`), zero price (`SKIP_ZERO_PRICE`) and other.

## Snapshot load (one time, outside the repo)

The data file (`fh_carry_bag_lines.csv`, 16 MB) is not in git. It is loaded by piyush's script
`C:\Users\Administrator\Desktop\V2Pulse scripts\V2P39 FH CARRY BAG SNAPSHOT LOAD\LOAD.py` with his own Snowflake key. The script
checks the totals in one transaction and rolls back on a mismatch. Expected after the load:

| Lines | Issued at POS | Posted to SAP | Not posted |
|---|---|---|---|
| 2,60,192 | 1,54,45,637 | 1,23,10,562 | 31,35,075 |

Until it is loaded, the report opens with zeros.

## Known issue (Finance Hub side, not fixed here)

`v_carry_bag_daily_summary` and `v_carry_bag_backlog` in Finance Hub have no RLS and `anon` can SELECT them. Fix there:
`ALTER VIEW ... SET (security_invoker = on)`. Owner: Finance Hub (Akash).
