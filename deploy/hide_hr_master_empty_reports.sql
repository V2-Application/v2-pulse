-- Run in PostgreSQL (the V2Pulse database), NOT in Snowflake.
-- HR MASTER (/hr-master), 31-Dec-2026, V64150: the 20 linked reports that showed no data are hidden in Retail Support > DEPT STRUCTURE (user).
-- Nothing is deleted: the 29 entries move to an archived (hidden) folder, 4 folders left empty are archived, the 8 rs- copies are retired.
-- The original reports and their entries in other departments are not touched. The links on the page are left out by EMPTY in pulse/modules/hrmaster.py.
-- To bring them back: deploy/unhide_hr_master_empty_reports.sql, and take the reports out of EMPTY.
begin;
insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order, is_archived)
select '31122026-0000-4000-8000-000000000999', 'reports', d.tree, d.id, 'HIDDEN - EMPTY REPORTS', 'Reports with no data, hidden 31-Dec-2026', d.path || '31122026-0000-4000-8000-000000000999/', 9999, true
  from nav.folder d where d.tree = 'custom:retailsupport' and d.section = 'reports' and d.parent_id is null and d.name = 'DEPT STRUCTURE' and not d.is_archived
on conflict (id) do nothing;
create temp table hide_item (id uuid, folder_id uuid) on commit drop;
insert into hide_item values
  ('29122026-0000-4000-8000-000000000003', '0bb5bf0b-9bd2-4b48-a59d-5cea98a8f542'),   -- 06-RETAIL FINANCE: Banking short — Store Wise
  ('29122026-0000-4000-8000-000000000004', '0bb5bf0b-9bd2-4b48-a59d-5cea98a8f542'),   -- 06-RETAIL FINANCE: CASH SALES NOT POSTED
  ('29122026-0000-4000-8000-000000000005', '0bb5bf0b-9bd2-4b48-a59d-5cea98a8f542'),   -- 06-RETAIL FINANCE: Rent report
  ('29122026-0000-4000-8000-000000000008', '0bb5bf0b-9bd2-4b48-a59d-5cea98a8f542'),   -- 06-RETAIL FINANCE: 3.1-AXAPTA VS SAP-SALE-RPT
  ('29122026-0000-4000-8000-000000000009', '0bb5bf0b-9bd2-4b48-a59d-5cea98a8f542'),   -- 06-RETAIL FINANCE: 3.2-MOP VS SAP-SALE-RPT
  ('29122026-0000-4000-8000-000000000010', '0bb5bf0b-9bd2-4b48-a59d-5cea98a8f542'),   -- 06-RETAIL FINANCE: 3.2-MOP VS SAP-SALE-RPT - GAPS ONLY
  ('29122026-0000-4000-8000-000000000011', '0bb5bf0b-9bd2-4b48-a59d-5cea98a8f542'),   -- 06-RETAIL FINANCE: 3.1-AXAPTA VS SAP-SALE-RPT - GAPS ONLY
  ('29122026-0000-4000-8000-000000000018', '0bb5bf0b-9bd2-4b48-a59d-5cea98a8f542'),   -- 06-RETAIL FINANCE: Annual manpower cost — Store one liner
  ('29122026-0000-4000-8000-000000000019', '0bb5bf0b-9bd2-4b48-a59d-5cea98a8f542'),   -- 06-RETAIL FINANCE: Annual manpower cost — dashboard
  ('29122026-0000-4000-8000-000000000064', 'b6bc8804-82d4-4512-8a54-292f4576c930'),   -- 07-RETAIL ADMIN: LDD GAP REPORT
  ('29122026-0000-4000-8000-000000000087', '0dcfac8b-4422-4e10-8de1-5814d682fb82'),   -- 10-RETAIL ALLOCATION: Inst vs Bgt Fix — Store summary (one-liner)
  ('29122026-0000-4000-8000-000000000088', '0dcfac8b-4422-4e10-8de1-5814d682fb82'),   -- 10-RETAIL ALLOCATION: Inst vs Bgt Fix — Store x Floor x Sub-division
  ('29122026-0000-4000-8000-000000000092', '0dcfac8b-4422-4e10-8de1-5814d682fb82'),   -- 10-RETAIL ALLOCATION: PROC-GRT VS CO-SHORT
  ('29122026-0000-4000-8000-000000000104', '8a007c1e-4dcb-4628-a55f-5b947e0c0cdd'),   -- 09-RETAIL INVENTORY: Carry Bag Consumption
  ('29122026-0000-4000-8000-000000000117', '6eb4f97c-dcdc-499e-8226-4fdf28e23b64'),   -- 12-RETAIL LOGISTICS: V01 > 1 DAY'S — Store wise
  ('29122026-0000-4000-8000-000000000124', '6eb4f97c-dcdc-499e-8226-4fdf28e23b64'),   -- 12-RETAIL LOGISTICS: BARCODE ISSUE - POS NOT SCAN ARTICLE (BILLING)
  ('29122026-0000-4000-8000-000000000125', '6eb4f97c-dcdc-499e-8226-4fdf28e23b64'),   -- 12-RETAIL LOGISTICS: V01 TO 0001 TRANSFER — Store wise
  ('29122026-0000-4000-8000-000000000127', '6eb4f97c-dcdc-499e-8226-4fdf28e23b64'),   -- 12-RETAIL LOGISTICS: BARCODE ISSUE - WRONG BARCODE (WBC)
  ('29122026-0000-4000-8000-000000000128', '6eb4f97c-dcdc-499e-8226-4fdf28e23b64'),   -- 12-RETAIL LOGISTICS: BARCODE ISSUE - NON BARCODE (NBC)
  ('29122026-0000-4000-8000-000000000131', '6eb4f97c-dcdc-499e-8226-4fdf28e23b64'),   -- 12-RETAIL LOGISTICS: 0017 STOCK — Store wise
  ('31122026-0000-4000-9000-000000000005', '31122026-0000-4000-8000-000000000003'),   -- MOP RECONCILIATION: 3.2-MOP VS SAP-SALE-RPT
  ('31122026-0000-4000-9000-000000000006', '31122026-0000-4000-8000-000000000003'),   -- MOP RECONCILIATION: 3.2-MOP VS SAP-SALE-RPT - GAPS ONLY
  ('31122026-0000-4000-9000-000000000007', '31122026-0000-4000-8000-000000000004'),   -- SAP VS RXL (AXEPTA) RECO: 3.1-AXAPTA VS SAP-SALE-RPT
  ('31122026-0000-4000-9000-000000000008', '31122026-0000-4000-8000-000000000004'),   -- SAP VS RXL (AXEPTA) RECO: 3.1-AXAPTA VS SAP-SALE-RPT - GAPS ONLY
  ('31122026-0000-4000-9000-000000000013', '31122026-0000-4000-8000-000000000007'),   -- MANPOWER COST GAP REPORT: Annual manpower cost — Store one liner
  ('31122026-0000-4000-9000-000000000014', '31122026-0000-4000-8000-000000000007'),   -- MANPOWER COST GAP REPORT: Annual manpower cost — dashboard
  ('31122026-0000-4000-9000-000000000082', '31122026-0000-4000-8000-000000000040'),   -- LDD TRACKER: LDD GAP REPORT
  ('31122026-0000-4000-9000-000000000099', '31122026-0000-4000-8000-000000000049'),   -- INSTALED FIXTURE VS BGT FIX: Inst vs Bgt Fix — Store summary (one-liner)
  ('31122026-0000-4000-9000-000000000100', '31122026-0000-4000-8000-000000000049')   -- INSTALED FIXTURE VS BGT FIX: Inst vs Bgt Fix — Store x Floor x Sub-division
