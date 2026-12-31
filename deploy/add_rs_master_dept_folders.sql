set client_encoding = 'UTF8';
-- Run in PostgreSQL (the V2Pulse database), NOT in Snowflake, after add_rs_master_folder_copies.sql.
-- Reports > Retail Support > MASTER, 31-Dec-2026, V64150 ("create folders under the master each department wise report distribute"):
-- 9 department folders, and each master with its one-liner moved from MASTER into the folder of its department (HR MASTER goes to HR).
-- Entries are moved, not copied; nothing outside MASTER is touched; running it again changes nothing. Undo at the end.
begin;
create temp table want (dept text, n int, code text) on commit drop;
insert into want values
  ('HR', 10, 'hr-master'),
  ('HR', 10, 'hr-employee-master'),
  ('HR', 10, 'hr-seatmst-store-detail'),
  ('HR', 10, 'hr-store-location'),
  ('HR', 10, 'uan-master'),
  ('HR', 10, 'esic-master'),
  ('PLANNING', 20, 'planogram2-st-bom'),
  ('PLANNING', 20, 'store-div-fixture'),
  ('PLANNING', 20, 'pln-m-st-floor'),
  ('PLANNING', 20, 'pln-m-sp-floor-div'),
  ('PLANNING', 20, 'pln-m-st-month-disp'),
  ('ALLOCATION', 30, 'alc-disp-master'),
  ('ALLOCATION', 30, 'alc-store-master'),
  ('ADMIN', 40, 'admin-ac-master-pan-india-store'),
  ('ADMIN', 40, 'admin-air-curtain-master'),
  ('ADMIN', 40, 'admin-cctv-master'),
  ('ADMIN', 40, 'admin-dg-master'),
  ('ADMIN', 40, 'admin-electricity-load-master'),
  ('ADMIN', 40, 'admin-light-master'),
  ('ADMIN', 40, 'admin-servo-master'),
  ('ADMIN', 40, 'admin-ups-master'),
  ('BUSINESS DEVELOPMENT', 50, 'bd-broker-master-contact-details-contact-details'),
  ('BUSINESS DEVELOPMENT', 50, 'bd-gst-master-sheet1'),
  ('BUSINESS DEVELOPMENT', 50, 'bd-landlord-master-mou-sent'),
  ('BUSINESS DEVELOPMENT', 50, 'bd-lease-agreement-master-done'),
  ('BUSINESS DEVELOPMENT', 50, 'bd-master-sheet-site-wise-ldd'),
  ('BUSINESS DEVELOPMENT', 50, 'bd-measurement-master-opened-str'),
  ('BUSINESS DEVELOPMENT', 50, 'bd-pan-india-rent-master-rent-master'),
  ('BUSINESS DEVELOPMENT', 50, 'bd-pan-india-target-location-master-str-wise'),
  ('BUSINESS DEVELOPMENT', 50, 'bd-rent-hold-master-done'),
  ('BUSINESS DEVELOPMENT', 50, 'bd-supplementary-master-new-working'),
  ('BUSINESS DEVELOPMENT', 50, 'bdu-agreement-master-mou-done'),
  ('BUSINESS DEVELOPMENT', 50, 'bdu-agreement-master-opened-store'),
  ('BUSINESS DEVELOPMENT', 50, 'bdu-electricity-connection-master-done'),
  ('BUSINESS DEVELOPMENT', 50, 'bdu-landlord-master-details'),
  ('BUSINESS DEVELOPMENT', 50, 'bdu-mou-master-report-opened-str'),
  ('LOGISTICS', 60, 'hub-mst-store-tagging'),
  ('LOGISTICS', 60, 'hub-mst-vehicle-journey'),
  ('LOGISTICS', 60, 'storage-location'),
  ('LOGISTICS', 60, 'scm-rdc-hub-st-master'),
  ('FINANCE', 70, 'fi-cash-journal'),
  ('FINANCE', 70, 'fi-cost-center'),
  ('FINANCE', 70, 'bankshort-store-master'),
  ('AUDIT', 80, 'lp-bgt_vs_act_sis_master'),
  ('AUDIT', 80, 'lp-part_timer_bgt_master'),
  ('AUDIT', 80, 'lp-petro_card_master'),
  ('AUDIT', 80, 'lp-scrap_rate_master'),
  ('AUDIT', 80, 'lp-sensormatic_working_or_not_working_master'),
  ('AUDIT', 80, 'lp-stock_take_schdule_master'),
  ('MARKETING', 90, 'mkt-aop-fy27-master'),
  ('MARKETING', 90, 'mkt-rpt-340a7beb-fa23-47c4-8c68-4aac0e34c9b3'),
  ('MARKETING', 90, 'mkt-rpt-f5783b8d-0a4d-4d2b-ae5c-670099048cdb');
create temp table top on commit drop as
select id, path from nav.folder where tree = 'custom:retailsupport' and section = 'reports' and parent_id is null and name = 'MASTER' and not is_archived;
insert into nav.folder (id, tree, section, parent_id, name, sort_order, path)
select x.id, 'custom:retailsupport', 'reports', t.id, x.dept, x.n, t.path || x.id || '/'
from (select gen_random_uuid() id, dept, n from (select distinct dept, n from want) y) x cross join top t
where not exists (select 1 from nav.folder f where f.parent_id = t.id and lower(f.name) = lower(x.dept) and not f.is_archived);
create temp table dst on commit drop as
select w.code, f.id from want w join top t on true join nav.folder f on f.parent_id = t.id and f.name = w.dept and not f.is_archived;

update nav.item i set folder_id = d.id from dst d, top t, mst.master m
where i.folder_id = t.id and m.id = i.master_id and m.code = 'rs-' || d.code;
update nav.item i set folder_id = d.id from dst d, top t, rpt.report r
where i.folder_id = t.id and r.id = i.report_id and r.code in ('rs-' || d.code, 'rs-' || d.code || '-one-liner');
-- the reports that open with a folder path show their own department folder
update rpt.report r set url = replace(r.url, 'folder=' || t.id, 'folder=' || d.id), updated_at = now() from dst d, top t
where r.code = 'rs-' || d.code and r.url like '%folder=' || t.id;

do $$
begin
  if (select count(*) from top) <> 1 or (select count(*) from dst) <> 52
     or (select count(*) from nav.item i join (select distinct id from dst) d on d.id = i.folder_id) <> 103 then
    raise exception 'not every master or one-liner reached its folder: nothing changed';
  end if;
end $$;
commit;
-- Undo: set folder_id of the items in these 9 folders back to the MASTER folder, replace the folder id in the rs- report addresses the same way,
--   then set is_archived = true on the 9 empty folders.
