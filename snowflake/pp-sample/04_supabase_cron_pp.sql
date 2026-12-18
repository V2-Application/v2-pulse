-- =====================================================================================
-- PP SAMPLE -> Snowflake, schedule (Supabase project v2srm). APPLIED 16-Dec-2026 as migration
-- cron_push_srm_pp_to_snowflake (cron jobid 1147). Times are UTC: 02/05/08/11 UTC =
-- 07:30 / 10:30 / 13:30 / 16:30 IST. force=1 so each slot refreshes today's snapshot.
-- Same vault-key pattern as push-srm-ppt-presentations-to-snowflake.
-- Undo: select cron.unschedule('push-srm-pp-to-snowflake');
-- =====================================================================================
select cron.schedule(
  'push-srm-pp-to-snowflake',
  '0 2,5,8,11 * * *',
  $cron$
  select net.http_post(
    url := 'https://pymdqnnwwxrgeolvgvgv.supabase.co/functions/v1/push-srm-reports-to-snowflake?report=pp&force=1',
    headers := ('{"Content-Type":"application/json","apikey":"'
                || (select decrypted_secret from vault.decrypted_secrets where name = 'SUPABASE_ANON_KEY')
                || '","Authorization":"Bearer '
                || (select decrypted_secret from vault.decrypted_secrets where name = 'SUPABASE_ANON_KEY')
                || '"}')::jsonb,
    body := '{}'::jsonb
  );
  $cron$
);
