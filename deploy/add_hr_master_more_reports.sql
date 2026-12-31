-- Run in PostgreSQL (the V2Pulse database), NOT in Snowflake.
-- HR MASTER (/hr-master), 31-Dec-2026, V64150: reports of other departments linked to subjects that showed none ("we have taken less reports
-- which are available in pulse"). As in add_hr_master_report_copies.sql, each report gets its own Retail Support copy, code rs-<original code>,
-- filed only in DEPT STRUCTURE > <department>; a dashboard is filed as a link to it. A subject with two reports gets its own folder (f > 0).
-- The subjects linked to the HR reports (offer letter, interview, BGV ..) need nothing here: those reports are Retail Support's own.
-- Not in: CASHIER SHORT REPORTS and MAJ CAT COUNTING VARIANCE (/audit-reports: its Snowflake view was missing on 31-Dec-2026), so n and f have holes.
-- Only adds: the originals and their entries stay as they are. Running it again changes nothing. Undo at the end.
begin;
create temp table want (n int, f int, dept text, subject text, ref text) on commit drop;
insert into want values
  (2, 1, '06-RETAIL FINANCE', 'GST TRACKER', '/masters/view/bd-gst-master-sheet1'),
  (3, 1, '06-RETAIL FINANCE', 'GST TRACKER', '/masters/view/bd-gst-master-document-pending'),
  (4, 2, '06-RETAIL FINANCE', 'PART TIMER PAYMENT', '/masters/view/nsou-nov-part-timer-report-details'),
  (5, 2, '06-RETAIL FINANCE', 'PART TIMER PAYMENT', '/masters/view/nsou-nov-part-timer-report-summery'),
  (6, 0, '06-RETAIL FINANCE', 'OMINI CARD DETAILS REPORT', '/reports/dynamic/a414a8cb-1762-5c86-b7d5-485eddf7c9ca'),
  (7, 3, '06-RETAIL FINANCE', 'RENT PAID REPORT WITH HOLD & RETURN DETAILS', '/masters/view/bd-rent-hold-gap-report-rent-hold'),
  (8, 3, '06-RETAIL FINANCE', 'RENT PAID REPORT WITH HOLD & RETURN DETAILS', '/masters/view/bd-rent-hold-gap-report-done'),
  (9, 0, '06-RETAIL FINANCE', 'AGREEMENT AREA SQFT VS ACT AREA SQFT GAP', 'bdsg-store'),
  (11, 0, '03-RETAIL HR', 'SAVIOUR RECEIVED VS INSTALLATION REPORT', '/masters/view/nsf-savior-machine-status-c0a942'),
  (12, 0, '07-RETAIL ADMIN', 'PAN INDIA RENOVATION TRACKER', '/masters/view/mkt-rpt-73935189-a46a-4839-b034-9bdd57f2eb3e'),
  (13, 0, '02-RETAIL PLANNING - TURNAROUND', 'SEPARATION OF BIG SIZE', 'MDM_BIG_SIZE_GAP'),
  (16, 0, '11-RETAIL MARKETING', 'MARKETING ITEM SYS VS PHY GAP', '/masters/view/mkt-rpt-dbb56a6a-0a8b-45bc-929d-e9607259903f'),
  (17, 5, '11-RETAIL MARKETING', 'MARKETING GIFT ITEM PLAN', '/masters/view/mkt-rpt-0aff3b19-9f85-4259-91e1-7aa197e23b29'),
  (18, 5, '11-RETAIL MARKETING', 'MARKETING GIFT ITEM PLAN', '/masters/view/mkt-rpt-f0cf8d7a-505b-4196-8197-8bb3b9c670c2'),
  (19, 0, '11-RETAIL MARKETING', 'NSO BTL/ATL PLAN', '/masters/view/mkt-rpt-59d51448-308e-45b6-bca9-853ff34d901e'),
  (20, 0, '11-RETAIL MARKETING', 'DISCOUNT TAG MBQ', '/masters/view/mkt-rpt-9f470451-9bd0-4154-b413-3192a5fe722b'),
  (21, 0, '11-RETAIL MARKETING', 'ANNUAL MARKETING PLAN', '/reports/dynamic/347e8cb3-2bf4-4236-8f18-d64abd67df7d'),
  (22, 0, '11-RETAIL MARKETING', 'SHORT-EXCESS GIFT ITEM REPORT', '/masters/view/mkt-rpt-069f6ed7-9fa7-4bff-b099-0f25f5d0e469'),
  (23, 0, '08-RETAIL I.T', 'NEW UPCOMING STORES BGT PLAN', '/masters/view/nsou-upcoming-store-manpower-gap'),
  (24, 0, '12-RETAIL LOGISTICS', 'HARD TAG MANAGEMENT', '/masters/view/mkt-rpt-10670409-2a67-4ca0-b35b-921bc0448a66'),
  (25, 0, '12-RETAIL LOGISTICS', '0002 DC FIX EXECUTION', '/masters/view/prja-0002-dc-project-tracker-2-deatils-7aabe24954');

create temp table place on commit drop as
select w.*, d.id dept_id, d.tree, d.path dept_path, ('31122026-0000-4000-8000-' || lpad((100 + w.f)::text, 12, '0'))::uuid own_id,
       case when w.f > 0 then ('31122026-0000-4000-8000-' || lpad((100 + w.f)::text, 12, '0'))::uuid else d.id end folder_id
  from want w
  join nav.folder a on a.tree = 'custom:retailsupport' and a.section = 'reports' and a.parent_id is null and a.name = 'DEPT STRUCTURE' and not a.is_archived
  join nav.folder d on d.parent_id = a.id and d.name = w.dept and not d.is_archived;

insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
select distinct own_id, 'reports', tree, dept_id, subject, '', dept_path || own_id || '/', 2000 + f * 10 from place where f > 0
on conflict (id) do nothing;

-- copies of the masters; the BIG SIZE GAP report opens its own copy of the big size master, on the gaps of the last day
insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns, default_sort, scope_column, sensitivity,
                        refresh_note, status, audience_roles, tags, cache_seconds, row_count, profiled_at)
