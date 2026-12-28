-- 28-Dec-2026 (Nikhil: "remove button is also required ... user will manage whatever is missing"): the PR/PO and Auto Sale plan
-- columns of the DC layouts change through the day. How old they may be in a fast copy; null = always read from Snowflake.
alter table ops.fast_copy_setting add column if not exists plan_age_min integer check (plan_age_min between 30 and 1440);
