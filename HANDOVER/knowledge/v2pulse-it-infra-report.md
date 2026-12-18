---
name: v2pulse-it-infra-report
description: 18-Dec-2026 IT > HO IT INFRA REPORT - head-office IT assets + status from the IT Asset Management portal (v2itasset), pull job, tiles, traps
metadata:
  type: project
---

Asked 18-Dec-2026: an infra report of all IT assets at the head office with their status, in the IT folder, with dashboard tiles; source = portal https://v2itasset.v2retail.com.
Portal: Node app, REST under /api. POST /api/auth/login {email,password} -> {token,user}; then Bearer. GET /api/auth/stores -> [{c,n,t}] (t = Store / Hub / Warehouse (WH) / Data Centre / Head Office); GET /api/assets?location=<code>&page=&limit=200 -> {assets,total}; GET /api/assets/stats. Head office = t 'Head Office' = only RH01 GURUGRAM (947 assets on 18-Dec). NOTE: HOxx codes are Odisha STORES, not head office.
Fields: status active/maintenance/inactive/retired; condition new/excellent/good/poor (lower case). DEPT/SUBDEPT/EMP/ADATE/SPECS (CPU|RAM|STYP|SSIZ) and "IT Asset Scan: HOST (IP)" live inside notes; OS is in vendor before " | LOC:". assigned_to/assigned_user always blank; purchase_date 81/947, warranty_expiry 185/947. Brand spelled many ways (LENOVO/Lenovo/LENAVO, 0) - normalised in _brand. Some model strings hold control characters -> stripped (_CTRL), else the xlsx export fails (IllegalCharacterError).
Build: pulse/modules/itinfra.py (InfraPack(sopchk.Pack), rows in memory, no Snowflake), page pulse/itinfra/index.html (rocards template + tile strip from the sheet list's "tiles"; a tile = ?sheet=KEY&f={"colIdx":[vals]}), route /it-infra in app.py, seed hook in sopchk.seed, worker job itinfra_pull daily:07:00 (migration 0043, table ops.itinfra_snapshot, 30 kept, failed pull stored with error and the page keeps the last good one). Library: dept IT_ADMIN > IT INFRA REPORT + links in RETAIL_OPS > FUNCTION > IT.
Settings: env.bat PULSE_ITASSET_USER / PULSE_ITASSET_PASSWORD (a portal ADMIN login was given on 18-Dec; the code only GETs). Ask IT for a dedicated read-only account and rotate the shared password.
