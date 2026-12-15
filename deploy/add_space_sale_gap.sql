set client_encoding = 'UTF8';
-- Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT: the 2 DIV / SSN space vs sale contribution gap reports
-- (14-Dec-2026, V64150: from the Retail Planning Excel DIV_SSN_WISE_SPACE_VS_SALE_UPDATED (2).xlsx, "2 gap reports: DIV WISE |
-- SSN DIV WISE and SSN WISE | SSN DIV WISE"). Links to the MIS tree grid /mis/space-sale-gap (pulse/modules/
-- mis_space_sale_gap_explorer.py, needs that code deployed), each opening on its first tab. It reads Snowflake directly
-- (GOLD.ST_MJ_SALE + PULSE.V_MIS_MRST_GND + PULSE.ALC_ST_MJ_LATEST + PULSE.V_ADMIN_HIERARCHY): no Snowflake object to create.
-- matrix gap_detail = the Library's Gap · Detailed column. No role list: whoever sees the folder, like the other gap reports.
-- Idempotent: the reports are refreshed, their folder items added once.
do $$
declare
  pan  nav.folder%rowtype;
  gap  nav.folder%rowtype;
  rid  uuid;
  r    record;
begin
  select * into pan from nav.folder
   where section = 'reports' and tree = 'custom:retailsupport' and parent_id is null and name = '01-PAN INDIA SUPPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT not found'; end if;
  select * into gap from nav.folder
   where section = pan.section and tree = pan.tree and parent_id = pan.id and name = 'GAP REPORT' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT not found'; end if;

  for r in select * from (values
    ('div-ssn-space-sale-gap', 'DIV WISE SPACE VS SALE CONTRIBUTION', '/mis/space-sale-gap?rpt=div-dw',
     'Store-wise space (MRST budget gondolas) vs MTD / TD sale by division, as the Retail Planning Excel DIV_SSN_WISE_SPACE_VS_SALE: '
     'tabs DIV WISE (store > DIV) and SSN DIV WISE (store > SSN > DIV) with SPACE, MTD SALE, TD SALE, their CONT% (share of the row '
     'above), DIFF (sale % - space %) and blank REASON / ACTION / REMARKS. Tree, Excel download.'),
    ('ssn-div-space-sale-gap', 'SSN WISE SPACE VS SALE CONTRIBUTION', '/mis/space-sale-gap?rpt=ssn-sw',
     'Store-wise space (MRST budget gondolas) vs MTD / TD sale by season, as the Retail Planning Excel DIV_SSN_WISE_SPACE_VS_SALE: '
     'tabs SSN WISE (store > SSN) and SSN DIV WISE (store > SSN > DIV) with SPACE, MTD SALE, TD SALE, their CONT% (share of the row '
     'above), DIFF (sale % - space %) and blank REASON / ACTION / REMARKS. Tree, Excel download.')
  ) v(code, name, url, descr)
  loop
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
    values (r.code, r.name, r.descr, 'department', 'PLANNING', 'Retail Planning', 'link', r.url, '{}'::text[],
            array['SPACE', 'SALE', 'CONTRIBUTION', 'DIV', 'SSN', 'GAP', 'Display Planning', 'Retail Support']::text[], 'gap_detail')
    on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
      audience_roles = excluded.audience_roles, tags = excluded.tags, matrix = excluded.matrix
    returning id into rid;

    delete from nav.item where report_id = rid and folder_id <> gap.id;
    if not exists (select 1 from nav.item where folder_id = gap.id and report_id = rid) then
      insert into nav.item (folder_id, kind, report_id, sort_order)
      values (gap.id, 'report', rid, (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = gap.id));
    end if;
  end loop;
end $$;

select f.name as folder, r.code, r.name, r.kind, r.url, r.matrix, i.sort_order
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code in ('div-ssn-space-sale-gap', 'ssn-div-space-sale-gap');
