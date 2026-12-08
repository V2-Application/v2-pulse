-- ST-ARTICLE Explorer (pulse/modules/mis_st_art_explorer.py, 6-Nov-2026): the worker job that rebuilds
-- V2RETAIL.PULSE.ST_ART_EXP (DFS's ST-ARTICLE report, re-dated to the newest loaded day) when a new day of the day-wise
-- MIS facts is loaded - the ST-MJ Explorer's job (0013) one level down. The job only checks; the build runs in a
-- background thread of the worker.
insert into ops.job (code, name, schedule, next_run_at)
values ('st_art_explorer_build', 'ST-ARTICLE Explorer: rebuild the ST-ARTICLE table when a new day is loaded (05:00-15:00 IST)', 'every:10m', now())
on conflict (code) do nothing;
