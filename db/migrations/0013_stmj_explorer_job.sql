-- ST-MJ Explorer (pulse/modules/mis_stmj_explorer.py): the worker job that rebuilds V2RETAIL.PULSE.STMJ_EXP (the DFS
-- ST-MJ report, re-dated to the newest loaded day) when a new day of the day-wise MIS facts is loaded. The job only
-- checks and returns; the build itself runs in a background thread of the worker.
insert into ops.job (code, name, schedule, next_run_at)
values ('stmj_explorer_build', 'ST-MJ Explorer: rebuild the ST-MJ table when a new day is loaded (05:00-15:00 IST)', 'every:10m', now())
on conflict (code) do nothing;
