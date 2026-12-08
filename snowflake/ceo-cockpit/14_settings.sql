-- CEO Cockpit settings (Phase 2, 2026-12-07): every threshold and owner the page colours or ranks by, in one table the business
-- can edit (change report: "Every threshold is stored in one settings table that the business can edit, not fixed in code").
-- The build copies it into CEO_CKPT_CELL as ROW_CODE 'CFG' (PCT = value, NOTE = owner), so the page reads it with the cells.
-- VAL null = no threshold yet: the tile stays grey (information only). Values are the report's proposed starting points.
create table if not exists V2RETAIL.PULSE.CEO_CKPT_SETTING (
  KEY varchar primary key,
  VAL float,
  OWNER varchar,
  LABEL varchar,
  UPDATED_BY varchar,
  UPDATED_AT timestamp_ntz default convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz
);

merge into V2RETAIL.PULSE.CEO_CKPT_SETTING t using (
  select column1 KEY, column2::float VAL, column3 OWNER, column4 LABEL from values
  -- summary-strip thresholds
  ('SALE_ACH_RED', 0.95, null, 'Sale achievement: red below this share of budget'),
  ('SSG_RED', 0, null, 'Same-store growth: red below this'),
  ('PSF_LOW', 500, null, 'Sale per sq ft per month: stores below this are counted'),
  ('GM_TARGET', 0.30, null, 'Gross margin target'),
  ('STR_NORM', null, null, 'Stock norm, STR in days (lower is better): red above this'),
  ('FR_RED', 0.90, null, 'Store fill rate: red below this'),
  ('FR_LOW', 0.80, null, 'Store fill rate: stores below this are listed'),
  ('GRC_BEHIND', 0.10, null, 'GRC against PR: red when more than this many points behind the pro-rata pace'),
  ('OTB_RED', 0, null, 'OTB balance: red below this (negative = over-bought)'),
  ('STHRU_PLAN', null, null, 'Sell-through plan, current season: red below this'),
  ('STORES_PLAN_M', null, null, 'Stores planned to open this month'),
  ('AMBER_BAND', 0.10, null, 'Amber when within this share of the threshold'),
  -- owners of the needs-attention rules (null = not set; the page says "owner not set")
  ('OWN_FUND_OD', null, 'Finance', 'Owner: creditors overdue rising'),
  ('OWN_FUND_OUTLOOK', null, 'Finance', 'Owner: fund outlook not entered'),
  ('OWN_OTB_OVER', null, 'B&M heads (Manu, Pratik, Abhishek, Guddu)', 'Owner: OTB over-bought'),
  ('OWN_GRC_BEHIND', null, 'B&M heads (Manu, Pratik, Abhishek, Guddu)', 'Owner: GRC behind PR'),
  ('OWN_HUB_GT15', null, null, 'Owner: cartons at hubs over 15 days'),
  ('OWN_RDC_AGE90', null, null, 'Owner: RDC stock above 90 days'),
  ('OWN_FR_LT80', null, null, 'Owner: stores below 80% fill rate'),
  ('OWN_ITDN_GT3', null, null, 'Owner: in-transit from stores over 3 days'),
  ('OWN_ITUP_GT3', null, null, 'Owner: in-transit to stores over 3 days'),
  ('OWN_SALE_LT70', null, null, 'Owner: stores below 70% of sale budget'),
  ('OWN_SALE_ACH', null, null, 'Owner: company sale behind budget'),
  ('OWN_GM_LOW', null, null, 'Owner: GM below target'),
  ('OWN_FLOOR_PA', null, null, 'Owner: RDC put-away pending'),
  ('OWN_FLOOR_GE', null, null, 'Owner: RDC GRC pending after gate entry'),
  ('OWN_NOBGT', null, null, 'Owner: stores trading with no budget'),
  ('OWN_WORSE', null, null, 'Owner: a figure worse three days running'),
  -- Phase 3: owners of product lines in the detail windows, by division (change report: Manu for Mens, Pratik for Ladies,
  -- Abhishek for Kids, Guddu for GM); OWN_DIV_GM covers every division that is not Mens / Ladies / Kids
  ('OWN_DIV_MENS', null, 'Manu', 'Owner: Mens division lines'),
  ('OWN_DIV_LADIES', null, 'Pratik', 'Owner: Ladies division lines'),
  ('OWN_DIV_KIDS', null, 'Abhishek', 'Owner: Kids division lines'),
  ('OWN_DIV_GM', null, 'Guddu', 'Owner: GM division lines (every other division)'),
  -- owners of the supply-chain and finance lists (RDC, hubs, in-transit, floor, creditors); null = not set
  ('OWN_SC', null, null, 'Owner: supply-chain lines (RDC, hub, in-transit, floor pending)'),
  ('OWN_FIN', null, 'Finance', 'Owner: creditor lines')
) s on t.KEY = s.KEY
when not matched then insert (KEY, VAL, OWNER, LABEL, UPDATED_BY) values (s.KEY, s.VAL, s.OWNER, s.LABEL, 'seed');

select KEY, VAL, OWNER from V2RETAIL.PULSE.CEO_CKPT_SETTING order by KEY;
