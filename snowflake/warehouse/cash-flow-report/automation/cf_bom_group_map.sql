-- Counter-party group map for the BOM cash flow report (one-time seed; edit rows in Snowflake to regroup, next task run picks it up).
-- The other side of each BOM bank-GL line (ACDOCA.GKONT) is matched to the LONGEST GL_PREFIX below.
-- Vendors (GKOAR K) -> 02 VENDOR PAYMENTS, customers (GKOAR D) -> 01 CUSTOMER / SALES COLLECTION and the same account's own
-- Main / Outgoing / Incoming GLs -> 99 INTERNAL are fixed in cf_bom_build.sql; no match -> 14 OTHERS.
CREATE TABLE IF NOT EXISTS V2RETAIL.GOLD.CF_BOM_GROUP_MAP (GL_PREFIX VARCHAR, CP_GROUP VARCHAR, NOTE VARCHAR);
INSERT OVERWRITE INTO V2RETAIL.GOLD.CF_BOM_GROUP_MAP (GL_PREFIX, CP_GROUP, NOTE) VALUES
  ('232',        '01 CUSTOMER / SALES COLLECTION', 'Debtors'),
  ('234',        '01 CUSTOMER / SALES COLLECTION', 'Store cash books'),
  ('235',        '01 CUSTOMER / SALES COLLECTION', 'Cash control / MOP (UPI, card) GLs'),
  ('1411',       '03 SALARY & EMPLOYEE', 'Salary / stipend / bonus payable'),
  ('1320000151', '03 SALARY & EMPLOYEE', 'Director remuneration payable'),
  ('1320000171', '03 SALARY & EMPLOYEE', 'Bonus payable'),
  ('1320000172', '03 SALARY & EMPLOYEE', 'Incentive payable'),
  ('1320000173', '03 SALARY & EMPLOYEE', 'Reimbursement payable'),
  ('124',        '03 SALARY & EMPLOYEE', 'Leave encashment / gratuity provision'),
  ('420',        '03 SALARY & EMPLOYEE', 'Employee cost'),
  ('2411',       '03 SALARY & EMPLOYEE', 'Salary advance'),
  ('142',        '04 STATUTORY / TAX', 'GST output / RCM'),
  ('143',        '04 STATUTORY / TAX', 'TDS / PF / ESI / P.Tax / GST clearing'),
  ('120',        '05 LOANS & BORROWINGS', 'Vehicle / other loans'),
  ('123',        '05 LOANS & BORROWINGS', 'Term loan / WCDL / director loan'),
  ('430',        '06 INTEREST & FINANCE COST', 'Interest'),
  ('230',        '07 FIXED DEPOSITS', 'FD placed / matured'),
  ('4320000360', '08 BANK CHARGES', 'Other - bank charges'),
  ('2412000025', '08 BANK CHARGES', 'Recoverable bank'),
  ('2412000028', '08 BANK CHARGES', 'Prepaid bank charges'),
  ('233',        '09 INTER-BANK TRANSFER', 'Other bank accounts (incl. the other BOM account)'),
  ('241',        '10 ADVANCES & DEPOSITS', 'Advances / prepaid'),
  ('13',         '11 OTHER PAYABLES', 'Credit card / stale cheque / other payables'),
  ('14',         '11 OTHER PAYABLES', 'Other current liabilities'),
  ('42',         '12 OTHER EXPENSES', 'P&L expense'),
  ('43',         '12 OTHER EXPENSES', 'P&L expense'),
  ('3',          '13 INCOME', 'P&L income');
GRANT SELECT ON TABLE V2RETAIL.GOLD.CF_BOM_GROUP_MAP TO ROLE DATA_PLATFORM_ADMIN;
