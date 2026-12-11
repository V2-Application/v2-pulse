-- CEO Cockpit (/ceo/cockpit, pulse/modules/ceo_cockpit.py), change set of 2026-12-10: figures no system holds, entered on the
-- page by Finance / management (permission ceo.funds.edit):
--   WC_LIMIT_<house bank id>  working-capital limit of a bank (cash credit + WCDL), Rs   e.g. WC_LIMIT_PNB01
--   NSO_BGT_<head>            new-store opening budget, Rs per sq ft of store area      e.g. NSO_BGT_FITOUT
--   NSO_GST_RATE              GST rate used to estimate GST on new-store capex (0.18 = 18%)
-- The Snowflake build stays read-only for V2Pulse: the page adds these to the built figures (unused limit, available funds,
-- fund outlook, budget vs actual). One row per key; every change is also written to the audit log.
create table ops.ceo_setting (
  key         text primary key check (key ~ '^(WC_LIMIT_[A-Z0-9]{3,8}|NSO_BGT_[A-Z]{2,10}|NSO_GST_RATE)$'),
  val         numeric,                -- null = cleared
  note        text not null default '',
  updated_by  text not null,          -- employee code
  updated_at  timestamptz not null default now()
);
grant select, insert, update on ops.ceo_setting to pulse_app;
