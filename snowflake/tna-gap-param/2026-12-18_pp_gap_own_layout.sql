-- 18-Dec-2026 (B&M > T&A > PP, user: "give PP reports their own layout, only V20888 saves"): the PP gap reports (PP RECEIVE
-- AT V2 > 02 DAYS, PP APPROVAL DONE > 1 DAY, PP REJECTED > 1 DAYS, PP DISPATCH BY V2 > 03 DAYS) read the T&A GRC grid through
-- their own explorer (pulse/modules/mis_tna_grc_explorer.py EXP_PP, /api/v1/mis/tna-grc-pp-explorer), whose "Save for
-- everyone" layout is this table - started as a copy of the shared TNA_GRC_EXP_CONFIG, saved afterwards only by V20888.
-- Same owner (DATA_PLATFORM_ADMIN = V2Pulse's MIS connection) and grants as TNA_GRC_EXP_CONFIG.
create table if not exists V2RETAIL.PULSE.TNA_GRC_PP_EXP_CONFIG as
  select ID, CONFIG, UPDATED_BY, UPDATED_AT from V2RETAIL.PULSE.TNA_GRC_EXP_CONFIG where ID = 1;
grant select on table V2RETAIL.PULSE.TNA_GRC_PP_EXP_CONFIG to role PULSE_SVC_ROLE;
