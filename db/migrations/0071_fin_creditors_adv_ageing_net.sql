-- CREDITORS REPORT (dataset fin_creditors, Finance, Aakash), 29-Dec-2026: ADVANCE AGEING tables show Net creditors.
-- User: "in advance aging have the net creditors".
-- Both tables on the page (aa0 division tree, aa1 vendor list) get the measure net_creditors (advances - payable)
-- right after Payable. The page already has the Net creditors card. Only those two visuals change. Safe to re-run:
-- a table that already has net_creditors is skipped.

update bi.report r
   set definition = jsonb_set(r.definition, '{pages}', (
         select jsonb_agg(
                  case when jsonb_typeof(p->'visuals') = 'array' and jsonb_array_length(p->'visuals') > 0 then
                    jsonb_set(p, '{visuals}', (
                      select jsonb_agg(
                               case when v->>'id' in ('aa0', 'aa1') and v->>'type' = 'table'
                                         and jsonb_typeof(v->'measures') = 'array' and not (v->'measures' ? 'net_creditors') then
                                 jsonb_set(v, '{measures}', (
                                   select jsonb_agg(z.e order by z.ord)
                                     from (select a.e, a.ord::numeric as ord
                                             from jsonb_array_elements(v->'measures') with ordinality a(e, ord)
                                           union all
                                           select '"net_creditors"'::jsonb,
                                                  coalesce((select b.ord::numeric
                                                              from jsonb_array_elements_text(v->'measures') with ordinality b(t, ord)
                                                             where b.t = 'payable' limit 1), 1000) + 0.5) z))
                               else v end
                               order by vi)
                        from jsonb_array_elements(p->'visuals') with ordinality pv(v, vi)))
                  else p end
                  order by pi)
           from jsonb_array_elements(r.definition->'pages') with ordinality pp(p, pi)))
 where r.visibility = 'library' and r.name = 'CREDITORS REPORT' and r.dataset_code = 'fin_creditors'
   and jsonb_typeof(r.definition->'pages') = 'array' and jsonb_array_length(r.definition->'pages') > 0;
