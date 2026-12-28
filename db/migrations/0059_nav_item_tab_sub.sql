-- 28-Dec-2026 (Nikhil: "in V2 workspace, presets with readable tabs and sub tabs"): a tab of a published preset can be a
-- SUB TAB of the main tab before it in sort_order (modules/report_presets.py). Safe to re-run.
alter table nav.item_tab add column if not exists is_sub boolean not null default false;
