set client_encoding = 'UTF8';
-- Reports > SCM (dept:WAREHOUSE) > SCM > LOG-OPS > MASTER > VEHICLE PAPER DETAILS (23-Dec-2026, V64150: "i need all these folders and
-- data in v2pulse ... create a folder as VEHICLE PAPER DETAILS ... all these folders and datas will be in the cloudflare just hyperlink
-- them to the belongs folders"). The 9 folders of the Logistics share ...\05-MASTER REPORT\03-VEHICLE PAPER DETAILS become its
-- sub-folders, in the share's order; each holds one entry that opens that folder's files (/scm-vehicle-papers?f=NN,
-- pulse/modules/scm_vehpaper.py), every file with an Open link to its copy in Cloudflare R2 (bucket scm, vehicle-paper-details/).
-- Only a missing folder / entry is added: a rename or move made later in the library stays. Idempotent; run at start-up
-- (seed.DEPLOY_FOLDER_SQL; start-up runs only the first DO block of a deploy script).
do $$
declare
  ms   nav.folder%rowtype;
  vp   nav.folder%rowtype;
  r    record;
  fid  uuid;
  rid  uuid;
begin
  select f.* into ms
    from nav.folder f
    join nav.folder lo on lo.id = f.parent_id
    join nav.folder sc on sc.id = lo.parent_id
   where f.tree = 'dept:WAREHOUSE' and f.section = 'reports' and f.name = 'MASTER' and not f.is_archived
     and lo.name = 'LOG-OPS' and not lo.is_archived and sc.name = 'SCM' and sc.parent_id is null and not sc.is_archived
   order by f.created_at limit 1;
  if not found then raise exception 'SCM > LOG-OPS > MASTER not found'; end if;

  select * into vp from nav.folder where parent_id = ms.id and upper(btrim(name)) = 'VEHICLE PAPER DETAILS' and not is_archived
   order by created_at limit 1;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    values (fid, ms.section, ms.tree, ms.id, 'VEHICLE PAPER DETAILS',
            'Vehicle papers of the Logistics share 05-MASTER REPORT > 03-VEHICLE PAPER DETAILS; the files open from Cloudflare.',
            ms.path || fid || '/', 215);
    select * into vp from nav.folder where id = fid;
  end if;

  for r in
    select * from (values
      ('01', '01-VEHICLE RC FILE',          'VEHICLE RC FILE'),
      ('02', '02-VEHICLE INSURANCE FILE',   'VEHICLE INSURANCE FILE'),
      ('03', '03-FITNESS CERTIFICATE',      'FITNESS CERTIFICATE'),
      ('04', '04-ROAD TAX FILE',            'ROAD TAX FILE'),
      ('05', '05-PERMIT PART A & PART B',   'PERMIT PART A & PART B'),
      ('06', '06-NATIONAL PERMIT',          'NATIONAL PERMIT'),
      ('07', '07-PUCC',                     'PUCC'),
      ('08', '08-VLTD FITMENT CERTIFICATE', 'VLTD FITMENT CERTIFICATE'),
      ('09', '09-GATE PASS',                'GATE PASS')) v(k, folder, title)
  loop
    select id into fid from nav.folder where parent_id = vp.id and lower(btrim(name)) = lower(r.folder) and not is_archived
     order by created_at limit 1;
    if fid is null then
      fid := gen_random_uuid();
      insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
      values (fid, vp.section, vp.tree, vp.id, r.folder, '', vp.path || fid || '/', r.k::int * 10);
    end if;

    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
    values ('scm-vehpaper-' || r.k, r.title,
            'The ' || r.title || ' papers of the Logistics share (05-MASTER REPORT > 03-VEHICLE PAPER DETAILS > ' || r.folder
              || '), ACTIVE and OLD: search by vehicle no., each file opens from Cloudflare.',
            'department', 'WAREHOUSE', 'SCM Logistics', 'link', '/scm-vehicle-papers?f=' || r.k, '{}'::text[],
            array['SCM', 'LOGISTICS', 'MASTER', 'VEHICLE PAPER']::text[], 'report_detail')
    on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
      tags = excluded.tags, matrix = excluded.matrix
    returning id into rid;
    if not exists (select 1 from nav.item i where i.report_id = rid and i.folder_id = fid) then
      insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, 10);
    end if;
    fid := null;
  end loop;
end $$;

select f.name as folder, r.code, r.name, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code like 'scm-vehpaper-%'
 order by r.code;

-- Undo:
-- delete from nav.item where report_id in (select id from rpt.report where code like 'scm-vehpaper-%');
-- delete from rpt.report where code like 'scm-vehpaper-%';
-- delete from nav.folder f using nav.folder p where p.id = f.parent_id and p.name = 'VEHICLE PAPER DETAILS' and p.tree = 'dept:WAREHOUSE';
-- delete from nav.folder where name = 'VEHICLE PAPER DETAILS' and tree = 'dept:WAREHOUSE';
