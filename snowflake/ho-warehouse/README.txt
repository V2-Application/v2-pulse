HO WAREHOUSE - daily data
SAP ZCRATE_RH01_FILE (read only) -> V2RETAIL.BRONZE.ZCRATE_RH01_FILE -> PULSE.V_HO_WH_INVENTORY -> B&M > HO WAREHOUSE reports

Runs on the SAP sync server (.24) since 22-Dec-2026, daily 05:15 IST, full reload. Standard loader of that server:
  loader   D:\V2_SourceCode\SNOWFLAKE\SNOWFLAKE\MASTER\sap_ZCRATE_RH01_FILE   (entry in _scaffold\tables.ps1)
  task     \SNOWFLAKE\sap_ZCRATE_RH01_FILE   (SYSTEM)
  script   C:\temp\sap_zcraterh01_daily.ps1    log  C:\temp\sap_zcraterh01_daily.log   (a good run ends with rc=0)
SAP returning no rows leaves the old data. If the upload fails after SAP answered, the table can stay empty until the next run.

Check:  select count(*), max(EXTRACT_DATE) from V2RETAIL.BRONZE.ZCRATE_RH01_FILE;
load_zcrate_rh01_file.py and PULSE.ZCRATE_RH01_FILE are the one-time load of 18-Dec-2026. No report reads them any more.
