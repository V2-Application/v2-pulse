-- 18-Dec-2026 (Nikhil): MIS presets in the Report library's Static reports folders.
-- A folder item may now be a PRESET of an MIS explorer, published from the MIS workspace's CENTRAL-REPORTS page
-- (pulse/modules/report_presets.py). Like a CENTRAL-REPORTS link it is a reference, not a copy:
-- explorer API prefix + the preset's owner (emp code) + its name. The preset itself stays in the explorer's
-- V2RETAIL.PULSE.<cfg>_VIEWS table in Snowflake. It opens view only (/reports?view=preset&item=<id>).
-- Additive: three nullable columns and the kind / reference checks widened by 'preset'. Safe to re-run.
alter table nav.item add column if not exists preset_api   text;
alter table nav.item add column if not exists preset_owner text;
alter table nav.item add column if not exists preset_name  text;

alter table nav.item drop constraint if exists item_kind_check;
alter table nav.item drop constraint if exists item_ref_check;
alter table nav.item add constraint item_kind_check check (kind in ('report','portal','link','master','preset'));
alter table nav.item add constraint item_ref_check check (
  (kind = 'report' and report_id is not null) or (kind = 'portal' and portal_id is not null)
  or (kind = 'link' and url is not null) or (kind = 'master' and master_id is not null)
  or (kind = 'preset' and preset_api is not null and preset_owner is not null and preset_name is not null));

create index if not exists item_preset on nav.item (preset_api, preset_owner, preset_name) where kind = 'preset';
