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
      ('scm-route-master', 'ROUTE MASTER', 'The Logistics Excels ROUTE_MASTER_FOR-20-HUBS-MXL.xlsx and ROUTE_MASTER_FOR-19-HUBS-SXL.xlsx as one report, tabs MXL / SXL: the Excel''s heading bands, ROUTE DETAILS links to each route''s rows, KPI cards on top that follow the column filters (per DC when a hub is picked), filters, freeze, sort and Excel download.', 'MASTER', '02-ROUTE MASTER', 10, 'LOG-OPS'),
      ('scm-store-hub-mapping', 'STORE TO NEAREST HUB MAPPING', 'The Logistics Excel Store_to_Nearest_Hub_Mapping.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '02-ROUTE MASTER', 20, 'LOG-OPS'),
      ('scm-driver-master', 'DRIVER MASTER', 'The Logistics Excel 01- DRIVER MASTER SHEET.xlsb in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '03-DRIVER MASTER', 10, 'LOG-OPS'),
      ('scm-rdc-hub-st-master', 'RDC-HUB-STORE MASTER', 'The Logistics Excel RDC-HUB-ST-MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '13-RDC-HUB-ST MASTER', 10, 'LOG-OPS'),
      ('scm-freight-rate-comparison', 'FREIGHT RATE MASTER', 'The Logistics Excel Freight Rate Comparison.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '07-OUTWARD RATE MASTER', 10, 'LOG-OPS'),
      ('scm-tyre-master', 'TYRE MASTER REPORT', 'The Logistics Excel 01-TYRE MASTER REPORT.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '10-TYRE MASTER', 10, 'LOG-OPS'),
      ('scm-hub-master', 'HUB MASTER', 'The Logistics Excel HUB-MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '13-RDC-HUB-ST MASTER', 20, 'LOG-OPS'),
      ('scm-vehicle-battery-master', 'VEHICLE BATTERY STATUS', 'The Logistics Excel 02-VEHICLE BATTERY STATUS.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '18-VEHICLE BATTERY MASTER', 10, 'LOG-OPS'),
      ('scm-gps-lock-master', 'GPS LOCK MASTER', 'The Logistics Excel <latest>.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'GPS LOCK MASTER', 10, 'LOG-OPS'),
      ('scm-gps-master', 'GPS MASTER', 'The Logistics Excel <latest>.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'GPS MASTER', 10, 'LOG-OPS'),
      ('scm-vehicle-online-paper-2025', 'VEHICLE ONLINE PAPER MASTER REPORT-2025', 'The Logistics Excel 01-VEHICLE ONLINE PAPER MASTER REPORT-2025.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', '20-VEHICLE ONLINE PAPER MASTER REPORT-2025', 10, 'LOG-OPS'),
      ('scm-logops-maker-checker', 'MAKER-CHECKER', 'The Logistics Excel NAVIGATION REPORT.xlsm in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', '', 'MAKER/CHECKER', 10, 'LOG-OPS'),
      ('scm-logops-tcode-master', 'T-CODE MASTER', 'The Logistics Excel NAVIGATION REPORT.xlsm in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', '', 'T_CODE', 10, 'LOG-OPS'),
      ('scm-logops-yes-no', 'YES-NO (LOG KRA)', 'The Logistics Excel NAVIGATION REPORT.xlsm in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', '', 'Y/N', 10, 'LOG-OPS'),
      ('scm-logops-cla-hr', 'CLA HIERARCHY', 'The Logistics Excel Copy of DC SCM HIERARCHY-SEP-2026.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', '', 'HR', 10, 'LOG-OPS'),
      ('scm-logops-ho-seat-master', 'HO SEAT MASTER', 'The Logistics Excel LOG-HO SEAT MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', '', 'HR', 20, 'LOG-OPS'),
      ('scm-rdcops-maker-checker', 'MAKER-CHECKER (RDC-OPS)', 'The Logistics Excel UPDATED RDC-OPS MOTHERDASHBOARD.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', '', 'MAKER/CHECKER', 10, 'RDC-OPS'),
      ('scm-hubops-maker-checker', 'MAKER-CHECKER (HUB OPS)', 'The Logistics Excel HUB MOTHER DASHBOARD-UPDATED.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', '', 'MAKER/CHECKER', 10, 'HUB OPS'),
      ('scm-rdcops-yes-no', 'YES-NO (RDC-OPS DAILY KRA)', 'The Logistics Excel UPDATED RDC-OPS MOTHERDASHBOARD.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', '', 'Y/N', 10, 'RDC-OPS'),
      ('scm-rdcops-tcode-master', 'T-CODE MASTER (RDC-OPS)', 'The Logistics Excel UPDATED RDC-OPS MOTHERDASHBOARD_.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', '', 'T_CODE', 10, 'RDC-OPS'),
      ('scm-rdcops-project-tracker', 'PROJECT TRACKER', 'V2RETAIL.KARMA.PROJECTS_REPORT (Karma app), a tab each (ACTIVE, COMPLETED): KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', '', 'PROJECT-TRACKER', 10, 'RDC-OPS'),
      ('scm-rdcops-seat-master', 'EMPLOYE SEAT MASTER', 'The Logistics Excel DW01 SEAT MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'HR', 10, 'RDC-OPS'),
      ('scm-rdcops-rdc-employee-master', 'RDC EMPLOYEE MASTER', 'The Logistics Excel EMPLOYEE MASTER- WAZIRPUR DC.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'HR', 20, 'RDC-OPS'),
      ('scm-rdcops-contract-vendor-master', 'CONTRACT VENDOR MASTER', 'The Logistics Excel VENDOR MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'HR', 30, 'RDC-OPS'),
      ('scm-rdcops-fooding-master', 'FOODING- VENDOR MASTER', 'The Logistics Excel FOODING MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'HR', 40, 'RDC-OPS'),
      ('scm-rdcops-mp-salary-structure', 'MP SALARY STRUCTURE MASTER', 'The Logistics Excel NEW SALARY STRUCTURE (2) (6).xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'HR', 50, 'RDC-OPS'),
      ('scm-rdcops-conveyance-master', 'CONVEYANCE MASTER', 'The Logistics Excel CONVAYENCE MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'HR', 60, 'RDC-OPS'),
      ('scm-rdcops-incentive-master', 'INCENTIVE STRUCTURE MASTER', 'The Logistics Excel DC INCENTIVE PLAN MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'HR', 70, 'RDC-OPS'),
      ('scm-rdcops-hht-master', 'HHT MASTER', 'The Logistics Excel Copy of HHT MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'CENTRAL', 10, 'RDC-OPS'),
      ('scm-rdcops-tvs-printer-master', 'TVS PRINTER', 'The Logistics Excel TVS PRINTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'CENTRAL', 12, 'RDC-OPS'),
      ('scm-rdcops-bora-sewing-machine-master', 'BORA SEWING MACHINE', 'The Logistics Excel BORA SEWING MACHINE MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'CENTRAL', 14, 'RDC-OPS'),
      ('scm-rdcops-desktop-laptop-master', 'DESKTOP/LAPTOP MASTER', 'The Logistics Excel DESKTOP MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'CENTRAL', 20, 'RDC-OPS'),
      ('scm-rdcops-barcode-printer-master', 'BARCODE PRINTER MASTER', 'The Logistics Excel BARCODE PRINTER MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'CENTRAL', 30, 'RDC-OPS'),
      ('scm-rdcops-cctv-master', 'CCTV CAMERA MASTER', 'The Logistics Excel CCTV CAMERA MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'CENTRAL', 40, 'RDC-OPS'),
      ('scm-rdcops-hpt-jack-master', 'HPT/WEIGHING JACK MASTER', 'The Logistics Excel HPT JACK MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'CENTRAL', 45, 'RDC-OPS'),
      ('scm-rdcops-reach-truck-master', 'REACH TRUCK MASTER (OWN/RENTED)', 'The Logistics Excel FORKLIFT MASTER DH24.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'CENTRAL', 50, 'RDC-OPS'),
      ('scm-rdcops-pallet-master', 'PALLET MASTER', 'The Logistics Excel PALLET MASTER.xlsb in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'CENTRAL', 55, 'RDC-OPS'),
      ('scm-rdcops-consumable-item-master', 'CONSUMABLE ITEM MASTER', 'The Logistics Excel 03-CONSUMABLE ITEM MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'CENTRAL', 60, 'RDC-OPS'),
      ('scm-rdcops-picking-trolley-master', 'PICKING/HELPER TROLLEY MASTER', 'The Logistics Excel PICKING TROLLEY MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'CENTRAL', 65, 'RDC-OPS'),
      ('scm-rdcops-fan-cooler-master', 'FAN/COOLER MASTER', 'The Logistics Excel FAN MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'CENTRAL', 70, 'RDC-OPS'),
      ('scm-rdcops-scrap-rate-master', 'RDC SCRAP RATE MASTER', 'The Logistics Excel RDC SCRAP RATE MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'CENTRAL', 75, 'RDC-OPS'),
      ('scm-rdcops-inward-tpt-vend-master', 'INWARD TRANSPORTER VEND MASTER', 'The Logistics Excel INWARD TRANSPORTER VEND MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'GATE ENTRY', 10, 'RDC-OPS'),
      ('scm-rdcops-gate-entry-checklist', 'GATE ENTRY CHECKLIST MASTER', 'The Logistics Excel GATE ENTRY CHECK LIST-MASTER.xlsb in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'GATE ENTRY', 20, 'RDC-OPS'),
      ('scm-rdcops-article-weight-master', 'ARTICLE WEIGHT MASTER', 'The Logistics Excel CENTRAL MAJ-CAT-WISE-ART-WISE WEIGHT-QC-RPT <latest>.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'RECEIVING', 10, 'RDC-OPS'),
      ('scm-rdcops-majcat-bin-density', 'MAJ CAT BIN DENSITY MASTER', 'The Logistics Excel Copy of MAJ CAT BIN-DENSITY MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'RECEIVING', 20, 'RDC-OPS'),
      ('scm-rdcops-vendor-location-master', 'VENDOR & LOCATION MASTER', 'The Logistics Excel VENDOR-MASTER-<latest>.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'RECEIVING', 30, 'RDC-OPS'),
      ('scm-rdcops-quality-checklist', 'QUALITY CHECKLIST MASTER', 'The Logistics Excel ARTICLE QC- CHECKLIST- - UPDATED.xls in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'QUALITY', 10, 'RDC-OPS'),
      ('scm-rdcops-store-hub-master', 'STORE & HUB MASTER', 'The Logistics Excel 01-NEW-HUB MASTER DATA TRACKER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'MSA', 10, 'RDC-OPS'),
      ('scm-rdcops-picking-schedule-master', 'PICKING SCHEDULE MASTER', 'The Logistics Excel PICKING SCHEDULE MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'MSA', 20, 'RDC-OPS'),
      ('scm-rdcops-bin-master', 'BIN MASTER', 'The Logistics Excel BIN MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'INVENTORY', 10, 'RDC-OPS'),
      ('scm-rdcops-article-master', 'ARTICLE MASTER', 'V2RETAIL.GOLD.RPT_ARTMST_<DIV>, a tab each (GM, KIDS, MENS, LADIES): KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'INVENTORY', 20, 'RDC-OPS'),
      ('scm-rdcops-storage-location-master', 'STORAGE LOCATION MASTER', 'The Logistics Excel STORAGE LOCATION MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'INVENTORY', 30, 'RDC-OPS'),
      ('scm-rdcops-sap-id-master', 'SAP-ID MASTER', 'The Logistics Excel SAP-ID MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'INVENTORY', 40, 'RDC-OPS'),
      ('scm-rdcops-tcode-auth-master', 'T-CODE AUTH MASTER', 'The Logistics Excel T-CODE AUTH MASTER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'INVENTORY', 50, 'RDC-OPS'),
      ('scm-rdcops-fire-extinguisher-master', 'FIRE EXTINGUISHER EXPIRY MASTER', 'The Logistics Excel FIRE EXTINGUISHER.xlsx in its own format: the Excel''s tabs and heading bands, KPI cards on top that follow the column filters, filters, freeze, sort and Excel download.', 'MASTER', 'LP/ADMIN', 20, 'RDC-OPS')) v(code, name, descr, parent, folder, ord, area)
  loop
    select f.id into fid
      from nav.folder f
      join nav.folder ms on ms.id = f.parent_id                       -- parent '' : the folder sits right under LOG-OPS / RDC-OPS
      join nav.folder lo on lo.id = case when r.parent = '' then f.parent_id else ms.parent_id end
      join nav.folder sc on sc.id = lo.parent_id
     where f.tree = 'dept:WAREHOUSE' and f.section = 'reports' and f.name = r.folder and not f.is_archived
       and (r.parent = '' or ms.name = r.parent) and lo.name = r.area and not lo.is_archived
       and sc.name = 'SCM' and sc.parent_id is null
     order by f.created_at limit 1;
    if fid is null then raise exception 'SCM > % > % > % not found', r.area, r.parent, r.folder; end if;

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
