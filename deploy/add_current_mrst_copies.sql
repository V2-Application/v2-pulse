set client_encoding = 'UTF8';
-- Planning > STK PLAN (22-Dec-2026, V65022 / Mohit Kumar, user: "8 copies of the same report for now, numbering at the end -
-- CURRENT MRST 1, 2 ..."): CURRENT MRST 1 .. 8, copies of CURRENT MRST DISPLAY GAP (same data, formulas and 6 tabs, each with
-- its own layout - pulse/modules/mis_stk_plan_div.py COPIES), filed right below the CURRENT MRST DISPLAY GAP card in the same
-- folder. Run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL), idempotent: a report / card is made only when missing, the
-- cards after CURRENT MRST are moved down once (only while none of the copies has a card), and a later rename or move in the
-- library is never undone.
do $$
declare
  fid  uuid;
  so   int;
  rid  uuid;
  n    int;
  first_run boolean;
begin
  select i.folder_id, i.sort_order into fid, so from nav.item i join nav.folder f on f.id = i.folder_id
    join rpt.report r on r.id = i.report_id
   where r.code = 'pln-current-mrst-display-gap' and f.tree = 'dept:MERCH' and not f.is_archived
   order by f.parent_id is null desc, f.created_at limit 1;
  if fid is null then raise exception 'CURRENT MRST DISPLAY GAP card (Planning > STK PLAN) not found'; end if;

  first_run := not exists (select 1 from nav.item i join rpt.report r on r.id = i.report_id
                            where r.code like 'pln-current-mrst-copy-%');
  if first_run then
    update nav.item set sort_order = sort_order + 10 where folder_id = fid and sort_order > so;
  end if;

  for n in 1..8 loop
    select id into rid from rpt.report where code = 'pln-current-mrst-copy-' || n;
    if rid is null then
      insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
      select 'pln-current-mrst-copy-' || n,
             coalesce((array['MRST - BGT VS AUTO', 'MRST - BGT VS MODEL', 'MRDC - BGT VS AUTO', 'MRDC - BGT VS MODEL'])[n], 'CURRENT MRST ' || n),
             'A copy of CURRENT MRST DISPLAY GAP with its own layout - same data, formulas and tabs (ONE LINER, ST DIV, ST FL DIV, ST FL SUBDIV, ST-SSN, ST_MAJCAT). Rebuilt every morning.',
             t.layer, t.owner_dept, t.owner_name, t.kind,
             'https://v2pulse.v2retail.com/mis/stk-plan-mrst-gap-c' || n || '?tab=st-div', t.tags, t.matrix
        from rpt.report t where t.code = 'pln-current-mrst-display-gap'
      returning id into rid;
      if rid is null then raise exception 'template report pln-current-mrst-display-gap not found'; end if;
    end if;
    if first_run and not exists (select 1 from nav.item where report_id = rid) then
      insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, so + n);
    end if;
  end loop;
end $$;