;
update nav.item i set folder_id = '31122026-0000-4000-8000-000000000999' from hide_item h where i.id = h.id and i.folder_id = h.folder_id;
update nav.folder set is_archived = true where id in ('31122026-0000-4000-8000-000000000003', '31122026-0000-4000-8000-000000000004', '31122026-0000-4000-8000-000000000007', '31122026-0000-4000-8000-000000000049');   -- MOP RECONCILIATION, SAP VS RXL (AXEPTA) RECO, MANPOWER COST GAP REPORT, INSTALED FIXTURE VS BGT FIX
update rpt.report set status = 'deprecated' where code in ('rs-alc-cm05', 'rs-bankshort-store-wise', 'rs-bci-billing', 'rs-bci-nbc', 'rs-bci-wbc', 'rs-rocard-stock0017-store', 'rs-rocard-v01-store', 'rs-rocard-v01prod-store') and description like 'Retail Support copy of %';
do $$ begin
  if (select count(*) from nav.item where folder_id = '31122026-0000-4000-8000-000000000999') <> 29 or exists (select 1 from nav.item where folder_id in ('31122026-0000-4000-8000-000000000003', '31122026-0000-4000-8000-000000000004', '31122026-0000-4000-8000-000000000007', '31122026-0000-4000-8000-000000000049')) then
    raise exception 'entries not as expected: nothing changed'; end if;
end $$;
commit;
