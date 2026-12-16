set client_encoding = 'UTF8';
-- Reports > SCM (dept:WAREHOUSE) > SCM > LOG-OPS > MASTER > <folder> (and > PLANNING): each Logistics Excel as a report in its folder, in the ALL
-- VEHICLE MASTER REPORT's format (16-Dec-2026, V64150: "like vehicle master report i want in same format structure everything same for
-- other folders report"). Written by snowflake/scm-masters/load_scm_masters.py --sql (its REPORTS list); page /scm-master/<code>
-- (pulse/modules/scm_masters.py), data PULSE.SCM_MASTER_RPT / SCM_MASTER_SPEC. The folders come from add_scm_logops_masters.sql.
-- No role list: whoever sees the folder. Idempotent: a report is refreshed and filed once per folder; a later move in the library stays.
-- Run at start-up (seed.DEPLOY_FOLDER_SQL). (start-up runs only the first DO block of a deploy script)
do $$
declare
  r    record;
  fid  uuid;
  rid  uuid;
begin
  for r in
    select * from (values
      ('scm-vehicle-online-paper-jan26', 'ALL VEHICLE ONLINE PAPER MASTER REPORT-JAN 2026', 'The Logistics Excel 01-ALL-VEHICLE ONLINE PAPER MASTER REPORT-JAN 2026.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '01-VEHICLE MASTER', 20),
      ('scm-route-master', 'ROUTE MASTER - 20 HUBS (MXL)', 'The Logistics Excel ROUTE_MASTER_FOR-20-HUBS-MXL.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '02-ROUTE MASTER', 10),
      ('scm-store-hub-mapping', 'STORE TO NEAREST HUB MAPPING', 'The Logistics Excel Store_to_Nearest_Hub_Mapping.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '02-ROUTE MASTER', 20),
      ('scm-driver-master', 'DRIVER MASTER', 'The Logistics Excel 01- DRIVER MASTER SHEET.xlsb in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '03-DRIVER MASTER', 10),
      ('scm-rdc-hub-st-master', 'RDC-HUB-STORE MASTER', 'The Logistics Excel RDC-HUB-ST-MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '04-STORE MASTER', 10),
      ('scm-rdc-hub-st-master', 'RDC-HUB-STORE MASTER', 'The Logistics Excel RDC-HUB-ST-MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '13-RDC-HUB-ST MASTER', 10),
      ('scm-ev-master', 'EV VEHICLE MASTER-2026', 'The Logistics Excel 03-EV VEHICLE MASTER-2026.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '05-EV MASTER', 10),
      ('scm-fastag-master', 'FASTAG MASTER', 'The Logistics Excel 01-FASTAG MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '06-FASTAG MASTER', 10),
      ('scm-freight-rate-comparison', 'FREIGHT RATE COMPARISON', 'The Logistics Excel Freight Rate Comparison.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '07-OUTWARD RATE MASTER', 10),
      ('scm-petro-card-fuel', 'FUEL RECONCILIATION REPORT', 'The Logistics Excel Fuel recosilation report December-2026.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '08-PETRO CARD MASTER', 10),
      ('scm-vehicle-service-master', 'VEHICLE SERVICE MASTER', 'The Logistics Excel 01-VEHICLE SERVICE MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '09-SERVICE MASTER', 10),
      ('scm-tyre-master', 'TYRE MASTER REPORT', 'The Logistics Excel 01-TYRE MASTER REPORT.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '10-TYRE MASTER', 10),
      ('scm-schedule-master', 'SCHEDULE MASTER 2026', 'The Logistics Excel SCHEDULE MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '11-SCHEDULE MASTER', 10),
      ('scm-hub-master', 'HUB MASTER', 'The Logistics Excel HUB-MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '13-RDC-HUB-ST MASTER', 20),
      ('scm-petrol-pump-master', 'PETROL PUMP MASTER', 'The Logistics Excel Petrol_Pump_Master.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '15-PETRO PUMP MASTER', 10),
      ('scm-authorized-petrol-pump', 'AUTHORIZED PETROL PUMP', 'The Logistics Excel Authorized Petrol Pump.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '15-PETRO PUMP MASTER', 20),
      ('scm-vehicle-capacity-master', 'VEHICLE CAPACITY MASTER', 'The Logistics Excel VEHICLE-CAPACITY-MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '16-VEHICLE CAPACITY MASTER', 10),
      ('scm-vehicle-gps-master', 'VEHICLE GPS MASTER', 'The Logistics Excel 01-VEHICLE GPS MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '17-VEHICLE GPS MASTER', 10),
      ('scm-vehicle-battery-master', 'VEHICLE BATTERY STATUS', 'The Logistics Excel 02-VEHICLE BATTERY STATUS.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '18-VEHICLE BATTERY MASTER', 10),
      ('scm-gps-lock-master', 'GPS LOCK MASTER', 'The Logistics Excel 01-GPS LOCK MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '19-GPS LOCK MASTER', 10),
      ('scm-inward-tpt-vendor-master', 'INWARD TRANSPORTER VENDOR MASTER', 'The Logistics Excel INWARD TRANSPORTER VEND MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '19-TPT RATE MASTER', 10),
      ('scm-outward-tpt-vendor-master', 'OUTWARD TRANSPORT VENDOR MASTER', 'The Logistics Excel OUTWARD TRANSPORT VEND MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '19-TPT RATE MASTER', 20),
      ('scm-transporter-bidding', 'TRANSPORTER BIDDING TRACKER', 'The Logistics Excel Transporter_Bidding_Tracker.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '19-TPT RATE MASTER', 30),
      ('scm-vehicle-online-paper-2025', 'VEHICLE ONLINE PAPER MASTER REPORT-2025', 'The Logistics Excel 01-VEHICLE ONLINE PAPER MASTER REPORT-2025.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '20-VEHICLE ONLINE PAPER MASTER REPORT-2025', 10),
      ('scm-alloc-planning', 'ALLOCATION PLANNING SUMMARY', 'The Logistics Excel ALLOCATION PLANNING-DEC-2026.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', '', 'PLANNING', 10),
      ('scm-alloc-planning-kol', 'ALLOCATION PLANNING SUMMARY - KOL', 'The Logistics Excel 01-ALLOCATION PLANNING KOL-DEC-2026.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', '', 'PLANNING', 20)) v(code, name, descr, parent, folder, ord)
  loop
    select f.id into fid
      from nav.folder f
      join nav.folder ms on ms.id = f.parent_id                       -- parent '' : the folder sits right under LOG-OPS
      join nav.folder lo on lo.id = case when r.parent = '' then f.parent_id else ms.parent_id end
      join nav.folder sc on sc.id = lo.parent_id
     where f.tree = 'dept:WAREHOUSE' and f.section = 'reports' and f.name = r.folder and not f.is_archived
       and (r.parent = '' or ms.name = r.parent) and lo.name = 'LOG-OPS' and not lo.is_archived
       and sc.name = 'SCM' and sc.parent_id is null
     order by f.created_at limit 1;
    if fid is null then raise exception 'SCM > LOG-OPS > % > % not found', r.parent, r.folder; end if;

    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
    values (r.code, r.name, r.descr, 'department', 'WAREHOUSE', 'SCM Logistics', 'link', '/scm-master/' || r.code, '{}'::text[],
            array['SCM', 'LOGISTICS', 'MASTER']::text[], 'report_detail')
    on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
      tags = excluded.tags, matrix = excluded.matrix
    returning id into rid;
    if not exists (select 1 from nav.item i where i.report_id = rid and i.folder_id = fid) then
      insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, r.ord);
    end if;
    fid := null;
  end loop;
end $$;

select f.name as folder, i.sort_order, r.code, r.name, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.url like '/scm-master/%'
 order by f.sort_order, i.sort_order;

-- Undo:
-- delete from nav.item where report_id in (select id from rpt.report where url like '/scm-master/%');
-- delete from rpt.report where url like '/scm-master/%';
