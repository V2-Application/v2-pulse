-- CEO Cockpit settings for the 2026-12-10 change set (run after 14_settings.sql). VAL null = not entered yet: the page says so.
merge into V2RETAIL.PULSE.CEO_CKPT_SETTING t using (
  select column1 KEY, column2::float VAL, column3 OWNER, column4 LABEL from values
  -- working-capital limits per house bank (SAP house-bank id), Rs; cash-credit overdraft + WCDL count against them
  ('WC_LIMIT_PNB01', null, 'Finance', 'Working-capital limit, PNB (cash credit + WCDL), Rs'),
  ('WC_LIMIT_BOM02', null, 'Finance', 'Working-capital limit, Bank of Maharashtra (cash credit + WCDL), Rs'),
  ('WC_LIMIT_HDF01', null, 'Finance', 'Working-capital limit, HDFC 6882, Rs (leave empty if none)'),
  ('WC_LIMIT_AXB01', null, 'Finance', 'Working-capital limit, Axis, Rs (leave empty if none)'),
  ('WC_LIMIT_ICI01', null, 'Finance', 'Working-capital limit, ICICI, Rs (leave empty if none)'),
  -- new-store opening budget, Rs per sq ft of store area, per head (user choice 2026-12-10)
  ('NSO_BGT_FITOUT', null, 'BD / Projects', 'New-store budget Rs / sq ft: fit-out (civil, electrical, AC, generator)'),
  ('NSO_BGT_FIXTURE', null, 'BD / Projects', 'New-store budget Rs / sq ft: fixtures and office equipment'),
  ('NSO_BGT_IT', null, 'BD / Projects', 'New-store budget Rs / sq ft: IT (computers, network)'),
  ('NSO_BGT_LAUNCH', null, 'BD / Projects', 'New-store budget Rs / sq ft: signage and launch marketing'),
  ('NSO_BGT_DEPOSIT', null, 'BD / Projects', 'New-store budget Rs / sq ft: security deposit'),
  ('NSO_BGT_PREOPEN', null, 'BD / Projects', 'New-store budget Rs / sq ft: pre-opening rent and salaries'),
  ('NSO_BGT_STOCK', null, 'BD / Projects', 'New-store budget Rs / sq ft: opening stock'),
  ('NSO_BGT_GST', null, 'BD / Projects', 'New-store budget Rs / sq ft: GST on capex'),
  ('NSO_BGT_OTHER', null, 'BD / Projects', 'New-store budget Rs / sq ft: stamp duty, brokerage, other'),
  ('NSO_GST_RATE', 0.18, null, 'New stores: GST estimated at this rate on fit-out + fixtures + IT (not traceable per store in SAP)'),
  ('CASH_HELD_DAYS', 2, null, 'Store cash: stores holding more than this many days of cash takings are listed'),
  ('OWN_CASH', null, 'Finance', 'Owner: store cash not deposited'),
  ('OWN_NSO', null, 'BD / Projects', 'Owner: new-store cost and payback'),
  ('OWN_PPT', null, 'B&M heads (Manu, Pratik, Abhishek, Guddu)', 'Owner: presentations pending')
) s on t.KEY = s.KEY
when not matched then insert (KEY, VAL, OWNER, LABEL, UPDATED_BY) values (s.KEY, s.VAL, s.OWNER, s.LABEL, 'seed');
