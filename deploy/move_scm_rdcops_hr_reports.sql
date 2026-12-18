set client_encoding = 'UTF8';
-- Reports > SCM (dept:WAREHOUSE) > SCM > RDC-OPS, 17-Dec-2026 (V64150: "all the above hr reports will be in this folder
-- SCM > SCM > RDC-OPS > MASTER > HR"): the 7 RDC-OPS HR master reports were first filed in RDC-OPS > HR; they now go in
-- RDC-OPS > MASTER > HR (add_scm_master_reports.sql, "parent": "MASTER" in snowflake/scm-masters/load_scm_masters.py).
-- This takes their placements out of RDC-OPS > HR (the folder right under RDC-OPS, not MASTER > HR). The folder and anything
-- else in it stay. Idempotent; run at start-up after add_scm_master_reports.sql (seed.DEPLOY_FOLDER_SQL).
do $$
declare
  n int;
begin
  delete from nav.item i
   using nav.folder f, nav.folder lo, nav.folder sc, rpt.report r
   where i.folder_id = f.id and f.parent_id = lo.id and lo.parent_id = sc.id and r.id = i.report_id
     and f.tree = 'dept:WAREHOUSE' and f.section = 'reports' and f.name = 'HR'
     and lo.name = 'RDC-OPS' and sc.name = 'SCM' and sc.parent_id is null and lo.tree = 'dept:WAREHOUSE'
     and r.code in ('scm-rdcops-seat-master', 'scm-rdcops-rdc-employee-master', 'scm-rdcops-contract-vendor-master',
                    'scm-rdcops-fooding-master', 'scm-rdcops-mp-salary-structure', 'scm-rdcops-conveyance-master',
                    'scm-rdcops-incentive-master');
  get diagnostics n = row_count;
  raise notice 'Removed % report placement(s) from RDC-OPS > HR', n;
end $$;

-- Undo: run add_scm_master_reports.sql from a load_scm_masters.py with those 7 reports' "parent" back to "" (files them in RDC-OPS > HR).
