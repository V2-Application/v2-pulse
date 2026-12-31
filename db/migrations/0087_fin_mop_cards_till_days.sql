-- 31-Dec-2026 (Finance, Dhyanu): 3.2-MOP VS SAP-SALE-RPT summary cards count SAP tender only on days that have a till.
-- Apr-May 2026 have no Axapta tender (history load before Jun-2026 dropped the cash change lines, so those days are
-- left blank on purpose), but the SAP TENDER card and SAP / Till % still added up SAP for them:
-- 01-Apr..28-Dec showed AX/MPOS TENDER 2686 Cr vs SAP TENDER 3380 Cr = 126%, of which 693.71 Cr was SAP tender with no
-- till to compare. Snowflake view PULSE.V_MIS_MOP_WISE now has SAP_AMT_TB = SAP tender where the till is known
-- (snowflake/fin-mop-cards/v_mis_mop_wise_sap_till_days.sql); same range then reads 2696.04 Cr vs 2695.75 Cr = 100.01%.
-- This migration:
--   1. dataset mis_mop_wise: adds measure sap_amt_tb (SAP TENDER, days with till) after the existing measures;
--   2. its SAP / Till % ratio (sap_amt over till_amt) now divides sap_amt_tb by till_amt;
--   3. reports 3.2-MOP VS SAP-SALE-RPT (bd429392-...) and its GAPS ONLY copy (9d6425a2-...): every KPI card that shows
--      only sap_amt now shows sap_amt_tb (same title). Tables keep sap_amt, so April-May rows still show SAP tender.
-- Nothing else in either report or dataset changes. Safe to re-run.

do $$
declare
  n_meas int := 0; n_ratio int := 0; n_kpi int := 0;
begin
  -- 1. the new measure, formatted like sap_amt
  update bi.dataset d
     set measures = d.measures || jsonb_build_array(jsonb_build_object(
           'key', 'sap_amt_tb', 'label', 'SAP TENDER (DAYS WITH TILL)', 'col', 'SAP_AMT_TB', 'agg', 'sum',
           'format', coalesce((select m->>'format' from jsonb_array_elements(d.measures) m where m->>'key' = 'sap_amt' limit 1), 'inr'))),
         updated_at = now()
   where d.code = 'mis_mop_wise'
     and not exists (select 1 from jsonb_array_elements(d.measures) m where m->>'key' = 'sap_amt_tb');
  get diagnostics n_meas = row_count;

  -- 2. SAP / Till %: numerator sap_amt -> sap_amt_tb (order of the measures kept)
  update bi.dataset d
     set measures = (select jsonb_agg(case when m->>'agg' = 'ratio' and m->>'num' = 'sap_amt' and m->>'den' = 'till_amt'
                                           then jsonb_set(m, '{num}', '"sap_amt_tb"') else m end order by o)
                       from jsonb_array_elements(d.measures) with ordinality x(m, o)),
         updated_at = now()
   where d.code = 'mis_mop_wise'
     and exists (select 1 from jsonb_array_elements(d.measures) m where m->>'key' = 'sap_amt_tb')
     and exists (select 1 from jsonb_array_elements(d.measures) m
                  where m->>'agg' = 'ratio' and m->>'num' = 'sap_amt' and m->>'den' = 'till_amt');
  get diagnostics n_ratio = row_count;

  -- 3. KPI cards on every page of the two reports (pages and visuals keep their order)
  update bi.report r
     set definition = jsonb_set(r.definition, '{pages}',
           (select jsonb_agg(case when jsonb_typeof(p->'visuals') = 'array' then jsonb_set(p, '{visuals}',
                     (select jsonb_agg(case when v->>'type' = 'kpi' and v->'measures' = '["sap_amt"]'::jsonb
                                            then jsonb_set(v, '{measures}', '["sap_amt_tb"]'::jsonb) else v end order by vo)
                        from jsonb_array_elements(p->'visuals') with ordinality y(v, vo)))
                   else p end order by po)
              from jsonb_array_elements(r.definition->'pages') with ordinality x(p, po))),
         updated_at = now()
   where r.id in ('bd429392-d7f3-40de-92f2-c6670dd1de68', '9d6425a2-8e50-4870-9bcb-faa917464c83')
     and jsonb_typeof(r.definition->'pages') = 'array'
     and exists (select 1 from bi.dataset d, jsonb_array_elements(d.measures) m
                  where d.code = 'mis_mop_wise' and m->>'key' = 'sap_amt_tb')
     and exists (select 1 from jsonb_array_elements(r.definition->'pages') p, jsonb_array_elements(p->'visuals') v
                  where jsonb_typeof(p->'visuals') = 'array' and v->>'type' = 'kpi' and v->'measures' = '["sap_amt"]'::jsonb);
  get diagnostics n_kpi = row_count;

  raise notice '0087 MOP cards: measure added %, ratio switched %, reports updated %', n_meas, n_ratio, n_kpi;
end $$;
