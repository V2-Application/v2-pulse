use warehouse AKS_WH_XS;
create table if not exists V2RETAIL.BRONZE.HRMS_GEO_ATTENDANCE_APPROVAL (
  "Id" NUMBER(38,0), "EmployeeId" NUMBER(38,0), "PunchDate" DATE,
  "ManagerApprovalStatusId" NUMBER(38,0), "ManagerApproverId" TEXT, "ManagerApprovalOn" TIMESTAMP_NTZ, "ManagerRemarks" TEXT,
  "MasterApprovalStatusId" NUMBER(38,0), "MasterApproverId" TEXT, "MasterApprovalOn" TIMESTAMP_NTZ, "MasterRemarks" TEXT,
  "FinalStatusId" NUMBER(38,0), "CreatedOn" TIMESTAMP_NTZ, "LastUpdatedOn" TIMESTAMP_NTZ
) comment='14-Dec-2026: HRMS dbo.GeoAttendanceApproval (geo-fence attendance approvals: manager + master approval, final status) via HRMS sync (tables.json master).';
grant select, insert, delete on table V2RETAIL.BRONZE.HRMS_GEO_ATTENDANCE_APPROVAL to role HRMS_SYNC_ROLE
