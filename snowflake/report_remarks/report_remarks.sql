-- Report remarks copied from V2Pulse (pulse/modules/remarks.py, worker job remarks_sync, every 5 min, MERGE on REMARK_ID).
-- One row per remark; a status change or delete updates the row (DELETED_AT set, the row is kept). Times are IST.
-- Created 21-Dec-2026 as DATA_PLATFORM_ADMIN.
create table if not exists V2RETAIL.PULSE.REPORT_REMARKS (
  REMARK_ID        varchar(36) not null primary key,
  PAGE_KEY         varchar(300) not null,      -- Pulse page path, e.g. /reports/view/rxl-report
  PAGE_TITLE       varchar(300),
  REPORT_CODE      varchar(200),               -- report / master code when the page has one
  REMARK           varchar(4000),
  EMP_CODE         varchar(20),
  EMP_NAME         varchar(120),
  CREATED_AT       timestamp_ntz,
  STATUS           varchar(10),                -- OPEN | DONE
  MARKED_BY        varchar(20),                -- who last marked it Done or reopened it
  MARKED_BY_NAME   varchar(120),
  MARKED_AT        timestamp_ntz,
  ATTACHMENT_NAME  varchar(200),               -- the file stays on the Pulse server; open it from the Remarks panel
  ATTACHMENT_SIZE  number(12, 0),
  DELETED_AT       timestamp_ntz,
  DELETED_BY       varchar(20),
  SYNCED_AT        timestamp_ntz
) comment = 'V2Pulse report remarks (Remarks panel on every report page), copied from Pulse every 5 min. Times IST.';

create or replace view V2RETAIL.PULSE.V_REPORT_REMARKS comment = 'V2Pulse report remarks, live ones only (deleted left out). Times IST.' as
select REMARK_ID, PAGE_TITLE, PAGE_KEY, REPORT_CODE, REMARK, EMP_CODE, EMP_NAME, CREATED_AT, STATUS, MARKED_BY, MARKED_BY_NAME,
       MARKED_AT, ATTACHMENT_NAME, ATTACHMENT_SIZE,
       datediff(hour, CREATED_AT, coalesce(iff(STATUS = 'DONE', MARKED_AT, null), convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz)) AGE_HOURS
from V2RETAIL.PULSE.REPORT_REMARKS
where DELETED_AT is null;

grant select, insert, update on table V2RETAIL.PULSE.REPORT_REMARKS to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_REPORT_REMARKS to role PULSE_SVC_ROLE;
