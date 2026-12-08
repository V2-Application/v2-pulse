---
name: st-art-stored-src-table
description: ST-ARTICLE builds LIVE from SILVER.VW_MIS_STORE_WISE_VAR_ARTICLE by user choice - stored-table/scheduler approach was built then reversed 6-Nov; the view spills 440 GB on Small WH
metadata:
  type: project
---
6-Nov-2026: user asked for a stored daily table + Snowflake task (PULSE.ST_ART_SRC, SP_ST_ART_SRC_LOAD, TK_ST_ART_SRC_LOAD) and then said "do not schedule, just use view for rebuild, reverse the changes". All dropped; module reverted via scratchpad snap/revert.sh (needs update.bat). Do not re-propose scheduling unless asked.

Why the live build is slow (operator stats of cancelled query 01c839fa-0002-4ab6-000e-3b6e06af7942): view reads 210 Cr BRONZE.ET_STOCK_DATA rows across REF_DAYS dates (74 GB spill), joins sale+stock+PO/GRC at store x article x date (~91 Cr rows) and the final GROUP BY spilled 440 GB on AKS_WH_L (Small) - still 0 output after 59 min. Real fix = pre-aggregate in the view (owner) or a bigger warehouse (user's cost call; WH comments say size by policy).
Related: [[v2pulse-st-article-explorer]].

6-Nov later: user switched ST-ARTICLE SRC_VIEW back to V2RETAIL.SILVER.VW_MIS_ST_ARTICAL (365 cols: S_ 100, K_ 60, V_ 2, L_/D_ dropped by build; no R_/LY, no A_/U_/W_); build 1 from it took 7 min. Deploy: scratchpad artical/deploy.sh + update.bat. No stored table, no scheduler.
