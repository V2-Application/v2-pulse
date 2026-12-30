-- Karma (Supabase project TaskTrackerKarma) -> Snowflake V2RETAIL.KARMA sync: hardening applied 24-Dec-2026.
-- This is POSTGRES sql for the Karma Supabase database, not Snowflake. It is already applied there (migrations
-- snowflake_sync_hardening_yes_no and snowflake_sync_watchdog); the copy here is the record. See README.md.

-- 1. Build the Yes/No snapshot in item_id order, so the sync's keyset pages read neighbouring heap pages
--    (it was about one random page per row: 3.4s per 5,000-row page against PostgREST's 8s limit).
CREATE OR REPLACE FUNCTION public.refresh_yes_no_snapshot()
 RETURNS integer
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
DECLARE n int;
BEGIN
  PERFORM set_config('statement_timeout','0',true);   -- SET LOCAL for this txn
  TRUNCATE public.yes_no_export_snapshot;
  INSERT INTO public.yes_no_export_snapshot SELECT * FROM public.view_yes_no_export_report ORDER BY item_id;
  GET DIAGNOSTICS n = ROW_COUNT;
  RETURN n;
END $function$;

-- 2. One place that calls the snowflake-sync edge function, holding the connection for 120s
--    (the default 5s pg_net timeout hung up on the function while it was still working).
CREATE OR REPLACE FUNCTION public.snowflake_sync_chain(p_body jsonb)
 RETURNS bigint
 LANGUAGE sql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
  select net.http_post(
    url := 'https://bwrqhzdspzcxswrbcfsx.supabase.co/functions/v1/snowflake-sync',
    headers := jsonb_build_object('Content-Type','application/json',
               'x-sync-secret',(select decrypted_secret from vault.decrypted_secrets where name='snowflake_sync_shared')),
    body := p_body,
    timeout_milliseconds := 120000);
$function$;
REVOKE ALL ON FUNCTION public.snowflake_sync_chain(jsonb) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.snowflake_sync_chain(jsonb) TO service_role;

-- 3. The nightly Yes/No and All Tasks jobs (22:30 UTC = 04:00 IST) use it.
SELECT cron.alter_job((select jobid from cron.job where jobname = 'snowflake-karma-yes-no'), command := $c$SET statement_timeout=0;
select public.refresh_yes_no_snapshot();
select public.snowflake_sync_chain('{"tables":["yes_no_export_snapshot"]}'::jsonb);$c$);
SELECT cron.alter_job((select jobid from cron.job where jobname = 'snowflake-karma-tasks'), command := $c$SET statement_timeout=0;
select public.refresh_all_tasks_export_snapshot();
select public.snowflake_sync_chain('{"tables":["all_tasks_export_snapshot"]}'::jsonb);$c$);

-- 4. Resume support. An edge worker gets ~2s of CPU and was killed without a trace ("CPU Time exceeded").
--    The function saves where it is (resume) and stops as 'paused' before the budget runs out;
--    the watchdog re-posts paused runs and runs whose worker died.
ALTER TABLE public.snowflake_sync_logs
  ADD COLUMN IF NOT EXISTS resume jsonb,
  ADD COLUMN IF NOT EXISTS resumed_at timestamptz;

CREATE OR REPLACE FUNCTION public.snowflake_sync_watchdog()
 RETURNS integer
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
DECLARE r record; v_body jsonb; n int := 0;
BEGIN
  FOR r IN
    SELECT DISTINCT ON (run_id) id, run_id, source_table, status, started_at, resume, resumed_at
    FROM snowflake_sync_logs
    WHERE started_at > now() - interval '6 hours' AND run_id IS NOT NULL
    ORDER BY run_id, started_at DESC
  LOOP
    IF r.status = 'running' AND r.started_at < now() - interval '3 minutes' THEN
      -- worker died (or the continuation call never arrived): continue from the last saved position of this run
      v_body := coalesce(r.resume,
        (SELECT l.resume FROM snowflake_sync_logs l WHERE l.run_id = r.run_id AND l.resume IS NOT NULL ORDER BY l.started_at DESC LIMIT 1),
        jsonb_build_object('runId', r.run_id, 'tables', jsonb_build_array(r.source_table)));
      UPDATE snowflake_sync_logs SET status = 'paused', resume = v_body,
             error_text = coalesce(error_text, 'worker ended without a result; resumed by watchdog')
       WHERE id = r.id;
    ELSIF r.status = 'paused' AND r.resume IS NOT NULL THEN
      v_body := r.resume;
      IF r.resumed_at IS NOT NULL AND r.resumed_at > now() - interval '60 seconds' THEN CONTINUE; END IF;
    ELSE
      CONTINUE;
    END IF;
    IF (SELECT count(*) FROM snowflake_sync_logs l WHERE l.run_id = r.run_id) > 400 THEN
      UPDATE snowflake_sync_logs SET status = 'error', ended_at = now(),
             error_text = 'watchdog gave up: more than 400 invocations in this run' WHERE id = r.id;
      UPDATE snowflake_sync_config SET last_status = 'error', last_run_at = now() WHERE source_table = r.source_table;
      CONTINUE;
    END IF;
    UPDATE snowflake_sync_logs SET resumed_at = now() WHERE id = r.id;
    PERFORM public.snowflake_sync_chain(v_body);
    n := n + 1;
  END LOOP;
  RETURN n;
END $function$;
REVOKE ALL ON FUNCTION public.snowflake_sync_watchdog() FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.snowflake_sync_watchdog() TO service_role;

SELECT cron.schedule('snowflake-sync-watchdog', '20 seconds', 'select public.snowflake_sync_watchdog();');
