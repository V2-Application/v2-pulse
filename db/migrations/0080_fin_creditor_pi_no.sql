-- 30-Dec-2026 (Finance, Dhyanu): PI NO in the CREDITOR GAP REPORT and the CREDITORS REPORT (user: "i want the pi to in
-- the gap report and all other reports of the creditor").
-- PI = the SAP purchase invoice (MIRO) number, 51.... Only RE bills have one; a KA tagged to one RE shows that RE's PI.
--   1. CREDITOR GAP REPORT (29d37443): PI NO in the detail table of tabs 02, 04, 05, 06, 07, 08 and 10 (tab 03 has it
--      already; tabs 01 and 09 have no PI). The data (GOLD.FIN_VENDOR_GAP.PI_NO) is filled by
--      SP_REFRESH_FIN_VENDOR_GAP (snowflake/fin-vendor-gap): RE bills from the creditors MIRO no (tab 08 from BKPF),
--      tab 02 PART PI and tab 05 from the PO history (EKBE).
--   2. CREDITORS REPORT (dbd685e1, dataset fin_creditors): field "MIRO number" renamed "PI NO (MIRO)" (02-DETAIL shows
--      it already) and added to the SALE THROUGH bills table st2, after the document number. For documents other than
--      RE the field keeps showing their own document number, as before.
-- The definitions are edited in place (as 0074), so other changes made in the report designer are kept. Safe to re-run.

-- dims: adds dim nd to the visuals with an id in ids, right after dim af (at the end if af is not there); a visual that
-- already has nd is left as it is.
create or replace function pg_temp.fin_add_dim(defn jsonb, ids text[], nd text, af text) returns jsonb
language sql immutable as $f$
  select case when jsonb_typeof(defn->'pages') <> 'array' then defn else
    jsonb_set(defn, '{pages}', (
      select coalesce(jsonb_agg(
               case when jsonb_typeof(pp.p->'visuals') = 'array' and jsonb_array_length(pp.p->'visuals') > 0 then
                 pp.p || jsonb_build_object('visuals', (
                   select jsonb_agg(
                            case when pv.v->>'id' = any(ids) and jsonb_typeof(pv.v->'dims') = 'array'
                                      and not (pv.v->'dims' @> jsonb_build_array(nd)) then
                              pv.v || jsonb_build_object('dims', (
                                select jsonb_agg(z.e order by z.o) from (
                                  select d.e, d.o::numeric as o
                                    from jsonb_array_elements(pv.v->'dims') with ordinality d(e, o)
                                  union all
                                  select to_jsonb(nd),
                                         coalesce((select d2.o from jsonb_array_elements_text(pv.v->'dims') with ordinality d2(e, o)
                                                    where d2.e = af limit 1), 100000) + 0.5
                                ) z))
                            else pv.v end order by pv.vi)
                     from jsonb_array_elements(pp.p->'visuals') with ordinality pv(v, vi)))
               else pp.p end order by pp.pi), '[]'::jsonb)
        from jsonb_array_elements(defn->'pages') with ordinality pp(p, pi)))
  end
$f$;

-- 1. CREDITOR GAP REPORT
update bi.report r
   set definition = x.d, updated_at = now()
  from (select id,
               pg_temp.fin_add_dim(pg_temp.fin_add_dim(pg_temp.fin_add_dim(definition,
                 array['vg02d', 'vg05d'], 'pi_no', 'grc_date'),
                 array['vg04d', 'vg06d', 'vg10d'], 'pi_no', 'po_no'),
                 array['vg07d', 'vg08d'], 'pi_no', 'doc_no') as d
          from bi.report where id = '29d37443-0bb7-4e4b-8448-bd4681f4f271') x
 where r.id = x.id and r.definition is distinct from x.d;

-- 2. CREDITORS REPORT: the field's name, and the SALE THROUGH bills table
update bi.dataset d
   set dimensions = (select jsonb_agg(case when x.e->>'key' = 'miro_no' then x.e || '{"label": "PI NO (MIRO)"}'::jsonb else x.e end
                                      order by x.o)
                       from jsonb_array_elements(d.dimensions) with ordinality x(e, o)),
       updated_at = now()
 where d.code = 'fin_creditors' and jsonb_typeof(d.dimensions) = 'array'
   and exists (select 1 from jsonb_array_elements(d.dimensions) y
                where y->>'key' = 'miro_no' and y->>'label' is distinct from 'PI NO (MIRO)');

update bi.report r
   set definition = x.d, updated_at = now()
  from (select id, pg_temp.fin_add_dim(definition, array['st2'], 'miro_no', 'doc_no') as d
          from bi.report where id = 'dbd685e1-f986-4b51-a152-2d15db372a3a') x
 where r.id = x.id and r.definition is distinct from x.d;

drop function if exists pg_temp.fin_add_dim(jsonb, text[], text, text);
