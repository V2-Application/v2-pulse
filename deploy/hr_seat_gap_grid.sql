set client_encoding = 'UTF8';
-- Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > "SEAT BGT VS ACT MANPOWER - GAP REPORT" (11-Dec-2026, Pinku: "this
-- report convert theme same like the PO pend wise report theme, everything with colour match"): the folder entry opens the MIS
-- Excel grid /mis/hr-seat-gap (pulse/modules/mis_hr_seat_gap_explorer.py, T&A - GRC PEND PO WISE look) instead of the masters
-- grid. Needs that code deployed first. Same data (V2RETAIL.PULSE.V_HR_SEAT_BGT_VS_ACT), same title, same place in the folder.
-- The master hr-seat-bgt-vs-act itself is kept (status live, /masters/view/hr-seat-bgt-vs-act still opens for admins);
-- only its folder entry is swapped for the link. Audience HR, EXEC, PLATFORM, as the grid's API (and the attrition grid beside it).
-- Rollback: the block at the end (commented) puts the master entry back.
-- Idempotent.
do $$
declare
  pan  nav.folder%rowtype;
  gap  nav.folder%rowtype;
  mid  uuid;
  rid  uuid;
  so   int;
begin
  select * into pan from nav.folder
   where section = 'reports' and tree = 'custom:retailsupport' and parent_id is null and name = '01-PAN INDIA SUPPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT not found'; end if;
  select * into gap from nav.folder
   where section = pan.section and tree = pan.tree and parent_id = pan.id and name = 'GAP REPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT not found'; end if;
  select id into mid from mst.master where code = 'hr-seat-bgt-vs-act';

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
  values ('hr-seat-bgt-gap-grid', 'SEAT BGT VS ACT MANPOWER - GAP REPORT',
          'Store-wise seat budget vs actual manpower (the Retail HR Excel SEAT BGT VS ACT MANPOWER) from V2 Parivar HRMS, NAPS '
          'included: BGT as per seat budget master, active employees, vacant and excess designation seats, wrong department, '
          'available manpower and short / excess (short in red). Excel grid in the T&A GRC PEND PO WISE look: filters, sorting, '
          'freeze, TOTAL, tree Territory > Zone > Cluster > Store, Excel download.',
          'department', 'HR', 'Retail HR', 'link', '/mis/hr-seat-gap', array['HR', 'EXEC', 'PLATFORM']::text[],
          array['HR', 'GAP', 'MANPOWER', 'SEAT BUDGET', 'Retail Support']::text[], 'gap_detail')
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
    audience_roles = excluded.audience_roles, tags = excluded.tags, matrix = excluded.matrix
  returning id into rid;

  -- the master's entry in GAP REPORT gives its place to the link
  select sort_order into so from nav.item where folder_id = gap.id and master_id = mid order by sort_order limit 1;
  delete from nav.item where folder_id = gap.id and master_id = mid;
  delete from nav.item where report_id = rid and folder_id <> gap.id;
  if not exists (select 1 from nav.item where folder_id = gap.id and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (gap.id, 'report', rid, coalesce(so, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = gap.id)));
  end if;
end $$;

select f.name as folder, i.kind, coalesce(r.name, i.title) as title, r.url, r.audience_roles, i.sort_order
  from nav.item i join nav.folder f on f.id = i.folder_id
  left join rpt.report r on r.id = i.report_id left join mst.master m on m.id = i.master_id
 where r.code = 'hr-seat-bgt-gap-grid' or m.code = 'hr-seat-bgt-vs-act';

-- ROLLBACK (run by hand): the master entry back in GAP REPORT, the link out.
-- do $$ declare g uuid; mid uuid; rid uuid; so int; begin
--   select f.id into g from nav.folder f join nav.folder p on p.id = f.parent_id
--    where p.tree = 'custom:retailsupport' and p.name = '01-PAN INDIA SUPPORT' and f.name = 'GAP REPORT' and not f.is_archived;
--   select id into mid from mst.master where code = 'hr-seat-bgt-vs-act';
--   select id into rid from rpt.report where code = 'hr-seat-bgt-gap-grid';
--   select sort_order into so from nav.item where folder_id = g and report_id = rid;
--   delete from nav.item where report_id = rid;
--   insert into nav.item (folder_id, kind, master_id, title, sort_order)
--   values (g, 'master', mid, 'SEAT BGT VS ACT MANPOWER - GAP REPORT', coalesce(so, 10));
-- end $$;
