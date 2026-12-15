set client_encoding = 'UTF8';
-- Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT (10-Dec-2026, V65022: "change the format of this report, I want
-- the Excel format like CURRENT MRST DISPLAY GAP"): the 4 Retail HR gap reports open as Excel grids /mis/hr-gap?rpt=<code>
-- (pulse/modules/mis_hr_gap_explorers.py - run this only AFTER that code is deployed). Each master entry in the folder is
-- replaced, at the same place, by a link report to its grid; the masters themselves stay (Masters page, Excel / CSV there).
-- Idempotent.
do $$
declare
  gap  uuid;
  r    record;
  rid  uuid;
  so   int;
begin
  select g.id into strict gap from nav.folder g join nav.folder p on p.id = g.parent_id
   where g.section = 'reports' and g.tree = 'custom:retailsupport' and not g.is_archived and not p.is_archived and p.parent_id is null
     and lower(btrim(p.name)) = lower('01-PAN INDIA SUPPORT') and lower(btrim(g.name)) in ('gap report', 'gap reports');

  for r in select * from (values
      ('hr-gap-seat',  'hr-seat-bgt-vs-act',    'SEAT BGT VS ACT MANPOWER - GAP REPORT',
       'Store-wise seat budget vs actual manpower (V2 Parivar HRMS) in the Excel format: STORE DETAILS and MANPOWER heading bands, rows in S.N. order, TOTAL rows, Excel download.'),
      ('hr-gap-naps',  'hr-naps-bgt-vs-act',    'NAPS BGT VS ACT GAP REPORT',
       'Store-wise NAPS budget vs NAPS staff on V2 payroll (V2 Parivar HRMS) in the Excel format: STORE NAPS and one BGT / V2 PAYROLL / SH-EX band per NAPS designation, TOTAL rows, Excel download.'),
      ('hr-gap-geo',   'hr-geo-attendance',     'GEO FACING ATTENDANCE GAP REPORT',
       'Store-wise attendance (V2 Parivar HRMS) in the Excel format: TTL PRESENT ATT. MANPOWER, then TD / MTD bands for PRESENT, ABSENT, MIS, QUARTER / HALF DAY ABSENT, GF and OTHER LOCATION PUNCHING, TOTAL rows, Excel download.'),
      ('hr-gap-punch', 'hr-punch-location-gap', 'BASED LOCATION VS PUNCH LOCATION GAP REPORT',
       'Every active store employee (V2 Parivar HRMS) in the Excel format: EMPLOYEE, LOCATION and LAST PUNCH & GAP bands - joined store vs last punch store, gap status and action required, Excel download.')
    ) as t(code, master, name, descr)
  loop
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
    values (r.code, r.name, r.descr, 'department', 'HR', 'Retail HR', 'link', '/mis/hr-gap?rpt=' || r.code, '{}'::text[],
            array['Retail Support', 'GAP REPORT', 'HRMS']::text[], 'report_detail')
    on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind,
      url = excluded.url, tags = excluded.tags, matrix = excluded.matrix
    returning id into rid;

    -- the master's place in the folder (or the end, if it is already gone)
    select min(i.sort_order) into so from nav.item i join mst.master m on m.id = i.master_id
     where i.folder_id = gap and m.code = r.master;
    if not exists (select 1 from nav.item where folder_id = gap and report_id = rid) then
      insert into nav.item (folder_id, kind, report_id, sort_order)
      values (gap, 'report', rid, coalesce(so, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = gap)));
    end if;
    delete from nav.item i using mst.master m where m.id = i.master_id and i.folder_id = gap and m.code = r.master;
  end loop;
end $$;

select i.sort_order, i.kind, coalesce(i.title, r.name, m.name) as item, coalesce(r.url, m.code) as target
  from nav.item i join nav.folder f on f.id = i.folder_id
  left join rpt.report r on r.id = i.report_id left join mst.master m on m.id = i.master_id
 where f.section = 'reports' and f.tree = 'custom:retailsupport' and not f.is_archived and lower(f.name) in ('gap report', 'gap reports')
 order by i.sort_order;
