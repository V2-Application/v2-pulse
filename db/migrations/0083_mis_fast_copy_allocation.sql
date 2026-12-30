-- 30-Dec-2026 (Nikhil: "add these three preset in fast copy so that load from duckdb"): the two allocation run tables get a DuckDB fast copy.
-- MR-ST-MJ-ALC-GAP-REPORT reads the copy of ALC_ST_MJ_LATEST. A choice already made on /mis/fast-copy stays as it is.
insert into ops.fast_copy_table (name, enabled, updated_by) values
  ('PULSE.ALC_ARS_RUN_GRID', true, 'migration 0083'),
  ('PULSE.ALC_ST_MJ_LATEST', true, 'migration 0083'),
  ('PULSE.ALC_CO_ART_REPORT', true, 'migration 0083'),   -- the reports made of ARS_ST_VAR_ART: by article colour (mis_alc_co_art)
  ('PULSE.ALC_CO_VAR_ART_REPORT', true, 'migration 0083'),   -- and by variant article (mis_alc_co_var_art)
  ('PULSE.ALC_CO_MJ_REPORT', true, 'migration 0083'),   -- the ST-MJ figures by maj-cat and by store (mis_alc_rollup)
  ('PULSE.ALC_ST_ONE_REPORT', true, 'migration 0083')
on conflict (name) do nothing;
