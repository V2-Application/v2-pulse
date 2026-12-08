-- V2Pulse Postgres diagnosis (read-only; 30-Nov-2026). Run with tools\pg_diag.bat; output goes to logs\pg_diag.txt.
\pset pager off
\echo ==== database size, connections by state
select pg_size_pretty(pg_database_size('pulse')) as db_size;
select usename, state, count(*) from pg_stat_activity where datname = 'pulse' group by 1, 2 order by 3 desc;
\echo ==== longest-running / waiting sessions
select pid, usename, state, wait_event_type, wait_event, now() - xact_start as xact_age, now() - query_start as query_age,
       cardinality(pg_blocking_pids(pid)) as blocked_by, left(regexp_replace(query, '\s+', ' ', 'g'), 160) as query
  from pg_stat_activity where datname = 'pulse' and state <> 'idle' order by xact_start nulls last limit 25;
\echo ==== tables written most since stats reset (inserts / updates / deletes)
select schemaname || '.' || relname as tbl, n_tup_ins, n_tup_upd, n_tup_del, n_tup_hot_upd, n_live_tup, n_dead_tup,
       pg_size_pretty(pg_total_relation_size(relid)) as size, last_autovacuum, last_autoanalyze
  from pg_stat_user_tables order by n_tup_ins + n_tup_upd + n_tup_del desc limit 30;
\echo ==== largest tables
select schemaname || '.' || relname as tbl, pg_size_pretty(pg_total_relation_size(relid)) as size, n_live_tup, n_dead_tup
  from pg_stat_user_tables order by pg_total_relation_size(relid) desc limit 25;
\echo ==== checkpoints and WAL
select * from pg_stat_bgwriter;
select pg_current_wal_lsn(), pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), '0/0')) as wal_written_since_init;
select stats_reset from pg_stat_database where datname = 'pulse';
\echo ==== top statements (only if pg_stat_statements is installed)
select exists (select 1 from pg_extension where extname = 'pg_stat_statements') as has_pg_stat_statements;
