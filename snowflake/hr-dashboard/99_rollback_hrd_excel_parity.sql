-- =====================================================================================
-- ROLLBACK of 01_hrd_excel_parity.sql (shared by local, dev and live)
-- Puts back the procedure from SP_V2PULSE_HRD_REFRESH_BAK_20261214, drops the new views, rebuilds the current date.
-- Roll the app back first (its spec reads HRD_PUNCHD / HRD_EMP).
-- =====================================================================================
create or replace transient table V2RETAIL.PULSE.HRD_TMP_DDL as
select get_ddl('procedure', 'V2RETAIL.PULSE.SP_V2PULSE_HRD_REFRESH_BAK_20261214(DATE, BOOLEAN)') OLD_DDL;

execute immediate $$
declare b varchar;
begin
  b := (select replace(OLD_DDL, 'PROCEDURE "SP_V2PULSE_HRD_REFRESH_BAK_20261214"(', 'PROCEDURE V2RETAIL.PULSE.SP_V2PULSE_HRD_REFRESH(') from V2RETAIL.PULSE.HRD_TMP_DDL);
  execute immediate :b;
  drop table V2RETAIL.PULSE.HRD_TMP_DDL;
  return 'procedure restored';
end;
$$;
grant ownership on procedure V2RETAIL.PULSE.SP_V2PULSE_HRD_REFRESH(DATE, BOOLEAN) to role DATA_PLATFORM_ADMIN copy current grants;

drop view if exists V2RETAIL.PULSE.HRD_PUNCHD;
drop view if exists V2RETAIL.PULSE.HRD_PUNCHD_H;
drop view if exists V2RETAIL.PULSE.HRD_EMP;
drop view if exists V2RETAIL.PULSE.HRD_EMP_H;

call V2RETAIL.PULSE.SP_V2PULSE_HRD_RUN();
