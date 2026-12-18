-- 18-Dec-2026 (Nikhil): a preset published into a Static reports folder can carry more presets as TABS (like the
-- PR vs PO vs GRC vs OTB report: PR-PO | TRF IN | PURCHASE ...). The item's own preset (nav.item.preset_*) is the first
-- tab; these rows are the others, in sort_order, each with a short label. A tab may be a preset of any MIS explorer.
-- References, not copies (explorer API + owner + name), kept in step by the explorers' rename / delete prompts
-- (modules/report_presets.py). Safe to re-run.
create table if not exists nav.item_tab (
  id            uuid primary key default gen_random_uuid(),
  item_id       uuid not null references nav.item(id) on delete cascade,
  sort_order    integer not null default 100,
  label         text not null check (length(label) between 1 and 40),
  preset_api    text not null,
  preset_owner  text not null,
  preset_name   text not null,
  created_at    timestamptz not null default now(),
  updated_by    uuid references iam.users(id)
);
create index if not exists item_tab_item on nav.item_tab (item_id, sort_order);
create index if not exists item_tab_preset on nav.item_tab (preset_api, preset_owner, preset_name);
grant select, insert, update, delete on nav.item_tab to pulse_app;
-- the first tab's own label (null = "Main" / the preset name)
alter table nav.item add column if not exists tab_label text;
