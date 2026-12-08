---
name: vw-product-master-majcat-is-mc-desc
description: SILVER.VW_PRODUCT_MASTER.MAJOR_CATEGORY_DESCRIPTION is actually the MC description (view bug); MRP column is FASHGRD; ART_STATUS always NULL
metadata:
  type: reference
---

`SILVER.VW_PRODUCT_MASTER` (122 cols, one row per MARA article) has definition bugs, verified from GET_DDL 2026-09-28:
- `MC_DESC AS MAJOR_CATEGORY_DESCRIPTION` - the major-category name column holds the **MC (level below) name**.
  E.g. major cat 13603 IBW_B_SUIT shows as IBW_B_SUIT / IBW_PLFL_B_SUIT / IBW_SHRN_B_SUIT / IBW_FLC_B_SUIT /
  IBW_WLN_B_SUIT (MC 136030101-105). `MAJOR_CATEGORY_CODE` itself is correct.
- `FASHGRD AS MRP` - values like 'C'; real MRP is `MARA.FREE_CHAR` (DIM_PRODUCT_V2.MRP).
- `GEN_ARTICLE_DESC` = the article's own MAKTG, not the generic's; `ART_STATUS` hardcoded NULL.
- Uses raw `MARA.MATKL` (no ZART_MC override) + `SILVER.VW_ZMC_MASTER` for hierarchy.

For MAJ_CAT use `GOLD.DIM_PRODUCT_V2` ([[vbrp-gm-and-majcat-naming]]). The view is still fine for article list,
M_* garment attributes and the colour/size rationalisation maps (NEW_COLOR_DESC, NEW_SIZE_DESC).
Found when the user asked why IBW_FLC_B_SUIT (an MC) appeared as a maj-cat.
