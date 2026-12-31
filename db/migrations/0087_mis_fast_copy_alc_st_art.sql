-- 31-Dec-2026 (Nikhil: "design 2 allocation report two presets"): ALC-ST-GEN-CLR-REPORT and ALC-ST-VAR-ART-REPORT (mis_alc_st_art) get a DuckDB fast copy of
-- their newest ARS session (up to 1.8 crore rows). A choice already made on /mis/fast-copy stays as it is.
insert into ops.fast_copy_table (name, enabled, updated_by) values
  ('PULSE.ALC_ST_GEN_CLR_REPORT', true, 'migration 0087'),
  ('PULSE.ALC_ST_VAR_ART_REPORT', true, 'migration 0087')
on conflict (name) do nothing;
