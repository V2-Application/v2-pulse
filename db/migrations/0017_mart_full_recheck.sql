-- Pulse Mart: re-check every saved date of every copy on the next sync pass. Daytime checks used to look
-- only at the newest 7 days, which missed rows removed or changed on older dates (in-transit/pending lists,
-- HR tables keyed by joining date). Clearing full_check_at makes each copy due for a full re-check; only
-- dates that really differ are pulled. restate_days is no longer used.
update mart.dataset set full_check_at = null where mode = 'mart';
update mart.setting set value = '0', updated_at = now() where key = 'restate_days';
