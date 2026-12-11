set client_encoding = 'UTF8';
-- Planning > GAP REPORTS (9-Dec-2026, user: "ADD IT ON PULSE SAME PLACE AS OLDER"): the four BGT vs LYSP GAP COUNT reports
-- (PULSE.V_PLN_SALE_GAP_CNT_SEG / _DIV / _SUBDIV / _MAJCAT, deploy/pln_sale_gap_counts.sql) filed in the top-level GAP REPORTS
-- folder of the Planning tree (dept:MERCH), after BGT vs LYSP SALE GAP. Same template and steps as add_pln_sale_mth_gap.sql. Idempotent.

do $$
declare
  t    rpt.report%rowtype;
  gf   nav.folder%rowtype;
  rid  uuid;
  u    text;
begin
  select x.* into t from rpt.report x where x.code = 'pln-gap-lysp';
  if not found then raise exception 'Template pln-gap-lysp not found in rpt.report'; end if;
  select f.* into gf from nav.folder f
   where f.tree = 'dept:MERCH' and f.parent_id is null and upper(trim(f.name)) = 'GAP REPORTS' and not f.is_archived
   order by f.created_at limit 1;
  if not found then raise exception 'No top-level GAP REPORTS folder in the Planning tree (dept:MERCH)'; end if;

  u := regexp_replace(regexp_replace(t.url, 'rpt=[^&#]*', 'rpt=pln-sale-gap-cnt-seg'), '[&]div=[^&#]*', '');
  select id into rid from rpt.report where code = 'pln-sale-gap-cnt-seg';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-sale-gap-cnt-seg', 'BGT vs LYSP GAP COUNT - SEG',
            'Counts per month by segment: store x maj-cat rows of BGT vs LYSP SALE GAP whose DIFF-(BGT-LYSP)-V / GAP-(BGT-LYSP)-Q % is above 130 (130%>), below 70 (70%<), or NA (LYSP 0, BGT not 0). Source PULSE.V_PLN_SALE_GAP_CNT_SEG.',
            t.layer, t.owner_dept, t.owner_name, t.kind, u, array_remove(t.tags, 'div-mens'), 'gap_detail')
    returning id into rid;
  else
    update rpt.report set name = 'BGT vs LYSP GAP COUNT - SEG', url = u, matrix = 'gap_detail', kind = t.kind where id = rid;
  end if;
  delete from nav.item where report_id = rid and folder_id <> gf.id;
  if not exists (select 1 from nav.item where folder_id = gf.id and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (gf.id, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = gf.id));
  end if;
end $$;

do $$
declare
  t    rpt.report%rowtype;
  gf   nav.folder%rowtype;
  rid  uuid;
  u    text;
begin
  select x.* into t from rpt.report x where x.code = 'pln-gap-lysp';
  if not found then raise exception 'Template pln-gap-lysp not found in rpt.report'; end if;
  select f.* into gf from nav.folder f
   where f.tree = 'dept:MERCH' and f.parent_id is null and upper(trim(f.name)) = 'GAP REPORTS' and not f.is_archived
   order by f.created_at limit 1;
  if not found then raise exception 'No top-level GAP REPORTS folder in the Planning tree (dept:MERCH)'; end if;

  u := regexp_replace(regexp_replace(t.url, 'rpt=[^&#]*', 'rpt=pln-sale-gap-cnt-div'), '[&]div=[^&#]*', '');
  select id into rid from rpt.report where code = 'pln-sale-gap-cnt-div';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-sale-gap-cnt-div', 'BGT vs LYSP GAP COUNT - DIV',
            'Counts per month by segment x division: store x maj-cat rows of BGT vs LYSP SALE GAP whose DIFF-(BGT-LYSP)-V / GAP-(BGT-LYSP)-Q % is above 130 (130%>), below 70 (70%<), or NA (LYSP 0, BGT not 0). Source PULSE.V_PLN_SALE_GAP_CNT_DIV.',
            t.layer, t.owner_dept, t.owner_name, t.kind, u, array_remove(t.tags, 'div-mens'), 'gap_detail')
    returning id into rid;
  else
    update rpt.report set name = 'BGT vs LYSP GAP COUNT - DIV', url = u, matrix = 'gap_detail', kind = t.kind where id = rid;
  end if;
  delete from nav.item where report_id = rid and folder_id <> gf.id;
  if not exists (select 1 from nav.item where folder_id = gf.id and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (gf.id, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = gf.id));
  end if;
