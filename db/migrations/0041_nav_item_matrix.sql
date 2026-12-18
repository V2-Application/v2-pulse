-- 18-Dec-2026 (Nikhil): a folder item may carry its own matrix column (Report / Gap x One liner / Detailed), chosen when
-- an MIS preset is published into a Static reports folder (modules/report_presets.py). The library's four columns
-- (theme/overrides.js) use it before the name rule; a catalog report keeps using rpt.report.matrix.
-- Additive, nullable (null = by name, as before). Safe to re-run.
alter table nav.item add column if not exists matrix text;
alter table nav.item drop constraint if exists item_matrix_check;
alter table nav.item add constraint item_matrix_check
  check (matrix is null or matrix in ('report_one', 'report_detail', 'gap_one', 'gap_detail'));
