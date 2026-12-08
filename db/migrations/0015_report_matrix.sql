-- Report matrix column: where a report sits in a library folder's Report / Gap x One liner / Detailed layout
-- (pulse/theme/overrides.js). Set by admins in Admin > Reports catalog; null = decided from the report name.
alter table rpt.report add column matrix text
  check (matrix in ('report_one', 'report_detail', 'gap_one', 'gap_detail'));
