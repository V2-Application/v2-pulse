-- 31-Dec-2026 (Finance, Dhyanu; Ram Kishan's mail, user: "fix it"): 3.2-MOP VS SAP-SALE-RPT reconciles to SAP billing.
-- SAP TENDER includes the money the tills took for loyalty cards, which SAP bills separately (FB70, not FP / CFP), so for
-- 1-27 Dec the MOP report read 4,07,36,57,668.56 against the AXP report's 4,05,86,18,663.32 and the T-code's 4,05,85,91,964.21.
-- Snowflake view PULSE.V_MIS_MOP_WISE now has LOYALTY_AMT (Axapta loyalty-card sale, once per store-day) and
-- SAP_LESS_LOY (SAP tender on till days less loyalty): 1-27 Dec 1,49,81,076.33 and 4,05,86,76,592.23.
-- This migration (runs after 0087):
--   1. dataset mis_mop_wise: measures loy_amt (LOYALTY CARDS) and sap_less_loy (SAP TENDER LESS LOYALTY);
--   2. reports bd429392-... and 9d6425a2-... (GAPS ONLY): on every page whose SAP TENDER card shows sap_amt_tb, a second
--      card row under the cards: LOYALTY CARDS and SAP TENDER LESS LOYALTY (same size); everything below moves down by
--      one card height. Tables are unchanged. Safe to re-run (a page that already has the loy_amt card is skipped).

do $$
declare
  n_meas int := 0; n_rep int := 0;
begin
  update bi.dataset d
     set measures = d.measures
           || case when not exists (select 1 from jsonb_array_elements(d.measures) m where m->>'key' = 'loy_amt')
                   then jsonb_build_array(jsonb_build_object('key', 'loy_amt', 'label', 'LOYALTY CARDS', 'col', 'LOYALTY_AMT',
                          'agg', 'sum', 'format', coalesce((select m->>'format' from jsonb_array_elements(d.measures) m where m->>'key' = 'sap_amt' limit 1), 'inr')))
                   else '[]'::jsonb end
           || case when not exists (select 1 from jsonb_array_elements(d.measures) m where m->>'key' = 'sap_less_loy')
                   then jsonb_build_array(jsonb_build_object('key', 'sap_less_loy', 'label', 'SAP TENDER LESS LOYALTY', 'col', 'SAP_LESS_LOY',
                          'agg', 'sum', 'format', coalesce((select m->>'format' from jsonb_array_elements(d.measures) m where m->>'key' = 'sap_amt' limit 1), 'inr')))
                   else '[]'::jsonb end,
         updated_at = now()
   where d.code = 'mis_mop_wise'
     and (not exists (select 1 from jsonb_array_elements(d.measures) m where m->>'key' = 'loy_amt')
          or not exists (select 1 from jsonb_array_elements(d.measures) m where m->>'key' = 'sap_less_loy'));
  get diagnostics n_meas = row_count;

  with pg as (
    select r.id, x.po, x.p,
           (select v from jsonb_array_elements(x.p->'visuals') v
             where v->>'type' = 'kpi' and v->'measures' = '["sap_amt_tb"]'::jsonb limit 1) as k
      from bi.report r, jsonb_array_elements(r.definition->'pages') with ordinality x(p, po)
     where r.id in ('bd429392-d7f3-40de-92f2-c6670dd1de68', '9d6425a2-8e50-4870-9bcb-faa917464c83')
       and jsonb_typeof(r.definition->'pages') = 'array'),
  np as (
    select pg.id, pg.po,
           case when pg.k is null or jsonb_typeof(pg.p->'visuals') <> 'array'
                     or exists (select 1 from jsonb_array_elements(pg.p->'visuals') v
                                 where v->>'type' = 'kpi' and v->'measures' = '["loy_amt"]'::jsonb)
                then pg.p
                else jsonb_set(pg.p, '{visuals}',
                       (select jsonb_agg(case when (v->>'y')::int >= coalesce((pg.k->>'y')::int, 0) + coalesce((pg.k->>'h')::int, 2)
                                              then jsonb_set(v, '{y}', to_jsonb((v->>'y')::int + coalesce((pg.k->>'h')::int, 2))) else v end order by vo)
                          from jsonb_array_elements(pg.p->'visuals') with ordinality y(v, vo))
                       || jsonb_build_array(
                            jsonb_build_object('id', 'ly_p' || pg.po, 'type', 'kpi', 'title', 'LOYALTY CARDS', 'dims', '[]'::jsonb,
                                               'measures', '["loy_amt"]'::jsonb, 'x', 0,
                                               'y', coalesce((pg.k->>'y')::int, 0) + coalesce((pg.k->>'h')::int, 2), 'w', coalesce((pg.k->>'w')::int, 2), 'h', coalesce((pg.k->>'h')::int, 2)),
                            jsonb_build_object('id', 'sl_p' || pg.po, 'type', 'kpi', 'title', 'SAP TENDER LESS LOYALTY', 'dims', '[]'::jsonb,
                                               'measures', '["sap_less_loy"]'::jsonb, 'x', coalesce((pg.k->>'w')::int, 2),
                                               'y', coalesce((pg.k->>'y')::int, 0) + coalesce((pg.k->>'h')::int, 2), 'w', coalesce((pg.k->>'w')::int, 2), 'h', coalesce((pg.k->>'h')::int, 2))))
           end as p,
           (pg.k is not null and jsonb_typeof(pg.p->'visuals') = 'array'
            and not exists (select 1 from jsonb_array_elements(pg.p->'visuals') v
                             where v->>'type' = 'kpi' and v->'measures' = '["loy_amt"]'::jsonb)) as changed
      from pg),
  nr as (select id, jsonb_agg(p order by po) as pages, bool_or(changed) as changed from np group by id)
  update bi.report r
     set definition = jsonb_set(r.definition, '{pages}', nr.pages), updated_at = now()
    from nr
   where r.id = nr.id and nr.changed
     and exists (select 1 from bi.dataset d, jsonb_array_elements(d.measures) m
                  where d.code = 'mis_mop_wise' and m->>'key' = 'sap_less_loy');
  get diagnostics n_rep = row_count;

  raise notice '0088 MOP loyalty cards: dataset updated %, reports updated %', n_meas, n_rep;
end $$;
