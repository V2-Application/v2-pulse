---
name: vbrp-gm-and-majcat-naming
description: GM from VBRP = NETWR - WAVWR; MAJ_CAT codes follow <AUDIENCE>_<CAT>_<SLEEVE> and hooded is HD_FS not HUD
metadata: 
  type: reference
  modified: 2026-09-21T08:07:55.161Z
---

Two things needed on every store x maj-cat sale pull (see [[east-sep2026-mrst-data-sources]] for the
VBRP filters and [[sap-vbrp-fkdat-ana-mixed-format]] for the date parsing):

**Gross margin** is not a column. Compute `SUM(NETWR - WAVWR)` on `BRONZE.VBRP` — `WAVWR` is the
moving-average cost value of the billed line. All-India GM% on tees runs ~32-33%, so a result far
off that means the parse or the `FKART_ANA='FP' AND SHKZG<>'X'` filter is wrong.

**`GOLD.DIM_PRODUCT_V2.MAJ_CAT` naming:** `<AUDIENCE>_<CAT>_<SLEEVE>`. Audience prefixes seen:
`M` (men), `MW` (women), `YB` (youth boys), `JB` (junior boys), `KB` (kids boys), `IB` (infant boys),
`B-` prefix = a **separate level-5 hierarchy node added in SAP around May-Jun 2026**, a twin of an
existing major category (`B-M_JEANS` code 11214 next to `M_JEANS` 11202, both under SUB_DIV `ML`).
What the "B" stands for is a business naming choice, not derivable from the data - vendors and MRP
bands overlap the parent category, so it is NOT a vendor or budget split. Sleeve: `HS` half, `FS`
full, `SL` sleeveless, `PN` printed, `HOLI` holi-special.
**Hooded is spelled `HD_FS`, never `HUD`** — Nikhil writes "HUD" by hand, the column value is
e.g. `JB_TEES_HD_FS`. Always resolve a hand-written category against a
`SELECT DISTINCT MAJ_CAT ... LIKE` probe before querying.

**Join at GEN-ARTICLE level, not MATNR.** `DIM_PRODUCT_V2` does not carry every variant MATNR that
still appears in VBRP and ET_STOCK_DATA, so `JOIN ... ON MATNR` silently drops stock and sale.
Measured on JB_TEES_FS + JB_TEES_HD_FS (Sep-2025): MATNR join understated **sale by ~6%** and
**0001 stock by ~11%**. Derive the gen-art from either table and join on that:
```sql
IFF(TRY_TO_NUMBER(MATNR) > 9999999999, FLOOR(TRY_TO_NUMBER(MATNR)/1000), TRY_TO_NUMBER(MATNR))
```
(gen arts are 10 digits, variants 13; `ET_STOCK_DATA.MATNR` is 18-char zero-padded, `VBRP.MATNR`
and `DIM_PRODUCT_V2.MATNR` are not). Same trick in DataV2 T-SQL with `TRY_CAST(MATNR AS bigint)`,
joining `dbo.vw_GEN_ART_ALL_HIERARCHY.[GEN-ART]` / `[MAJ-CAT]`; the two masters agree to ~0.01%.

**Where MAJ_CAT actually comes from:** `GOLD.DIM_PRODUCT_V2` is a dynamic table over
`SILVER.V_DIM_PRODUCT_V2`. **Since 2026-09-27** its SEG/DIV/SUB_DIV/MAJ_CAT come from
`SILVER.DIM_MERCH_HIERARCHY_CURRENT` (SAP ZMC_MASTER names, same as DataV2/planning), joined on the
effective MC = `COALESCE(BRONZE.ZART_MC.MATKL, MARA.MATKL)`. Before that it used the SAP class-tree
names in `SILVER.DIM_MERCH_HIERARCHY` (KSSK/KLAH/SWOR level 5). DataV2 `dbo.BROADER_MENU` is a
different, hand-maintained menu - do not use it to validate MAJ_CAT.
See [[vw-product-master-majcat-is-mc-desc]] - do NOT take MAJ_CAT from `SILVER.VW_PRODUCT_MASTER`.

**Restatement warning:** MAJ_CAT is today's classification. An article reclassified into a new node
carries its *old* sale with it, so LY figures are on the current hierarchy, not the hierarchy as it
stood then. Verified on B-M_JEANS: its entire Sep-2025 sale comes from 3 gen-arts created before
2026 that were moved into the new node.
