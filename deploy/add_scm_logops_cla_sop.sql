set client_encoding = 'UTF8';
-- Reports > SCM (dept:WAREHOUSE) > SCM > LOG-OPS > SOP: the Logistics CLA SOP (17-Dec-2026, V64150: "add this document
-- \\10.100.102.3\dc\02-SHED-C\01-RETAIL-OPERATION\05- CLA\02-REPORTS\01-DAILY\12-SOP\01-CLA SOP\LOGISTICS-CLA- SOP_UPDATED.docx to
-- SCM > LOG-OPS > SOP"; then "its showing but not opening, only download - can we open it there").
-- A browser cannot show a Word file, so the copy under the files root (settings.files_root, \\DataCenter.v2rd.com\Python\sf-daily-exports)
-- at reports\SCM-SOP\ is kept with a PDF of it (saved from Word):
--   scm-logops-cla-sop-file  file report, the PDF (not in a folder; its access is the SOP's)
--   scm-logops-cla-sop       the library entry: a link to /api/v1/reports/scm-logops-cla-sop-file/file?inline=1, which opens the PDF
--                            in the browser's own viewer (reports.report_file, inline=1); the viewer has its own download / print.
-- A new version of the SOP: save it as PDF over LOGISTICS-CLA- SOP_UPDATED.pdf there (same name). Idempotent; run at start-up
-- (seed.DEPLOY_FOLDER_SQL).
do $$
declare
  fid  uuid;
  rid  uuid;
begin
  select f.id into fid
    from nav.folder f
    join nav.folder lo on lo.id = f.parent_id
    join nav.folder sc on sc.id = lo.parent_id
   where f.tree = 'dept:WAREHOUSE' and f.section = 'reports' and upper(btrim(f.name)) = 'SOP' and not f.is_archived
     and lo.name = 'LOG-OPS' and not lo.is_archived and sc.name = 'SCM' and sc.parent_id is null and not sc.is_archived
   order by f.created_at limit 1;
  if fid is null then raise exception 'SCM > LOG-OPS > SOP not found'; end if;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, file_path, audience_roles, tags)
  values ('scm-logops-cla-sop-file', 'LOGISTICS CLA SOP (PDF)',
          'The PDF of LOGISTICS-CLA- SOP_UPDATED.docx, opened by the LOGISTICS CLA SOP entry in SCM > LOG-OPS > SOP.',
          'department', 'WAREHOUSE', 'SCM Logistics', 'file', 'reports\SCM-SOP\LOGISTICS-CLA- SOP_UPDATED.pdf', '{}'::text[],
          array['SCM', 'LOGISTICS', 'SOP', 'CLA']::text[])
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind,
    file_path = excluded.file_path, tags = excluded.tags;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags)
  values ('scm-logops-cla-sop', 'LOGISTICS CLA SOP',
          'The Logistics CLA SOP (LOGISTICS-CLA- SOP_UPDATED.docx, from the DC share 05- CLA > 12-SOP > 01-CLA SOP). Opens in the browser.',
          'department', 'WAREHOUSE', 'SCM Logistics', 'link', '/api/v1/reports/scm-logops-cla-sop-file/file?inline=1', '{}'::text[],
          array['SCM', 'LOGISTICS', 'SOP', 'CLA']::text[])
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind,
    url = excluded.url, file_path = null, tags = excluded.tags
  returning id into rid;
  if not exists (select 1 from nav.item i where i.report_id = rid and i.folder_id = fid) then
    insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, 10);
  end if;
end $$;

-- Undo:
-- delete from nav.item where report_id = (select id from rpt.report where code = 'scm-logops-cla-sop');
-- delete from rpt.report where code in ('scm-logops-cla-sop', 'scm-logops-cla-sop-file');
