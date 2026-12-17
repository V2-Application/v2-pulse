set client_encoding = 'UTF8';
-- Planning > DISPLAY (17-Dec-2026): run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL), idempotent.
-- User: "add report under display folder name of report AUTO DISPLAY LIVE PLAN snowflake view name V2RETAIL.AKS_GOLD.GLD_ADP_LIVE".
-- Link "AUTO DISPLAY LIVE PLAN" -> /mis/pln-explorer?rpt=pln-adp-live (pulse/modules/mis_adp_live.py), filed in DISPLAY (made by
-- add_stk_plan_display_folder.sql, which runs before this) after its last report. Layer / owner / kind copied from pln-auto.
-- A card the user later moves or renames is never moved back or renamed.
do $$
declare
  t    rpt.report%rowtype;
  dsp  nav.folder%rowtype;
  rid  uuid;
  so   int;
begin
  select id into rid from rpt.report where code = 'pln-adp-live';
  if rid is null then
    select x.* into t from rpt.report x where x.code = 'pln-auto';
    if not found then raise exception 'Template pln-auto not found in rpt.report'; end if;
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-adp-live', 'AUTO DISPLAY LIVE PLAN',
            'The approved DFS auto display plan of each month (Auto Display Plan Live), store x maj-cat, with DFS''s own columns, order, headings and totals (AKS_GOLD.GLD_ADP_LIVE).',
            t.layer, t.owner_dept, t.owner_name, t.kind,
            regexp_replace(regexp_replace(t.url, 'rpt=[^&#]*', 'rpt=pln-adp-live'), '[&]div=[^&#]*', ''), t.tags, 'report_detail')
    returning id into rid;
  end if;

  if not exists (select 1 from nav.item where report_id = rid) then
    -- the DISPLAY folder at STK PLAN's level; if it was renamed or moved, the folder its own reports are in
    select d.* into dsp from nav.folder d
     where d.tree = 'dept:MERCH' and upper(d.name) = 'DISPLAY' and not d.is_archived
     order by (d.parent_id is null) desc, d.created_at limit 1;
    if not found then
      select f.* into dsp from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
       where r.code = 'pln-disp-bgt-vs-model-fix' and not f.is_archived limit 1;
    end if;
    if dsp.id is null then raise exception 'Planning > DISPLAY folder not found'; end if;
    select coalesce(max(sort_order), 0) + 10 into so from nav.item where folder_id = dsp.id;
    insert into nav.item (folder_id, kind, report_id, sort_order) values (dsp.id, 'report', rid, so);
  end if;
end $$;
