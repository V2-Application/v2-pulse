set client_encoding = 'UTF8';
-- SCM > SCM > LOG-OPS > MASTER (29-Dec-2026, V64150): a "<NAME> - ONE LINER" link next to every report of the folder (21), opening its
-- one-liner dashboard /scm-oneliner/<code> (pulse/modules/scm_oneliner.py). "ONE LINER" in the title puts it in the One liner column.
-- Run by hand AFTER the code is live (the pages must exist). Safe to re-run. Adds rows only; the detailed entries are not touched.
-- Undo: delete from nav.item where kind = 'link' and url like '/scm-oneliner/%';
begin;
with ol(code, title) as (values
    ('scm-vehicle-master', 'ALL VEHICLE MASTER REPORT - ONE LINER'),
    ('scm-route-master', 'ROUTE MASTER - ONE LINER'),
    ('scm-store-hub-mapping', 'STORE TO NEAREST HUB MAPPING - ONE LINER'),
    ('scm-driver-master', 'DRIVER MASTER - ONE LINER'),
    ('scm-freight-rate-comparison', 'FREIGHT RATE MASTER - ONE LINER'),
    ('scm-tyre-master', 'TYRE MASTER REPORT - ONE LINER'),
    ('scm-rdc-hub-st-master', 'RDC-HUB-STORE MASTER - ONE LINER'),
    ('scm-hub-master', 'HUB MASTER - ONE LINER'),
    ('scm-vehicle-battery-master', 'VEHICLE BATTERY STATUS - ONE LINER'),
    ('scm-vehicle-online-paper-2025', 'VEHICLE ONLINE PAPER MASTER REPORT-2025 - ONE LINER'),
    ('scm-gps-lock-master', 'GPS LOCK MASTER - ONE LINER'),
    ('scm-gps-master', 'GPS MASTER - ONE LINER'),
    ('scm-vehpaper-01', 'VEHICLE RC FILE - ONE LINER'),
    ('scm-vehpaper-02', 'VEHICLE INSURANCE FILE - ONE LINER'),
    ('scm-vehpaper-03', 'FITNESS CERTIFICATE - ONE LINER'),
    ('scm-vehpaper-04', 'ROAD TAX FILE - ONE LINER'),
    ('scm-vehpaper-05', 'PERMIT PART A & PART B - ONE LINER'),
    ('scm-vehpaper-06', 'NATIONAL PERMIT - ONE LINER'),
    ('scm-vehpaper-07', 'PUCC - ONE LINER'),
    ('scm-vehpaper-08', 'VLTD FITMENT CERTIFICATE - ONE LINER'),
    ('scm-vehpaper-09', 'GATE PASS - ONE LINER'))
insert into nav.item (folder_id, kind, url, title, sort_order)
select i.folder_id, 'link', '/scm-oneliner/' || ol.code, ol.title, i.sort_order - 5
  from ol
  join rpt.report r on r.code = ol.code
  join nav.item i on i.report_id = r.id
  join nav.folder f on f.id = i.folder_id and f.tree = 'dept:WAREHOUSE' and f.section = 'reports' and not f.is_archived
 where not exists (select 1 from nav.item x where x.folder_id = i.folder_id and x.url = '/scm-oneliner/' || ol.code);
commit;
