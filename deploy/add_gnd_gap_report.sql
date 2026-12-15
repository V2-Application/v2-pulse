set client_encoding = 'UTF8';
-- Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > "GND GAP REPORT" (15-Dec-2026, Pinku: the Retail Allocation Excel
-- GND_Gap_Report (1).xlsx - 5.2 ALLOCATION GONDOLA PLAN VS INSTALLED GONDOLA - "same format"): a link to the MIS Excel grid
-- /mis/gnd-gap (pulse/modules/mis_gnd_gap_explorer.py, needs that code deployed). It reads PULSE.STMJ_EXP and PULSE.V_PLN_LAYOUT
-- straight from Snowflake, so no Snowflake object has to be created first. Run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL).
-- matrix gap_detail = the Library's Gap · Detailed column. No role list: whoever sees the folder, like the other gap reports there.
-- Idempotent: the report is refreshed and filed once; a later move of the card in the library is never undone.
do $$
declare
  pan  nav.folder%rowtype;
  gap  nav.folder%rowtype;
  rid  uuid;
begin
  select * into pan from nav.folder
   where section = 'reports' and tree = 'custom:retailsupport' and parent_id is null and name = '01-PAN INDIA SUPPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT not found'; end if;
  select * into gap from nav.folder
   where section = pan.section and tree = pan.tree and parent_id = pan.id and name = 'GAP REPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT not found'; end if;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
  values ('gnd-gap', 'GND GAP REPORT',
          'Store-wise gondola (GND) gap, as the Retail Allocation Excel GND Gap Report: installed vs current GND, current vs ALC GND, '
          'current vs the month''s BGT (short / excess) and BGT vs allocation, each flagged beyond +/-10 gondolas; review feedback '
          'blank. Live from the ST-MJ table and the DFS space plan. Tree Territory > Zone > Cluster > Store, Excel download.',
          'department', 'SOURCING', 'Retail Allocation', 'link', '/mis/gnd-gap', '{}'::text[],
          array['GND', 'GONDOLA', 'GAP', 'ALLOCATION', 'Retail Support']::text[], 'gap_detail')
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
    audience_roles = excluded.audience_roles, tags = excluded.tags, matrix = excluded.matrix
  returning id into rid;

  if not exists (select 1 from nav.item i join nav.folder f on f.id = i.folder_id where i.report_id = rid and f.tree = gap.tree) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (gap.id, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = gap.id));
  end if;
end $$;

select f.name as folder, r.code, r.name, r.kind, r.url, r.matrix
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code = 'gnd-gap';
