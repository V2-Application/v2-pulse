-- Hard caps: every warehouse has a ceiling; account default covers new warehouses.
alter warehouse CRM_INGEST_WH set statement_timeout_in_seconds = 1800;
alter warehouse PULSE_WH set statement_timeout_in_seconds = 600;
alter account set statement_timeout_in_seconds = 7200;

create schema if not exists V2RETAIL.WH_GUARD comment = 'Automatic runaway-query guard for shared warehouses (2026-11-23). See WH_GUARD.CANCEL_LOG.';

create table if not exists V2RETAIL.WH_GUARD.CANCEL_LOG (
  logged_at timestamp_ltz default current_timestamp(),
  query_id string, warehouse_name string, user_name string, role_name string,
  started_at timestamp_ltz, elapsed_s number, queued_behind number,
  query_text string, result string);

create table if not exists V2RETAIL.WH_GUARD.CONFIG (
  warehouse_name string, max_person_s number, enabled boolean);
merge into V2RETAIL.WH_GUARD.CONFIG t using (
  select column1 w, column2 s from values ('COMPUTE_WH',1800),('V2_WH',1800),('SHARED_XS_WH',1800),('AKS_WH_L',1800)) s
on t.warehouse_name = s.w
when not matched then insert values (s.w, s.s, true);

create or replace procedure V2RETAIL.WH_GUARD.SP_CANCEL_RUNAWAY(dry_run boolean)
returns string language sql execute as caller as
$$
declare
  n_cancel number default 0;
  res string;
  c cursor for
    with qh as (
      select * from table(V2RETAIL.information_schema.query_history(
        end_time_range_start => dateadd('hour', -24, current_timestamp()), result_limit => 10000))
      where execution_status in ('RUNNING','QUEUED')),
    queued as (select warehouse_name, count(*) n from qh where execution_status = 'QUEUED' group by 1),
    people as (select name from snowflake.account_usage.users where deleted_on is null and type = 'PERSON')
    select r.query_id, r.warehouse_name, r.user_name, r.role_name, r.start_time,
           datediff('second', r.start_time, current_timestamp()) el, q.n qn,
           substr(r.query_text, 1, 2000) qt
      from qh r
      join V2RETAIL.WH_GUARD.CONFIG cfg on cfg.warehouse_name = r.warehouse_name and cfg.enabled
      join queued q on q.warehouse_name = r.warehouse_name
      join people p on p.name = r.user_name
     where r.execution_status = 'RUNNING'
       and datediff('second', r.start_time, current_timestamp()) > cfg.max_person_s;
begin
  for x in c do
    let qid string := x.query_id;
    if (dry_run) then
      res := 'DRY_RUN';
    else
      res := (select system$cancel_query(:qid));
    end if;
    insert into V2RETAIL.WH_GUARD.CANCEL_LOG (query_id, warehouse_name, user_name, role_name, started_at, elapsed_s, queued_behind, query_text, result)
      values (:qid, x.warehouse_name, x.user_name, x.role_name, x.start_time, x.el, x.qn, x.qt, :res);
    n_cancel := n_cancel + 1;
  end for;
  return n_cancel || ' runaway quer' || iff(n_cancel = 1, 'y', 'ies') || iff(dry_run, ' found (dry run)', ' cancelled');
end;
$$;

create or replace task V2RETAIL.WH_GUARD.TSK_CANCEL_RUNAWAY
  user_task_managed_initial_warehouse_size = 'XSMALL'
  schedule = '5 minute'
  comment = 'Every 5 min: cancel PERSON ad-hoc queries running > CONFIG.max_person_s while others queue on the same warehouse. Logged in CANCEL_LOG.'
as call V2RETAIL.WH_GUARD.SP_CANCEL_RUNAWAY(false);

call V2RETAIL.WH_GUARD.SP_CANCEL_RUNAWAY(true);
alter task V2RETAIL.WH_GUARD.TSK_CANCEL_RUNAWAY resume;
show parameters like 'STATEMENT_TIMEOUT_IN_SECONDS' in account;
