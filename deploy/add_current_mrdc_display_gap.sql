set client_encoding = 'UTF8';
-- Planning > STK PLAN (11-Dec-2026, V65022): run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL), idempotent.
-- "CURRENT MRDC DISPLAY GAP" (MIS page /mis/stk-plan-dc, one tab MAJ_CAT: CURRENT MRST DISPLAY GAP's format at DC level, from
-- the DC Maj-cat rows) filed in Planning > STK PLAN right below CURRENT MRST DISPLAY GAP. The folder = the one holding the
-- CURRENT MRST card (add_current_mrst_display_gap.sql runs first). A later move / rename in the library is never undone.
do $$
declare
  fid  uuid;
  rid  uuid;
  so   int;
begin
  select i.folder_id, i.sort_order into fid, so from nav.item i join rpt.report r on r.id = i.report_id
   where r.code = 'pln-current-mrst-display-gap' limit 1;
  if fid is null then raise exception 'CURRENT MRST DISPLAY GAP card not found'; end if;

  select id into rid from rpt.report where code = 'pln-current-mrdc-display-gap';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    select 'pln-current-mrdc-display-gap', 'CURRENT MRDC DISPLAY GAP',
           'CURRENT MRST DISPLAY GAP''s format at DC level: one line per maj-cat (all stores) from the DC Maj-cat report - fixtures and gaps, MBQ vs stock, the DCs'' stock, contribution, budget and sale, STR, GP-PSF vs its division. Tab MAJ_CAT.',
           r.layer, r.owner_dept, r.owner_name, r.kind, 'https://v2pulse.v2retail.com/mis/stk-plan-dc', r.tags, r.matrix
      from rpt.report r where r.code = 'pln-current-mrst-display-gap'
    returning id into rid;
  end if;

  if not exists (select 1 from nav.item where report_id = rid) then
    update nav.item set sort_order = sort_order + 1 where folder_id = fid and sort_order > so;
    insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, so + 1);
  end if;
end $$;
