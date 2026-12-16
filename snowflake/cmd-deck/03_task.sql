-- CMD Deck daily build: 30 minutes after each CEO Cockpit build (TSK_CEO_CKPT_DAILY runs 07:00 / 11:00 / 15:00 IST), so the deck
-- picks up the cockpit's day and the late feeds. Each run rebuilds the cockpit's latest day.
create or replace task V2RETAIL.PULSE.TSK_CMD_DECK_DAILY
  warehouse = V2_WH
  schedule = 'USING CRON 30 7,11,15 * * * Asia/Kolkata'
  comment = 'CMD Deck (V2Pulse > CMD Office): rebuilds PULSE.CMD_DECK_FACT from the CEO Cockpit day, RHD sales, Karma, HR seats. 30 min after each CEO build.'
as
  call V2RETAIL.PULSE.SP_CMD_DECK_BUILD();

alter task V2RETAIL.PULSE.TSK_CMD_DECK_DAILY resume;
