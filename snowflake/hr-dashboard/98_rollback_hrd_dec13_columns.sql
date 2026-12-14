-- =====================================================================================
-- ROLLBACK of 02_hrd_dec13_columns.sql (shared by local, dev and live). Roll the app back first (its spec reads the new columns).
-- Puts back the procedure from SP_V2PULSE_HRD_REFRESH_BAK_20261214B, drops the added columns of the dated copies, rebuilds the current date.
-- =====================================================================================
create or replace transient table V2RETAIL.PULSE.HRD_TMP_DDL as
select get_ddl('procedure', 'V2RETAIL.PULSE.SP_V2PULSE_HRD_REFRESH_BAK_20261214B(DATE, BOOLEAN)') OLD_DDL;

execute immediate $$
declare b varchar;
begin
  b := (select replace(OLD_DDL, 'PROCEDURE "SP_V2PULSE_HRD_REFRESH_BAK_20261214B"(', 'PROCEDURE V2RETAIL.PULSE.SP_V2PULSE_HRD_REFRESH(') from V2RETAIL.PULSE.HRD_TMP_DDL);
  execute immediate :b;
  drop table V2RETAIL.PULSE.HRD_TMP_DDL;
  return 'done';
end;
$$;
grant ownership on procedure V2RETAIL.PULSE.SP_V2PULSE_HRD_REFRESH(DATE, BOOLEAN) to role DATA_PLATFORM_ADMIN copy current grants;

alter table V2RETAIL.PULSE.HRD_DASH_H drop column C158, C159, C160, C161, C162, C163;
alter table V2RETAIL.PULSE.HRD_CLUSTER_H drop column C143, C144, C145, C146, C147, C148;
alter table V2RETAIL.PULSE.HRD_REG_H drop column C143, C144, C145, C146, C147, C148;
alter table V2RETAIL.PULSE.HRD_ZONE_H drop column C143, C144, C145, C146, C147, C148;

call V2RETAIL.PULSE.SP_V2PULSE_HRD_RUN();