end $$;

do $$
declare
  t    rpt.report%rowtype;
  gf   nav.folder%rowtype;
  rid  uuid;
  u    text;
begin
  select x.* into t from rpt.report x where x.code = 'pln-gap-lysp';
  if not found then raise exception 'Template pln-gap-lysp not found in rpt.report'; end if;
  select f.* into gf from nav.folder f
   where f.tree = 'dept:MERCH' and f.parent_id is null and upper(trim(f.name)) = 'GAP REPORTS' and not f.is_archived
   order by f.created_at limit 1;
  if not found then raise exception 'No top-level GAP REPORTS folder in the Planning tree (dept:MERCH)'; end if;

  u := regexp_replace(regexp_replace(t.url, 'rpt=[^&#]*', 'rpt=pln-sale-gap-cnt-subdiv'), '[&]div=[^&#]*', '');
  select id into rid from rpt.report where code = 'pln-sale-gap-cnt-subdiv';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-sale-gap-cnt-subdiv', 'BGT vs LYSP GAP COUNT - SUB DIV',
            'Counts per month by segment x division x sub-division: store x maj-cat rows of BGT vs LYSP SALE GAP whose DIFF-(BGT-LYSP)-V / GAP-(BGT-LYSP)-Q % is above 130 (130%>), below 70 (70%<), or NA (LYSP 0, BGT not 0). Source PULSE.V_PLN_SALE_GAP_CNT_SUBDIV.',
            t.layer, t.owner_dept, t.owner_name, t.kind, u, array_remove(t.tags, 'div-mens'), 'gap_detail')
    returning id into rid;
  else
    update rpt.report set name = 'BGT vs LYSP GAP COUNT - SUB DIV', url = u, matrix = 'gap_detail', kind = t.kind where id = rid;
  end if;
  delete from nav.item where report_id = rid and folder_id <> gf.id;
  if not exists (select 1 from nav.item where folder_id = gf.id and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (gf.id, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = gf.id));
  end if;
end $$;

do $$
declare
  t    rpt.report%rowtype;
  gf   nav.folder%rowtype;
  rid  uuid;
  u    text;
begin
  select x.* into t from rpt.report x where x.code = 'pln-gap-lysp';
  if not found then raise exception 'Template pln-gap-lysp not found in rpt.report'; end if;
  select f.* into gf from nav.folder f
   where f.tree = 'dept:MERCH' and f.parent_id is null and upper(trim(f.name)) = 'GAP REPORTS' and not f.is_archived
   order by f.created_at limit 1;
  if not found then raise exception 'No top-level GAP REPORTS folder in the Planning tree (dept:MERCH)'; end if;

  u := regexp_replace(regexp_replace(t.url, 'rpt=[^&#]*', 'rpt=pln-sale-gap-cnt-majcat'), '[&]div=[^&#]*', '');
  select id into rid from rpt.report where code = 'pln-sale-gap-cnt-majcat';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-sale-gap-cnt-majcat', 'BGT vs LYSP GAP COUNT - MAJ CAT',
            'Counts per month by segment x division x sub-division x maj-cat: store x maj-cat rows of BGT vs LYSP SALE GAP whose DIFF-(BGT-LYSP)-V / GAP-(BGT-LYSP)-Q % is above 130 (130%>), below 70 (70%<), or NA (LYSP 0, BGT not 0). Source PULSE.V_PLN_SALE_GAP_CNT_MAJCAT.',
            t.layer, t.owner_dept, t.owner_name, t.kind, u, array_remove(t.tags, 'div-mens'), 'gap_detail')
    returning id into rid;
  else
    update rpt.report set name = 'BGT vs LYSP GAP COUNT - MAJ CAT', url = u, matrix = 'gap_detail', kind = t.kind where id = rid;
  end if;
  delete from nav.item where report_id = rid and folder_id <> gf.id;
  if not exists (select 1 from nav.item where folder_id = gf.id and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order)
    values (gf.id, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = gf.id));
  end if;
end $$;


select f.name folder, i.sort_order, r.code, r.name, r.matrix, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where f.tree = 'dept:MERCH' and f.parent_id is null and upper(trim(f.name)) = 'GAP REPORTS'
 order by i.sort_order;
