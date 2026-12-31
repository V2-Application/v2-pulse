set client_encoding = 'UTF8';
-- Run in PostgreSQL (the V2Pulse database), NOT in Snowflake, AFTER the code is live: the one-liner pages must exist (pulse/modules/rs_master_oneliner.py).
-- Reports > Retail Support > MASTER, 31-Dec-2026, V64150 ("i need a copy of each master inside this folder / also prepare the one-liner also"):
-- the 51 masters linked on KRA - ALL DEPARTMENTS (MASTER RPT), each with its own Retail Support copy, code rs-<original code> (42 masters, 9 reports),
-- and a "<NAME> - ONE LINER" next to it, code rs-<original code>-one-liner. As in add_hr_master_report_copies.sql: a copy reads the same data as its
-- original and keeps its name and audience; the originals and their entries elsewhere are not touched. The KRA links then open the copies.
-- NOTE: a department's master becomes visible to everybody who sees Retail Support, unless it has an audience of its own (the HR ones have).
-- RUN on the live library on 31-Dec-2026; then sorted into department folders by add_rs_master_dept_folders.sql.
-- Only adds; running it again changes nothing. Later changes to an original's columns do not reach its copy. Undo at the end.
begin;
create temp table want_m (code text, ol text) on commit drop;
insert into want_m values
  ('admin-ac-master-pan-india-store', '/rs-master-oneliner/admin-ac-master-pan-india-store'),
  ('admin-air-curtain-master', '/rs-master-oneliner/admin-air-curtain-master'),
  ('admin-cctv-master', '/rs-master-oneliner/admin-cctv-master'),
  ('admin-dg-master', '/rs-master-oneliner/admin-dg-master'),
  ('admin-electricity-load-master', '/rs-master-oneliner/admin-electricity-load-master'),
  ('admin-light-master', '/rs-master-oneliner/admin-light-master'),
  ('admin-servo-master', '/rs-master-oneliner/admin-servo-master'),
  ('admin-ups-master', '/rs-master-oneliner/admin-ups-master'),
  ('bd-broker-master-contact-details-contact-details', '/rs-master-oneliner/bd-broker-master-contact-details-contact-details'),
  ('bd-gst-master-sheet1', '/rs-master-oneliner/bd-gst-master-sheet1'),
  ('bd-landlord-master-mou-sent', '/rs-master-oneliner/bd-landlord-master-mou-sent'),
  ('bd-lease-agreement-master-done', '/rs-master-oneliner/bd-lease-agreement-master-done'),
  ('bd-master-sheet-site-wise-ldd', '/rs-master-oneliner/bd-master-sheet-site-wise-ldd'),
  ('bd-measurement-master-opened-str', '/rs-master-oneliner/bd-measurement-master-opened-str'),
  ('bd-pan-india-rent-master-rent-master', '/rs-master-oneliner/bd-pan-india-rent-master-rent-master'),
  ('bd-pan-india-target-location-master-str-wise', '/rs-master-oneliner/bd-pan-india-target-location-master-str-wise'),
  ('bd-rent-hold-master-done', '/rs-master-oneliner/bd-rent-hold-master-done'),
  ('bd-supplementary-master-new-working', '/rs-master-oneliner/bd-supplementary-master-new-working'),
  ('bdu-agreement-master-mou-done', '/rs-master-oneliner/bdu-agreement-master-mou-done'),
  ('bdu-agreement-master-opened-store', '/rs-master-oneliner/bdu-agreement-master-opened-store'),
  ('bdu-electricity-connection-master-done', '/rs-master-oneliner/bdu-electricity-connection-master-done'),
  ('bdu-landlord-master-details', '/rs-master-oneliner/bdu-landlord-master-details'),
  ('bdu-mou-master-report-opened-str', '/rs-master-oneliner/bdu-mou-master-report-opened-str'),
  ('fi-cash-journal', '/rs-master-oneliner/fi-cash-journal'),
  ('fi-cost-center', '/rs-master-oneliner/fi-cost-center'),
  ('hr-employee-master', '/rs-master-oneliner/hr-employee-master'),
  ('hr-seatmst-store-detail', '/rs-master-oneliner/hr-seatmst-store-detail'),
  ('hr-store-location', '/rs-master-oneliner/hr-store-location'),
  ('hub-mst-store-tagging', '/rs-master-oneliner/hub-mst-store-tagging'),
  ('hub-mst-vehicle-journey', '/rs-master-oneliner/hub-mst-vehicle-journey'),
  ('lp-bgt_vs_act_sis_master', '/rs-master-oneliner/lp-bgt_vs_act_sis_master'),
  ('lp-part_timer_bgt_master', '/rs-master-oneliner/lp-part_timer_bgt_master'),
  ('lp-petro_card_master', '/rs-master-oneliner/lp-petro_card_master'),
  ('lp-scrap_rate_master', '/rs-master-oneliner/lp-scrap_rate_master'),
  ('lp-sensormatic_working_or_not_working_master', '/rs-master-oneliner/lp-sensormatic_working_or_not_working_master'),
  ('lp-stock_take_schdule_master', '/rs-master-oneliner/lp-stock_take_schdule_master'),
  ('mkt-aop-fy27-master', '/rs-master-oneliner/mkt-aop-fy27-master'),
  ('mkt-rpt-340a7beb-fa23-47c4-8c68-4aac0e34c9b3', '/rs-master-oneliner/mkt-rpt-340a7beb-fa23-47c4-8c68-4aac0e34c9b3'),
  ('mkt-rpt-f5783b8d-0a4d-4d2b-ae5c-670099048cdb', '/rs-master-oneliner/mkt-rpt-f5783b8d-0a4d-4d2b-ae5c-670099048cdb'),
  ('planogram2-st-bom', '/rs-master-oneliner/planogram2-st-bom'),
  ('storage-location', '/rs-master-oneliner/storage-location'),
  ('store-div-fixture', '/rs-master-oneliner/store-div-fixture');
