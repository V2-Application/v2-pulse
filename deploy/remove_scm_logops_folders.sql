set client_encoding = 'UTF8';
-- Reports > SCM (dept:WAREHOUSE) > SCM > LOG-OPS, 17-Dec-2026 (V64150: "remove these folders"): delete (archive, as the app's folder
-- Delete does) these folders, with the report placements in them:
--   LOG-OPS > PLANNING                      ALLOCATION PLANNING SUMMARY, ALLOCATION PLANNING SUMMARY - KOL
--   LOG-OPS > REPORT FORMATS, REVIEW SCORE CARD, DEPT STRUCTURE   (empty; made in the library, not by code - 17-Dec-2026 "REMOVE")
--   LOG-OPS > MASTER > 08-PETRO CARD MASTER       FUEL RECONCILIATION REPORT
--                    > 09-SERVICE MASTER          VEHICLE SERVICE MASTER
--                    > 11-SCHEDULE MASTER         SCHEDULE MASTER 2026
--                    > 12-DOCUMENT MASTER         (empty)
--                    > 14-BIN MASTER              (empty)
--                    > 15-PETRO PUMP MASTER       PETROL PUMP MASTER, AUTHORIZED PETROL PUMP
--                    > 16-VEHICLE CAPACITY MASTER VEHICLE CAPACITY MASTER
--                    > 17-VEHICLE GPS MASTER      VEHICLE GPS MASTER
--                    > 19-TPT RATE MASTER         INWARD / OUTWARD TRANSPORTER VENDOR MASTER, TRANSPORTER BIDDING TRACKER
--                    > 06-FASTAG MASTER           FASTAG MASTER   (18-Dec-2026, V64150: "remove the folder")
--                    > 04-STORE MASTER            RDC-HUB-STORE MASTER (stays in 13-RDC-HUB-ST MASTER)   (21-Dec-2026, V64150:
--                    > 05-EV MASTER               EV VEHICLE MASTER-2026                                   "remove these two folder")
-- and (18-Dec-2026, V64150: "remove this report") ALL VEHICLE ONLINE PAPER MASTER REPORT-JAN 2026 (scm-vehicle-online-paper-jan26)
-- out of every folder it is in (01-VEHICLE MASTER); and (21-Dec-2026, V64150: "FRK-CLA HIERARCHY TO CLA HIERARCHY") FRK-CLA HIERARCHY
-- (scm-logops-frk-cla-hr) out of LOG-OPS > HR - CLA HIERARCHY (scm-logops-cla-hr, tabs DW01 / DH24) takes its place there
-- (add_scm_master_reports.sql) and its old page opens the new one (scm_masters.ALIASES); and (24-Dec-2026, V64150: "combine mxl & sxl
-- into one report with two tabs") ROUTE MASTER - 19 HUBS (SXL) (scm-route-master-sxl) out of LOG-OPS > MASTER > 02-ROUTE MASTER -
-- ROUTE MASTER (scm-route-master, tabs MXL / SXL) takes its place and its old page opens that one.
-- The reports (rpt.report scm-*) and their pages /scm-master/<code> stay; they are only no longer in the library. They are no longer
-- made or filed by add_scm_logops_masters.sql / add_scm_master_reports.sql ("folders": [] in snowflake/scm-masters/load_scm_masters.py).
-- Idempotent (an archived folder is not found again); run at start-up after those two (seed.DEPLOY_FOLDER_SQL).
do $$
declare
  lo   uuid;
  ms   uuid;
  ids  uuid[];
  n    int;
begin
  select l.id into lo
    from nav.folder l join nav.folder sc on sc.id = l.parent_id
   where l.tree = 'dept:WAREHOUSE' and l.section = 'reports' and l.name = 'LOG-OPS' and not l.is_archived
     and sc.name = 'SCM' and sc.parent_id is null and not sc.is_archived
   order by l.created_at limit 1;
  if lo is null then return; end if;
  select id into ms from nav.folder where parent_id = lo and name = 'MASTER' and not is_archived order by created_at limit 1;

  delete from nav.item i using rpt.report r
   where r.id = i.report_id and r.code = 'scm-vehicle-online-paper-jan26';
  get diagnostics n = row_count;
  if n > 0 then raise notice 'Removed % placement(s) of ALL VEHICLE ONLINE PAPER MASTER REPORT-JAN 2026', n; end if;

  -- only once CLA HIERARCHY is filed in its place
  if exists (select 1 from nav.item i join rpt.report r on r.id = i.report_id where r.code = 'scm-logops-cla-hr') then
    delete from nav.item i using rpt.report r
     where r.id = i.report_id and r.code = 'scm-logops-frk-cla-hr';
    get diagnostics n = row_count;
    if n > 0 then raise notice 'Removed % placement(s) of FRK-CLA HIERARCHY', n; end if;
  end if;

  -- 24-Dec-2026: ROUTE MASTER (scm-route-master) has the SXL route master as its SXL tab
  if exists (select 1 from nav.item i join rpt.report r on r.id = i.report_id where r.code = 'scm-route-master') then
    delete from nav.item i using rpt.report r
     where r.id = i.report_id and r.code = 'scm-route-master-sxl';
    get diagnostics n = row_count;
    if n > 0 then raise notice 'Removed % placement(s) of ROUTE MASTER - 19 HUBS (SXL)', n; end if;
  end if;

  select coalesce(array_agg(id), '{}') into ids from nav.folder
   where not is_archived
     and ((parent_id = lo and upper(btrim(name)) in ('PLANNING', 'REPORT FORMATS', 'REVIEW SCORE CARD', 'DEPT STRUCTURE'))
       or (ms is not null and parent_id = ms and upper(btrim(name)) in
           ('08-PETRO CARD MASTER', '09-SERVICE MASTER', '11-SCHEDULE MASTER', '12-DOCUMENT MASTER', '14-BIN MASTER',
            '15-PETRO PUMP MASTER', '16-VEHICLE CAPACITY MASTER', '17-VEHICLE GPS MASTER', '19-TPT RATE MASTER',
            '06-FASTAG MASTER', '04-STORE MASTER', '05-EV MASTER')));
  if cardinality(ids) = 0 then return; end if;

  delete from nav.item i using nav.folder f
   where f.id = i.folder_id and (f.id = any(ids) or exists (select 1 from nav.folder p where p.id = any(ids) and f.path like p.path || '%'));
  get diagnostics n = row_count;
  raise notice 'Removed % report placement(s)', n;

  update nav.folder set is_archived = true, updated_at = now()
   where id = any(ids) or exists (select 1 from nav.folder p where p.id = any(ids) and nav.folder.path like p.path || '%');
  get diagnostics n = row_count;
  raise notice 'Deleted (archived) % folder(s)', n;
end $$;

-- Undo: un-archive the folders (updated_at today, names above) and run add_scm_master_reports.sql from a load_scm_masters.py with their
-- old "folders" back; the placements are filed again.
