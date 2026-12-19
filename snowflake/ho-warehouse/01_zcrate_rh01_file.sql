-- HO WAREHOUSE (18-Dec-2026, Udit Malik): copy of SAP table ZCRATE_RH01_FILE (SE16; warehouse SDC, plant RH01,
-- storage type H01): one row per file / crate / bin / material. Loaded by load_zcrate_rh01_file.py (RFC_READ_TABLE
-- through sap-api.v2retail.net, read only) - a full replace on every run.
-- Until the SAP sync (.24 server, BRONZE) carries this table, re-run the loader to refresh. Once BRONZE.ZCRATE_RH01_FILE
-- exists, point V_HO_WH_INVENTORY at it and drop this table.
-- Run as DATA_PLATFORM_ADMIN. The schema's future grants give PULSE_SVC_ROLE select.
create table if not exists V2RETAIL.PULSE.ZCRATE_RH01_FILE (
  MANDT      varchar(3),
  LGNUM      varchar(3),     -- warehouse number (SDC)
  WERKS      varchar(4),     -- plant (RH01)
  IM_FILE    varchar(30),    -- file no., e.g. SJ-PRT-001
  CRATE      varchar(20),
  LGPLA      varchar(10),    -- storage bin, e.g. F-SM-01-D5
  MATNR      varchar(40),    -- material, SAP form with leading zeros
  LGTYP      varchar(3),     -- storage type (H01)
  ERDAT      date,
  ERNAM      varchar(12),
  UZEIT      varchar(6),     -- HHMMSS
  LOADED_AT  timestamp_ntz   -- IST, when the loader copied it from SAP
);
