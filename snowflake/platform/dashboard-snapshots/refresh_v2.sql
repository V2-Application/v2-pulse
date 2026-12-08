-- 30-Nov-2026: snapshot refresh only REPLACES a snapshot when its data changed (user: "keep it in mart and optimise").
-- Every run still rebuilds <snap>__NEW from <view>_LIVE, then compares a hash of all columns EXCEPT time-only ones
-- (aging / ageing / days / last refreshed / snapshot time) with the hash of the snapshot in use. Same hash on the same
-- IST day -> the snapshot is left untouched, so its change time does not move and Pulse Mart does not re-copy it.
-- The first run of a new day always replaces it (aging moves at midnight). Run as DATA_PLATFORM_ADMIN.
alter table V2RETAIL.PULSE.SNAP_CONFIG add column if not exists DATA_HASH varchar;
alter table V2RETAIL.PULSE.SNAP_CONFIG add column if not exists LAST_SWAP_DAY date;
alter table V2RETAIL.PULSE.SNAP_LOG add column if not exists ACTION varchar;

create or replace procedure V2RETAIL.PULSE.SP_SNAP_REFRESH_ALL()
returns varchar language sql execute as owner as
$$
declare
  c cursor for select VIEW_NAME, SNAP_TABLE, DATA_HASH, LAST_SWAP_DAY from V2RETAIL.PULSE.SNAP_CONFIG where ENABLED order by ORD;
  swapped number default 0; kept number default 0; bad number default 0;
  t0 timestamp_ltz; n number; secs number; msg varchar; cols varchar; h varchar; today date;
begin
  today := convert_timezone('Asia/Kolkata', current_timestamp())::date;
  for r in c do
    let v varchar := r.VIEW_NAME;
    let s varchar := r.SNAP_TABLE;
    let old_hash varchar := r.DATA_HASH;
    let last_day date := r.LAST_SWAP_DAY;
    let fq varchar := 'V2RETAIL.PULSE.' || s;
    let fq_new varchar := 'V2RETAIL.PULSE.' || s || '__NEW';
    let new_name varchar := s || '__NEW';
    t0 := current_timestamp();
    begin
      execute immediate 'create or replace transient table ' || fq_new ||
        ' data_retention_time_in_days = 0 as select * from V2RETAIL.PULSE.' || v || '_LIVE';
      cols := (select coalesce(listagg('"' || column_name || '"', ', ') within group (order by ordinal_position), '1')
                 from V2RETAIL.INFORMATION_SCHEMA.COLUMNS
                where table_schema = 'PULSE' and table_name = :new_name
                  and not regexp_like(column_name, '.*(AGING|AGEING|AGE_DAYS|AGE_BAND|LAST_REFRESHED|REFRESHED_AT|SNAP_TAKEN|DAYS_AT|DAYS_SINCE).*'));
      let rs resultset := (execute immediate 'select to_varchar(hash_agg(' || cols || ')), count(*) from ' || fq_new);
      let cur cursor for rs;
      open cur;
      fetch cur into h, n;
      close cur;
      if (h = old_hash and last_day = today) then
        execute immediate 'drop table ' || fq_new;
        secs := datediff('second', t0, current_timestamp());
        insert into V2RETAIL.PULSE.SNAP_LOG (VIEW_NAME, ROWS_, SECONDS, ACTION) select :v, :n, :secs, 'unchanged';
        kept := kept + 1;
      else
        execute immediate 'create or replace transient table ' || fq ||
          ' data_retention_time_in_days = 0 copy grants as select * from ' || fq_new;
        execute immediate 'drop table ' || fq_new;
        update V2RETAIL.PULSE.SNAP_CONFIG set DATA_HASH = :h, LAST_SWAP_DAY = :today where VIEW_NAME = :v;
        secs := datediff('second', t0, current_timestamp());
        insert into V2RETAIL.PULSE.SNAP_LOG (VIEW_NAME, ROWS_, SECONDS, ACTION) select :v, :n, :secs, 'replaced';
        swapped := swapped + 1;
      end if;
    exception when other then
      secs := datediff('second', t0, current_timestamp());
      msg := left(sqlerrm, 1000);
      insert into V2RETAIL.PULSE.SNAP_LOG (VIEW_NAME, SECONDS, ERROR, ACTION) select :v, :secs, :msg, 'failed';
      bad := bad + 1;
    end;
  end for;
  return swapped || ' replaced, ' || kept || ' unchanged, ' || bad || ' failed';
end;
$$;
grant usage on procedure V2RETAIL.PULSE.SP_SNAP_REFRESH_ALL() to role ACCOUNTADMIN;
