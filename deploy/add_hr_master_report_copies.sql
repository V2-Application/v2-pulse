-- Run in PostgreSQL (the V2Pulse database), NOT in Snowflake.
-- HR MASTER (/hr-master), 31-Dec-2026, V64150: 24 reports get their own copy for Retail Support > DEPT STRUCTURE, code rs-<original code>
-- (10 masters, 14 reports). A copy reads the same data as its original, keeps its name and audience, and is filed only in Retail Support,
-- so its page shows the Retail Support path. The entries of deploy/copy_hr_master_reports_to_sub_dept.sql (n = the entry's number)
-- are pointed at the copies; the originals and their entries in other departments are not touched.
-- A copy of a separate page (/ro-card/.., /mis/..) carries ?folder=, which theme/assist.js shows as the path.
-- Running it again changes nothing. Later changes to an original's columns do not reach its copy.
-- Undo: point the entries back (kind, report_id / master_id / url of the original), then delete the rs- copies.
begin;
create temp table want_m (n int, code text) on commit drop;
insert into want_m values
  (17, 'pln-gl-wise-working-sheet'),
  (20, 'admin-gap-rpt-power-sep-2026-power-fuel'),
  (36, 'prj-refurbishment-routing-as-per-ram-s-routing'),
  (39, 'admin-dg-daily-detail'),
  (40, 'admin-dg-gap-last-year'),
  (55, 'admin-dg-gap-checklist'),
  (58, 'admin-elec-gap-load-sanction-vs-act'),
  (69, 'bdu-broker-master-contact-details-contact-details'),
  (105, 'prj-excess-nt-grt-gap-report-summary'),
  (134, 'nsou-pan-india-dc-binning-report');
create temp table want_r (n int, code text) on commit drop;
insert into want_r values
  (3, 'bankshort-store-wise'),
  (59, 'eyn-elec'),
  (92, 'alc-cm05'),
  (93, 'alc-st-stk-vs-mis-st-stk-rpt'),
  (94, 'alc-st01'),
  (111, 'hr-seat-bgt-vs-act-one-liner'),
  (117, 'rocard-v01-store'),
  (123, 'opsd-dc'),
  (124, 'bci-billing'),
  (125, 'rocard-v01prod-store'),
  (126, 'sopchk-ironing'),
  (127, 'bci-wbc'),
  (128, 'bci-nbc'),
  (131, 'rocard-stock0017-store');

insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns, default_sort, scope_column, sensitivity,
                        refresh_note, status, audience_roles, tags, cache_seconds, row_count, profiled_at)
select 'rs-' || m.code, m.name, 'Retail Support copy of ' || m.code || '. ' || m.description, m.layer, m.owner_dept, m.steward_name, m.source_object, m.columns,
       m.default_sort, m.scope_column, m.sensitivity, m.refresh_note, m.status, m.audience_roles, m.tags, m.cache_seconds, m.row_count, m.profiled_at
from want_m w join mst.master m on m.code = w.code
on conflict (code) do nothing;

insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, query_code, url, portal_code, file_path, ct_report_id,
                        status, audience_roles, tags, matrix)
select 'rs-' || r.code, r.name, 'Retail Support copy of ' || r.code || '. ' || r.description, r.layer, r.owner_dept, r.owner_name, r.kind, r.query_code,
       case when r.url is not null then replace(r.url, 'https://v2pulse.v2retail.com', '') || case when r.url like '%?%' then '&' else '?' end || 'folder=' || i.folder_id end,
       r.portal_code, r.file_path, r.ct_report_id, r.status, r.audience_roles, r.tags, r.matrix
from want_r w join rpt.report r on r.code = w.code join nav.item i on i.id = ('29122026-0000-4000-8000-' || lpad(w.n::text, 12, '0'))::uuid
on conflict (code) do nothing;

update nav.item i set kind = 'master', master_id = c.id, report_id = null, url = null, title = null
from want_m w join mst.master c on c.code = 'rs-' || w.code
where i.id = ('29122026-0000-4000-8000-' || lpad(w.n::text, 12, '0'))::uuid and i.master_id is distinct from c.id;

update nav.item i set report_id = c.id
from want_r w join rpt.report c on c.code = 'rs-' || w.code
where i.id = ('29122026-0000-4000-8000-' || lpad(w.n::text, 12, '0'))::uuid and i.report_id is distinct from c.id;

do $$
begin
  if (select count(*) from nav.item i join want_m w on i.id = ('29122026-0000-4000-8000-' || lpad(w.n::text, 12, '0'))::uuid
      join mst.master c on c.id = i.master_id and c.code = 'rs-' || w.code) <> 10
     or (select count(*) from nav.item i join want_r w on i.id = ('29122026-0000-4000-8000-' || lpad(w.n::text, 12, '0'))::uuid
      join rpt.report c on c.id = i.report_id and c.code = 'rs-' || w.code) <> 14 then
    raise exception 'a report or a folder entry was not found: nothing changed';
  end if;
end $$;
commit;
