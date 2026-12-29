-- 28-Dec-2026 (Finance, Dhyanu; user: "remove the brs pnb or brs bom account and gap sentence just keep the name of the
-- gap"). The 8 BRS gap reports (0061 / 0063) are named by the gap only, e.g. "BRS BOM-7601 GAP - CREDIT RECEIVED BUT
-- ENTRY NOT YET DONE IN BOOKS" becomes "CREDIT RECEIVED BUT ENTRY NOT YET DONE IN BOOKS". The bank is still told by the
-- row: each gap sits beside its own bank's BANK RECONCILIATION STATEMENT (overrides.js GAP_PAIRS), and the statements
-- keep their names. The prefix also leaves the report's table titles and its folder links in the dept:FINANCE tree.
-- Datasets keep their names. Safe to re-run (nothing left to strip).
update bi.report r
   set name = regexp_replace(r.name, '^BRS (BOM-7601|PNB-0252) GAP - ', ''),
       definition = replace(replace(r.definition::text, 'BRS BOM-7601 GAP - ', ''), 'BRS PNB-0252 GAP - ', '')::jsonb,
       updated_at = now()
 where r.id in ('6ef0be2c-4ae2-4505-afc1-4fb2aceb5b08', '5c8c0ccb-219a-40b7-a514-a7a0f849f6af',
                '1b7b2f76-8773-490c-9adb-a3837a44e40c', '3e720e77-18a6-4349-b9a2-7e6ae947c375',
                '25c2ac76-8f14-4eb7-9c10-7c8e02b78293', '224253ad-0fef-46fe-9ce1-bbf03bd46d66',
                '53c7a718-c9cd-44d3-874d-e4e51f46b113', 'd04b2a61-c974-4843-b8ed-21fdbdb4d620')
   and (r.name ~ '^BRS (BOM-7601|PNB-0252) GAP - ' or r.definition::text ~ 'BRS (BOM-7601|PNB-0252) GAP - ');

update nav.item i
   set title = regexp_replace(i.title, '^BRS (BOM-7601|PNB-0252) GAP - ', '')
  from nav.folder f
 where f.id = i.folder_id and f.tree = 'dept:FINANCE'
   and i.title ~ '^BRS (BOM-7601|PNB-0252) GAP - '
   and (i.url ilike '%/reports/dynamic/6ef0be2c-4ae2-4505-afc1-4fb2aceb5b08%'
        or i.url ilike '%/reports/dynamic/5c8c0ccb-219a-40b7-a514-a7a0f849f6af%'
        or i.url ilike '%/reports/dynamic/1b7b2f76-8773-490c-9adb-a3837a44e40c%'
        or i.url ilike '%/reports/dynamic/3e720e77-18a6-4349-b9a2-7e6ae947c375%'
        or i.url ilike '%/reports/dynamic/25c2ac76-8f14-4eb7-9c10-7c8e02b78293%'
        or i.url ilike '%/reports/dynamic/224253ad-0fef-46fe-9ce1-bbf03bd46d66%'
        or i.url ilike '%/reports/dynamic/53c7a718-c9cd-44d3-874d-e4e51f46b113%'
        or i.url ilike '%/reports/dynamic/d04b2a61-c974-4843-b8ed-21fdbdb4d620%');
