---
name: werks-includes-dcs-zone-na
description: "WERKS/ST_CD in sale & stock tables includes DCs, hubs, plants and head offices — they carry ZONE 'NA' and hold most of the 0001 stock"
metadata: 
  type: reference
  modified: 2026-09-21T09:31:58.586Z
---

Any store-level pull keyed on `WERKS` / `ST_CD` (VBRP, ET_STOCK_DATA, INV_*) silently includes
**non-selling locations**. They have no sale but dominate stock, so a "store x maj-cat" report that
does not exclude them is wrong on every stock column.

Measured 2026-09-20, all maj-cats, `LGORT='0001'`: shop estate **48.4 mn units**, non-selling
locations **50.9 mn units** — `DH24` (FRKH-NGR-RDC) alone holds **37.9 mn**.

**How to tell them apart:** `GOLD.DIM_STORE_V2.STORE_TYPE` — `STORE` vs `DC` / `HUB` / `PLANT` /
`OFFICE-NEW` / `OFFICE-OLD`; fall back to `BRONZE.STORE_PLANT_MASTER_DV2.ST_TYP`. By code prefix it
lines up exactly: `D*` = DC/HUB/PLANT, `R*` = head office, `STD1` = test, `H*` and `U*` = stores.

**`ZONE` traps in `DIM_STORE_V2`:** the value `'NA'` is a real string, not NULL, so `NVL`/`COALESCE`
will not catch it. It covers both the DCs above **and** newer stores not yet mapped to a zone
(~37 active + 10 upcoming). Relabel `ZONE IN ('NA','?','')` as UNASSIGNED and keep `STORE_TYPE`
alongside, or zone totals silently lose the new-store estate.

Learned building the all-maj-cat store x maj-cat sale+stock report (2026-09-21); see
[[vbrp-gm-and-majcat-naming]] for the gen-article join that the same report needs.
