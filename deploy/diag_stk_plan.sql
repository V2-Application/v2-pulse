-- READ ONLY (08-Dec-2026, V65022): where are the STK PLAN cards and the Current MRST Display Gap report. Delete after use.
\pset pager off
\echo == STK PLAN folders
select row_to_json(f) from nav.folder f where upper(f.name) like '%STK PLAN%';
\echo == items in STK PLAN folders
select row_to_json(i) as item, r.code, r.name, r.kind, r.matrix, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id left join rpt.report r on r.id = i.report_id
 where upper(f.name) like '%STK PLAN%' order by f.id, i.sort_order;
\echo == reports like rolling / mrst
select r.id, r.code, r.name, r.kind, r.matrix, r.url, r.updated_at from rpt.report r
 where r.name ~* 'rolling|mrst' or r.code ~* 'roll|mrst' order by r.code;
\echo == nav items of the new report
select row_to_json(i) from nav.item i join rpt.report r on r.id = i.report_id where r.code = 'pln-current-mrst-display-gap';
