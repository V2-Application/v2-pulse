# Warehouse / SCM reports (WAREHOUSE department)

Build SQL, Snowflake/SAP loaders and Pulse registration scripts for the WAREHOUSE, HUB OPS, RDC OPS and SCM reports.
Repo only: nothing here is deployed to the share; the reports run as Snowflake tasks plus local Windows scheduled
tasks, and the scripts register reports/dashboards through the Pulse API.

- One folder per report (`hub-grc-report`, `rdc-prd-report`, `store-prd-report`, ...); most have an `automation/` folder.
- Pulse API client: `pulse.py` in each folder. Login via env vars `PE` (emp code) and `PP` (V2 Parivar password).
- Snowflake: key-pair auth via a local `snowflake_config.json` (copy `_shared-snowflake-automation/snowflake_config.template.json`).
- Not included: SAP ABAP sources (`sap/` folders), Excel/CSV outputs, logs, keys, configs, backups.
