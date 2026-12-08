-- B&M Head Cockpit (V2Pulse /bm/cockpit): config, facts and run log. Scope = APP + GM (SCRAP, SSNL, MA excluded).
create table if not exists V2RETAIL.PULSE.BM_CKPT_KPI (
  KPI        varchar not null primary key,
  BLOCK      varchar not null,           -- SALE / INV / BUY / SUPPLY
  SORT       number  not null,
  TITLE      varchar not null,
  UNIT       varchar not null,           -- '%' or 'days'
  MULT       float   not null,           -- VAL = ACT / TGT * MULT
  G_LO float, G_HI float, A_LO float, A_HI float,   -- Green if G_LO <= VAL <= G_HI, else Amber if A_LO <= VAL <= A_HI, else Red; null = open-ended
  RULE_TEXT  varchar,
  DEF        varchar,                    -- how the number is made, shown on the page
  SRC        varchar                     -- source table(s)
);

merge into V2RETAIL.PULSE.BM_CKPT_KPI t using (select * from values
  ('SALE_ACH',   'SALE',   1, 'Sale vs budget (MTD)',          '%',    100, 100, null,  90, null, 'Green ≥ 100% · Amber ≥ 90%',
   'Sale on budgeted store-days ÷ budget, month to date. Budget = store-day budget split to categories by the plan share (same as the CEO Cockpit).',
   'GOLD.MART_SALE_STORE_MAJCAT_DAILY, PULSE.CEO_CKPT_BGT_DAY, PULSE.CEO_CKPT_MC_SHARE'),
  ('GM_PCT',     'SALE',   2, 'Gross margin % (MTD)',          '%',    100,  30, null,  27, null, 'Green ≥ 30% · Amber ≥ 27%',
   'GM net of returns ÷ sale net of returns, month to date.', 'GOLD.MART_SALE_STORE_MAJCAT_DAILY'),
  ('SELL_THRU',  'SALE',   3, 'Sell-through (last 30 days)',   '%',    100,  20, null,  15, null, 'Green ≥ 20% · Amber ≥ 15%',
   'Sale qty of the last 30 days ÷ (that sale + closing stock qty, stores and RDCs; negative book stock left out).', 'GOLD.MART_SALE_STORE_MAJCAT_DAILY, PULSE.V_CEO_DW_STOCK'),
  ('COVER_DAYS', 'INV',    1, 'Stock cover',                   'days',   1,  60,  120,  45,  150, 'Green 60–120 days · Amber 45–150',
   'Closing stock value (stores + RDCs) ÷ average daily cost of goods sold of the last 30 days.', 'PULSE.V_CEO_DW_STOCK, GOLD.MART_SALE_STORE_MAJCAT_DAILY'),
  ('AGED_180',   'INV',    2, 'Stock older than 180 days',     '%',    100, null,  10, null,  15, 'Green ≤ 10% · Amber ≤ 15%',
   'Value of stock whose last GR is over 180 days old ÷ all stock value (the UNKNOWN age slab is left out).', 'GOLD.INV_SLOC_AGEING'),
  ('C_ART',      'INV',    3, 'C-article stock share',         '%',    100, null,   3, null,   6, 'Green ≤ 3% · Amber ≤ 6%',
   'Stock value of articles on the C list ÷ all stock value. The C list was last loaded on 1-Jul-2026.', 'BRONZE.BUDGET_C_ART_DATA, PULSE.V_CEO_DW_STOCK'),
  ('OTB_UTIL',   'BUY',    1, 'OTB used (this month)',         '%',    100,  90,  105,  75,  115, 'Green 90–105% · Amber 75–115%',
   '(GRC + open PO + WIP) ÷ purchase budget, pcs, current month. Over 100% = bought beyond budget.', 'GOLD.PRPO_OTB'),
  ('PR_GRC_PACE','BUY',    2, 'PR vs GRC pace',                '%',    100,  90, null,  60, null, 'Green ≥ 90% · Amber ≥ 60%',
   'GRC (capped at the category''s PR) ÷ PR × share of the month gone. Categories without PR are left out.', 'PULSE.V_BI_PRGRC_RAG'),
  ('DUP_PO',     'BUY',    3, 'Re-ordered (duplicate) POs',    '%',    100, null, 0.5, null,    2, 'Green ≤ 0.5% · Amber ≤ 2% of pending value',
   'Pending value of POs that repeat vendor + design + colour + plant in the same PO month on a later day ÷ all pending value.', 'PULSE.V_BI_PO_PND_RAG'),
  ('PO_RED',     'SUPPLY', 1, 'PO pending in Red',             '%',    100, null,  10, null,   20, 'Green ≤ 10% · Amber ≤ 20% of pending value',
   'Pending value on Red POs (ex-factory passed and not shipped, ASN rejected, > 15 days past stage TAT…) ÷ all pending value.', 'PULSE.V_BI_PO_PND_RAG'),
  ('TNA_GAP',    'SUPPLY', 2, 'POs stuck in a T&A gap',        '%',    100, null,  10, null,   25, 'Green ≤ 10% · Amber ≤ 25% of open POs',
   'Open POs with at least one T&A gap (10 gap codes) ÷ open POs on the PO-pending report.', 'PULSE.V_TNA_GAP_PO, PULSE.V_BI_PO_PND_RAG'),
  ('VND_OTD',    'SUPPLY', 3, 'Vendor on-time delivery (90 d)','%',    100,  85, null,  70, null, 'Green ≥ 85% · Amber ≥ 70%',
   'PO lines due in the last 90 days delivered by the current delivery date ÷ lines due. On-time against the original date is shown alongside.', 'SILVER.VND_PERF_PO_LINE'),
  ('STK_VS_PR',  'BUY',    4, 'MSA + store stock vs PR',       'days',   1,  45,  120,  30,  150, 'Green 45–120 days · Amber 30–150',
   'Days of cover counting stock already held plus PR still to arrive: (MSA stock at DH24 + DW01 + store stock + this month''s PR not yet GRC''d) ÷ average daily sale qty this month. The grid shows MSA, store stock, PR and sale side by side.',
   'BRONZE.ALC_ARS_MSA_OP_CL (MSA = V02 before allocation, latest session), PULSE.V_CEO_DW_STOCK, PULSE.V_BI_PRGRC_RAG, GOLD.MART_SALE_STORE_MAJCAT_DAILY')
) s (KPI, BLOCK, SORT, TITLE, UNIT, MULT, G_LO, G_HI, A_LO, A_HI, RULE_TEXT, DEF, SRC)
on t.KPI = s.KPI
when matched then update set BLOCK = s.BLOCK, SORT = s.SORT, TITLE = s.TITLE, UNIT = s.UNIT, MULT = s.MULT, DEF = s.DEF, SRC = s.SRC
when not matched then insert (KPI, BLOCK, SORT, TITLE, UNIT, MULT, G_LO, G_HI, A_LO, A_HI, RULE_TEXT, DEF, SRC)
  values (s.KPI, s.BLOCK, s.SORT, s.TITLE, s.UNIT, s.MULT, s.G_LO, s.G_HI, s.A_LO, s.A_HI, s.RULE_TEXT, s.DEF, s.SRC);
