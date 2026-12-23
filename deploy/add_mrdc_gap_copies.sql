set client_encoding = 'UTF8';
-- Planning > STK PLAN (23-Dec-2026, user: "add new report <70 and >130 - create 2 reports same like that ... do not change the
-- previous report, other links"): MRDC - BGT VS AUTO (<70% / >130%) and MRDC - BGT VS MODEL (<70% / >130%) = CURRENT MRST
-- copies 9 / 10 (pulse/modules/mis_stk_plan_div.py MRDC_COPIES), filed right below the MRDC - BGT VS MODEL card (copy 4) in
-- the same folder. Run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL), idempotent: a report / card is made only when
-- missing (a card is made only while neither has one), and a later rename or move in the library is never undone.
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
   where r.code = 'pln-current-mrst-copy-4' and not f.is_archived
   order by f.parent_id is null desc, f.created_at limit 1;
  if fid is null then
    select i.folder_id, i.sort_order into fid, so from nav.item i join nav.folder f on f.id = i.folder_id
      join rpt.report r on r.id = i.report_id
     where r.code = 'pln-current-mrst-display-gap' and f.tree = 'dept:MERCH' and not f.is_archived
     order by f.parent_id is null desc, f.created_at limit 1;
  end if;
  if fid is null then raise exception 'MRDC - BGT VS MODEL / CURRENT MRST DISPLAY GAP card (Planning > STK PLAN) not found'; end if;

  first_run := not exists (select 1 from nav.item i join rpt.report r on r.id = i.report_id
                            where r.code in ('pln-current-mrst-copy-9', 'pln-current-mrst-copy-10'));
  if first_run then
    update nav.item set sort_order = sort_order + 2 where folder_id = fid and sort_order > so;
  end if;

  for n in 9..10 loop
    select id into rid from rpt.report where code = 'pln-current-mrst-copy-' || n;
    if rid is null then
      insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
      select 'pln-current-mrst-copy-' || n,
             (array['MRDC - BGT VS AUTO (<70% / >130%)', 'MRDC - BGT VS MODEL (<70% / >130%)'])[n - 8],
             'MRDC - BGT VS ' || (array['AUTO', 'MODEL'])[n - 8] || ' with GAP when BGT is below 70% or above 130% (instead of +/-20%), '
             || 'GAP columns for BGT VS MODEL / AUTO(L7D) fixtures, BGT VS MODEL QTY and FILL RATE %. Same data and tabs. Rebuilt every morning.',
             t.layer, t.owner_dept, t.owner_name, t.kind,
             'https://v2pulse.v2retail.com/mis/stk-plan-mrst-gap-c' || n || '?tab=st-div', t.tags, t.matrix
        from rpt.report t where t.code = 'pln-current-mrst-display-gap'
      returning id into rid;
      if rid is null then raise exception 'template report pln-current-mrst-display-gap not found'; end if;
    end if;
    if first_run and not exists (select 1 from nav.item where report_id = rid) then
      insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, so + n - 8);
    end if;
  end loop;
end $$;
