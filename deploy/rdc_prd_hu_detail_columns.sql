set client_encoding = 'UTF8';
-- RDC PRD Dashboard (bi.report 31231ff6, dataset wm_rdc_prd), 29-Dec-2026 (V64150): HU detail table + "Destination type" (STORE; hub codes resolve to the HU's store) after Store
-- and "Storage type (V04 / V07)" after Via hub name. Run by hand AFTER snowflake/warehouse/rdc-prd-report/hu_detail_via_hub_storage_type_20261229.sql.
-- Safe to re-run. Undo: take the two keys out of the table's dims, then the two dimensions out of the dataset.
begin;
do $$
declare
  pv text[]; dd jsonb; k text;
begin
  foreach k in array array['dest_type|DEST_TYPE|Destination type', 'storage_type|STORAGE_TYPE|Storage type (V04 / V07)'] loop
    update bi.dataset set dimensions = dimensions || jsonb_build_array(jsonb_build_object('col', split_part(k, '|', 2), 'key', split_part(k, '|', 1),
             'type', 'text', 'group', 'RDC', 'label', split_part(k, '|', 3))), updated_at = now()
     where code = 'wm_rdc_prd' and not dimensions @> jsonb_build_array(jsonb_build_object('key', split_part(k, '|', 1)));
  end loop;
  select array['pages', (p.n - 1)::text, 'visuals', (v.n - 1)::text, 'dims'], v.x->'dims' into pv, dd
    from bi.report r, jsonb_array_elements(r.definition->'pages') with ordinality p(x, n), jsonb_array_elements(p.x->'visuals') with ordinality v(x, n)
   where r.id = '31231ff6-59d7-42e9-91e8-1a3dc7a01da3' and v.x->>'id' = 'hu1' and v.x->>'title' like 'HU detail%';
  if pv is null then raise exception 'HU detail table not found'; end if;
  if not dd ? 'storage_type' then
    dd := '["hu", "rdc", "store", "dest_type", "via_hub_name", "storage_type"]'::jsonb || (dd - array['hu', 'rdc', 'store', 'dest_type', 'via_hub_name', 'storage_type']);
    update bi.report set definition = jsonb_set(definition, pv, dd), updated_at = now() where id = '31231ff6-59d7-42e9-91e8-1a3dc7a01da3';
  end if;
end $$;
commit;
