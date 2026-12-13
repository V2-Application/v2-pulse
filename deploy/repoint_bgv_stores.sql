-- LOCAL STAFF BGV GAP REPORT: show store rows only, candidate list as the main source.
-- Needs V2RETAIL.PULSE.V_HR_LOCAL_STAFF_BGV_GAP_STORES (snowflake/hr-local-bgv/01_v_hr_local_staff_bgv_gap_stores.sql).
-- Column names are unchanged, so only source_object and description change.
update mst.master
   set source_object = 'V2RETAIL.PULSE.V_HR_LOCAL_STAFF_BGV_GAP_STORES',
       description = 'Local staff joining approval (BGV) gap, one row per store, from the HRMS Candidate List: '
                  || 'LP (audit), CM (cluster manager) and HR approval status counts with pending ageing (<=2 days / >2 days), '
                  || 'plus seat BGT / ACT. Hierarchy from HR store hierarchy. CM counts only LP-approved candidates, '
                  || 'HR only CM-approved. Status ids 1 Approved, 2 Rejected, 4 Pending.'
 where code = 'hr-local-staff-bgv-gap-report';