select 'rs-' || m.code, m.name, 'Retail Support copy of ' || m.code || '. ' || coalesce(m.description, ''), m.layer, m.owner_dept, m.steward_name, m.source_object,
       m.columns, m.default_sort, m.scope_column, m.sensitivity, m.refresh_note, m.status, m.audience_roles, m.tags, m.cache_seconds, m.row_count, m.profiled_at
  from mst.master m where m.code in (select replace(ref, '/masters/view/', '') from want where ref like '/masters/view/%' union all select 'mdm-big-size-gap')
on conflict (code) do nothing;

insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, query_code, url, portal_code, file_path, ct_report_id,
                        status, audience_roles, tags, matrix)
select 'rs-' || r.code, r.name, 'Retail Support copy of ' || r.code || '. ' || coalesce(r.description, ''), r.layer, r.owner_dept, r.owner_name, r.kind, r.query_code,
       case when r.code = 'MDM_BIG_SIZE_GAP' then replace(replace(r.url, 'https://v2pulse.v2retail.com', ''), '/view/mdm-', '/view/rs-mdm-')
            else replace(r.url, 'https://v2pulse.v2retail.com', '') || case when r.url like '%?%' then '&' else '?' end || 'folder=' || p.folder_id end,
       r.portal_code, r.file_path, r.ct_report_id, r.status, r.audience_roles, r.tags, r.matrix
  from place p join rpt.report r on r.code = p.ref
on conflict (code) do nothing;

insert into nav.item (id, folder_id, kind, report_id, master_id, url, title, sort_order)
select ('31122026-0000-4000-9000-' || lpad((200 + p.n)::text, 12, '0'))::uuid, p.folder_id,
       case when r.id is not null then 'report' when m.id is not null then 'master' else 'link' end, r.id, m.id,
       case when b.id is not null then p.ref end, b.name, 2000 + p.n * 10
  from place p
  left join rpt.report r on r.code = 'rs-' || p.ref
  left join mst.master m on m.code = 'rs-' || replace(p.ref, '/masters/view/', '') and p.ref like '/masters/view/%'
  left join bi.report b on '/reports/dynamic/' || b.id = p.ref
 where r.id is not null or m.id is not null or b.id is not null
on conflict (id) do nothing;
commit;

-- Undo:
-- delete from nav.item where id between '31122026-0000-4000-9000-000000000201' and '31122026-0000-4000-9000-000000000225';
-- delete from nav.folder where id between '31122026-0000-4000-8000-000000000101' and '31122026-0000-4000-8000-000000000105';
-- then delete the rs- copies of the reports listed in want (rpt.report, mst.master: rs-<code>, and rs-mdm-big-size-gap).
