use warehouse V2_WH;
create table if not exists V2RETAIL.BRONZE.HRMS_RESIGN_CHECKLIST_MASTER (
  "EmployeeResignationChecklistMasterId" NUMBER(38,0), "ResignationChecklist" TEXT, "IsActive" BOOLEAN, "IsDeleted" BOOLEAN,
  "LastUpdatedBy" TEXT, "LastUpdatedOn" TIMESTAMP_NTZ, "CreatedOn" TIMESTAMP_NTZ, "CreatedBy" TEXT, "CheckListName" TEXT, "IsAttachment" BOOLEAN
) comment='16-Dec-2026: HRMS dbo.EmployeeResignationChecklistMaster (6 separation checklist items; 5 = No Dues form submitted = NOC) via HRMS sync (tables.json master).';
create table if not exists V2RETAIL.BRONZE.HRMS_RESIGN_CHECKLIST_RESPONSE (
  "EmployeeResignationChecklistResponseId" NUMBER(38,0), "ResignationChecklistResponse" BOOLEAN, "EmployeeResignationChecklistMasterId" NUMBER(38,0),
  "EmployeeId" TEXT, "LastUpdatedBy" TEXT, "LastUpdatedOn" TIMESTAMP_NTZ, "CreatedOn" TIMESTAMP_NTZ, "CreatedBy" TEXT, "Attachment" TEXT
) comment='16-Dec-2026: HRMS dbo.EmployeeResignationChecklistResponse (per employee checklist answers at inactivation; filled 05-Jan to 13-May-2026) via HRMS sync (tables.json master).';
create table if not exists V2RETAIL.BRONZE.HRMS_NOC_REVIEW_BATCH (
  "BatchId" NUMBER(38,0), "FileName" TEXT, "TotalRows" NUMBER(38,0), "UploadedBy" TEXT, "UploadedOn" TIMESTAMP_NTZ, "IsDeleted" BOOLEAN
) comment='16-Dec-2026: HRMS dbo.NocReviewBatch (NOC review uploads, new module 09-Dec-2026) via HRMS sync (tables.json master).';
create table if not exists V2RETAIL.BRONZE.HRMS_NOC_REVIEW_ITEM (
  "ItemId" NUMBER(38,0), "BatchId" NUMBER(38,0), "RowNo" NUMBER(38,0), "Ecode" TEXT, "EmployeeName" TEXT, "Department" TEXT, "Designation" TEXT,
  "StoreCode" TEXT, "Location" TEXT, "DateOfLeaving" DATE, "AttachmentUrl" TEXT, "AiState" TEXT, "AiStatus" TEXT, "IsNocForm" BOOLEAN,
  "EcodeMatch" TEXT, "NameMatch" TEXT, "DepartmentMatch" TEXT, "DesignationMatch" TEXT, "DolMatch" TEXT,
  "StoreMgrSigned" BOOLEAN, "AccountsSigned" BOOLEAN, "LpSigned" BOOLEAN, "LobmSigned" BOOLEAN, "NoDuesAllRows" TEXT, "DuesPending" BOOLEAN,
  "SignaturesPresent" TEXT, "SignatureCount" NUMBER(38,0), "StoreStampPresent" BOOLEAN, "LpStampPresent" BOOLEAN, "StampCount" NUMBER(38,0), "StampPresent" BOOLEAN,
  "HandoverFilled" TEXT, "ExtractedEcode" TEXT, "ExtractedName" TEXT, "ExtractedDept" TEXT, "ExtractedDesg" TEXT, "ExtractedDoj" TEXT,
  "ExtractedResignDate" TEXT, "ExtractedLastWorking" TEXT, "ExtractedRelieving" TEXT, "AiRemarks" TEXT, "AiError" TEXT, "AiModel" TEXT,
  "AiInputTokens" NUMBER(38,0), "AiOutputTokens" NUMBER(38,0), "AiReviewedOn" TIMESTAMP_NTZ, "FinalStatus" TEXT, "HrRemarks" TEXT, "ReviewedBy" TEXT, "ReviewedOn" TIMESTAMP_NTZ
) comment='16-Dec-2026: HRMS dbo.NocReviewItem (NOC form review per employee, new module 09-Dec-2026) via HRMS sync (tables.json master). SheetRowJson (raw uploaded sheet row) deliberately NOT created, so the sync never loads it.';
grant select, insert, delete on table V2RETAIL.BRONZE.HRMS_RESIGN_CHECKLIST_MASTER to role HRMS_SYNC_ROLE;
grant select, insert, delete on table V2RETAIL.BRONZE.HRMS_RESIGN_CHECKLIST_RESPONSE to role HRMS_SYNC_ROLE;
grant select, insert, delete on table V2RETAIL.BRONZE.HRMS_NOC_REVIEW_BATCH to role HRMS_SYNC_ROLE;
grant select, insert, delete on table V2RETAIL.BRONZE.HRMS_NOC_REVIEW_ITEM to role HRMS_SYNC_ROLE;
