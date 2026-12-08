set client_encoding = 'UTF8';
-- 03-Dec-2026: new Allocation report ST-GEN-CLR ALC = V2RETAIL.SILVER.VW_ALC_ST_GEN_CLR_ALC (ARS app report
-- st-gen-clr-alc, latest ARS session) via V2RETAIL.PULSE.V_RPT_ALC_ST_GEN_CLR_ALC, opened in the allocation explorer
-- /mis/alc-explorer?rpt=alc-st-gen-clr-alc. Filed in the folder that holds the GEN-CLR report (alc-genclr-gm);
-- if that is not filed anywhere, at the top of the Allocation library. layer / dept / owner / tags copied from
-- alc-genclr-gm. Idempotent (safe to re-run).
do $$
declare
  tr   text := 'custom:allocation';
  src  rpt.report%rowtype;
  fid  uuid;
  rid  uuid;
begin
  select * into src from rpt.report where code = 'alc-genclr-gm';
  if not found then
    select rr.* into src from rpt.report rr join nav.item i on i.report_id = rr.id join nav.folder f on f.id = i.folder_id
     where f.tree = tr and not f.is_archived order by (rr.kind = 'link') desc, rr.created_at limit 1;
  end if;

  select i.folder_id into fid from nav.item i join nav.folder f on f.id = i.folder_id
   where i.report_id = src.id and not f.is_archived order by f.tree = tr desc limit 1;
  if fid is null then raise exception 'No folder found for alc-genclr-gm'; end if;

  select id into rid from rpt.report where code = 'alc-st-gen-clr-alc';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('alc-st-gen-clr-alc', 'ST-GEN-CLR ALC',
            'ARS allocation per store x generic article x colour (latest ARS session): option MBQ, hold MBQ, stock before / after, '
            || 'variant short, per-day sale, option requirement (store / WH), machine allocation, hold quantities, size counts, '
            || 'MRP, density, ageing, I-ROD and fill rate before / after. Source V2RETAIL.SILVER.VW_ALC_ST_GEN_CLR_ALC.',
            coalesce(src.layer, 'department'), src.owner_dept, src.owner_name, 'link',
            '/mis/alc-explorer?rpt=alc-st-gen-clr-alc', coalesce(src.tags, '{}'), 'report_detail')
    returning id into rid;
  else
    update rpt.report set url = '/mis/alc-explorer?rpt=alc-st-gen-clr-alc', matrix = 'report_detail', status = 'live' where id = rid;
  end if;
  if not exists (select 1 from nav.item where folder_id = fid and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (fid, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = fid));
  end if;
end $$;

select f.name folder, f.tree, r.code, r.name, r.matrix, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code in ('alc-st-gen-clr-alc', 'alc-genclr-gm');
