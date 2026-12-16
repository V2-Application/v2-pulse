-- CMD Deck (V2Pulse > CMD Office > CMD Dashboard, /cmd/deck): the CMD's one-page deck, laid out like Desktop "CMD Deck.xlsx".
-- One row per figure. LVL 0 = the headline of a particular (SEC) and item (KPI); LVL 1 = the drill rows behind it (GRP says what a
-- row is: STORE, DIV, SUBDIV, DEPT, LOC, RDC, BANK, HEAD, CASHIER, ITEM ...). P = period (TD / MTD / YTD) where the figure is a flow.
-- Built daily by PULSE.SP_CMD_DECK_BUILD (02_sp_build.sql), task PULSE.TSK_CMD_DECK_DAILY (03_task.sql).
create table if not exists V2RETAIL.PULSE.CMD_DECK_FACT (
  AS_OF date not null,
  SEC varchar not null,
  KPI varchar not null,
  P varchar not null default 'TD',
  LVL number(1,0) not null,
  GRP varchar,
  CODE varchar,
  NAME varchar,
  PARENT varchar,
  V1 float, V2 float, V3 float, V4 float, V5 float, V6 float, V7 float, V8 float, V9 float, V10 float,
  TXT varchar,
  BUILT_AT timestamp_ntz default convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz
) comment = 'CMD Deck (V2Pulse, CMD Office): headline (LVL 0) and drill (LVL 1) figures per particular per day. Built by PULSE.SP_CMD_DECK_BUILD.';

create table if not exists V2RETAIL.PULSE.CMD_DECK_RUN (
  AS_OF date, SEC varchar, STATUS varchar, ROWS_IN number, ERROR varchar,
  BUILT_AT timestamp_ntz default convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz
) comment = 'CMD Deck build log: one row per particular per build.';

grant select on table V2RETAIL.PULSE.CMD_DECK_FACT to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.CMD_DECK_RUN to role PULSE_SVC_ROLE;