create temp table want_r (code text, ol text) on commit drop;
insert into want_r values
  ('alc-disp-master', '/rs-master-oneliner/alc-disp-master'),
  ('alc-store-master', '/rs-master-oneliner/alc-store-master'),
  ('pln-m-st-floor', '/rs-master-oneliner/pln-m-st-floor'),
  ('pln-m-sp-floor-div', '/rs-master-oneliner/pln-m-sp-floor-div'),
  ('pln-m-st-month-disp', '/rs-master-oneliner/pln-m-st-month-disp'),
  ('uan-master', '/rs-master-oneliner/uan-master'),
  ('esic-master', '/rs-master-oneliner/esic-master'),
  ('bankshort-store-master', '/rs-master-oneliner/bankshort-store-master'),
  ('scm-rdc-hub-st-master', '/scm-oneliner/scm-rdc-hub-st-master');
create temp table dst on commit drop as
select id from nav.folder where tree = 'custom:retailsupport' and section = 'reports' and parent_id is null and name = 'MASTER' and not is_archived;

insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns, default_sort, scope_column, sensitivity,
                        refresh_note, status, audience_roles, tags, cache_seconds, row_count, profiled_at)
select 'rs-' || m.code, m.name, 'Retail Support copy of ' || m.code || '. ' || m.description, m.layer, m.owner_dept, m.steward_name, m.source_object, m.columns,
       m.default_sort, m.scope_column, m.sensitivity, m.refresh_note, m.status, m.audience_roles, m.tags, m.cache_seconds, m.row_count, m.profiled_at
from want_m w join mst.master m on m.code = w.code
on conflict (code) do nothing;

insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, query_code, url, portal_code, file_path, ct_report_id,
                        status, audience_roles, tags, matrix)
select 'rs-' || r.code, r.name, 'Retail Support copy of ' || r.code || '. ' || r.description, r.layer, r.owner_dept, r.owner_name, r.kind, r.query_code,
       case when r.url is not null then replace(r.url, 'https://v2pulse.v2retail.com', '') || case when r.url like '%?%' then '&' else '?' end || 'folder=' || d.id end,
       r.portal_code, r.file_path, r.ct_report_id, r.status, r.audience_roles, r.tags, 'report_detail'
from want_r w join rpt.report r on r.code = w.code cross join dst d
on conflict (code) do nothing;

-- the one-liners: the audience of the master
insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, status, audience_roles, tags, matrix)
select 'rs-' || x.code || '-one-liner', upper(x.name) || ' - ONE LINER', 'One liner of ' || x.name || ': KPI cards, charts and a summary by group and store, all following the filters.',
       'department', 'RETAIL_OPS', 'Retail Support', 'link', x.ol, 'live', x.audience_roles, array['Retail Support', 'MASTER', 'one liner'], 'report_one'
from (select w.code, w.ol, m.name, m.audience_roles from want_m w join mst.master m on m.code = w.code
      union all select w.code, w.ol, r.name, r.audience_roles from want_r w join rpt.report r on r.code = w.code) x
on conflict (code) do nothing;

-- the folder: by name, each one-liner just before its master (HR MASTER stays first, at 10)
create temp table entry on commit drop as
select x.*, 100 + 10 * row_number() over (order by upper(x.name), x.code) n
from (select w.code, c.name, c.id mid, null::uuid rid from want_m w join mst.master c on c.code = 'rs-' || w.code
      union all select w.code, c.name, null::uuid, c.id from want_r w join rpt.report c on c.code = 'rs-' || w.code) x;
insert into nav.item (folder_id, kind, master_id, sort_order)
select d.id, 'master', e.mid, e.n from entry e cross join dst d
where e.mid is not null and not exists (select 1 from nav.item i where i.master_id = e.mid);
insert into nav.item (folder_id, kind, report_id, sort_order)
select d.id, 'report', e.rid, e.n from entry e cross join dst d
where e.rid is not null and not exists (select 1 from nav.item i where i.report_id = e.rid);
insert into nav.item (folder_id, kind, report_id, sort_order)
select d.id, 'report', o.id, e.n - 5 from entry e join rpt.report o on o.code = 'rs-' || e.code || '-one-liner' cross join dst d
where not exists (select 1 from nav.item i where i.report_id = o.id);

do $$
begin
  if (select count(*) from dst) <> 1
     or (select count(*) from nav.item i join mst.master c on c.id = i.master_id join want_m w on c.code = 'rs-' || w.code) <> 42
     or (select count(*) from nav.item i join rpt.report c on c.id = i.report_id join want_r w on c.code = 'rs-' || w.code) <> 9
     or (select count(*) from nav.item i join rpt.report c on c.id = i.report_id
         join (select code from want_m union all select code from want_r) w on c.code = 'rs-' || w.code || '-one-liner') <> 51 then
    raise exception 'the MASTER folder or a master was not found: nothing changed';
  end if;
end $$;
commit;
-- Undo: with d as (select id from nav.folder where tree = 'custom:retailsupport' and parent_id is null and name = 'MASTER')
--   delete from nav.item i using d where i.sort_order > 100;  then delete the rs-<code> masters and reports listed above
--   and the rs-<code>-one-liner reports. Not rs-bdu-broker-master-..: that one belongs to add_hr_master_report_copies.sql.
