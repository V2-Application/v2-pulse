-- Variant Explorer (pulse/modules/mis_var_explorer.py): the worker job that rebuilds its Snowflake summary tables
-- (V2RETAIL.PULSE.VAR_EXP_*) when a new day of the day-wise MIS facts is loaded. The job only checks and returns;
-- the build itself runs in a background thread of the worker.
insert into ops.job (code, name, schedule, next_run_at)
values ('var_explorer_build', 'Variant Explorer: rebuild the summary when a new day is loaded (05:00-15:00 IST)', 'every:10m', now())
on conflict (code) do nothing;