-- note: an existing row keeps its thresholds (G_/A_ bounds, RULE_TEXT); change them with an UPDATE, the next build applies them.

-- one row per KPI x level x entity per build day. LVL: CO (company), DIV, MJ (major category), ITEM (PO / vendor / article)
create table if not exists V2RETAIL.PULSE.BM_CKPT_FACT (
  AS_OF    date    not null,
  KPI      varchar not null,
  LVL      varchar not null,
  CODE     varchar not null,
  NAME     varchar,
  DIV      varchar,
  MJ       varchar,
  ACT      float,          -- numerator
  TGT      float,          -- denominator
  VAL      float,          -- the KPI value (ACT / TGT x MULT unless the section sets it)
  RAG      varchar(1),     -- R / A / G / N (no value)
  N        number,         -- count (POs, articles, lines) where it applies
  NR number, NA number, NG number,   -- DIV / CO rows: major categories in Red / Amber / Green
  X1 float, X2 float, X3 float, X4 float, X5 float, X6 float,   -- KPI-specific additive numbers (see the page's column map)
  T1 varchar, T2 varchar, T3 varchar,
  DATA_DT  date,           -- latest data day of the source
  BUILT_AT timestamp_ntz default convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz
);

create table if not exists V2RETAIL.PULSE.BM_CKPT_RUN (
  AS_OF    date,
  SECTION  varchar,
  STATUS   varchar,
  ERROR    varchar,
  BUILT_AT timestamp_ntz default convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz
);
