-- AUDIT COCKPIT parameter master (rows of Desktop INV-REP INVENOTRY-COCKPIT.xlsb). Edit THRESHOLD here to tune.
CREATE OR REPLACE TABLE V2RETAIL.GOLD.AUDIT_COCKPIT_PARAM (
  PARAM_SEQ NUMBER, PARAMETER VARCHAR, JOURNEY VARCHAR, SUB_PARAMETER VARCHAR, GAP_DEFINITION VARCHAR,
  THRESHOLD NUMBER, METRIC VARCHAR, PARAM_KIND VARCHAR, SOURCE_REPORT VARCHAR, STATUS VARCHAR, NOTE VARCHAR);

INSERT INTO V2RETAIL.GOLD.AUDIT_COCKPIT_PARAM VALUES
 (1,'In transit','Up journey','HUB TO ST','Overaged > 2 DAYS',2,'HU','SNAPSHOT','CO-Intransit Report (GOLD.CO_INTRANSIT_HU_ART)','LIVE','HU count, aging from PGI, location = receiving plant'),
 (2,'In transit','Up journey','RDC TO ST','Overaged > 7 DAYS',7,'HU','SNAPSHOT','CO-Intransit Report (GOLD.CO_INTRANSIT_HU_ART)','LIVE','HU count, aging from PGI, location = receiving plant'),
 (3,'In transit','Up journey','RDC TO HUB','Overaged > 5 DAYS',5,'HU','SNAPSHOT','CO-Intransit Report (GOLD.CO_INTRANSIT_HU_ART)','LIVE','HU count, aging from PGI, location = receiving plant'),
 (4,'In transit','Down journey','ST TO HUB','Overaged > 2 DAYS',2,'HU','SNAPSHOT','CO-Intransit Report (GOLD.CO_INTRANSIT_HU_ART)','LIVE','HU count, aging from PGI, location = receiving plant'),
 (5,'In transit','Down journey','HUB TO RDC','Overaged > 5 DAYS',5,'HU','SNAPSHOT','CO-Intransit Report (GOLD.CO_INTRANSIT_HU_ART)','LIVE','HU count, aging from PGI, location = receiving plant'),
 (6,'In transit','Down journey','HUB TO HUB','Overaged > 7 DAYS',7,'HU','SNAPSHOT','CO-Intransit Report (GOLD.CO_INTRANSIT_HU_ART)','LIVE','No hub-to-hub legs present in intransit data today'),
 (7,'V01 Report','','V01','Overaged above 2 days - no of locations',2,'LOCATIONS','SNAPSHOT','V01 Pending (PULSE.V_CO_V01_PENDING_DETAIL)','LIVE','Aging from GR date'),
 (8,'C Article','','0006+17','Overaged above 3 days - no of locations',3,'LOCATIONS','SNAPSHOT','C-ARTICLE REPORT (GOLD.C_ARTICLE)','LIVE','Stock in SLOC 0006+0017, aging from C-article created on'),
 (9,'Negative','','Negative','High Negative Qty',100,'LOCATIONS','EVENT','Negative inventory (BRONZE.ET_STOCK_DATA 0001+0006)','LIVE','Store-day where new negative qty created that day >= threshold units.'),
 (10,'Customer Return','','Customer Return','Return made vs Trf',NULL,'LOCATIONS','EVENT','RETAIL_HUB.RPT_CUSTOMER_RETURNS_MV','SOURCE PENDING','Returns made available, transfer-back source to be confirmed'),
 (11,'Banking','','Banking','Short banking as per bgt',0,'LOCATIONS','EVENT','Bank short (GOLD.MIS_HEAD_CASHIER, AUDX_BNK_BASE logic)','LIVE','Store-day with balance cash after CMS + float > 0. Value shown for TD only (balance carries over)'),
 (12,'Cashier Report','','Cashier short','Short amount more than 100',100,'CASES','EVENT','Cashier cash (PULSE.V_MIS_CASHIER_CASH)','LIVE','Cashier-day short > Rs 100'),
 (13,'0003 Short Report','','0003 short','High Qty booked',100,'LOCATIONS','EVENT','SLOC 0003 stock (BRONZE.ET_STOCK_DATA)','LIVE','Store-day where SLOC 0003 qty went up by more than threshold units'),
 (14,'Physical Counting','','Perpetual Inventory','<> 10% or <> 100 qty',100,'LOCATIONS','EVENT','-','SOURCE PENDING','PI count result source not in Snowflake'),
 (15,'PRD Report','','#0005 PRD','Overaged > 7 days',7,'HU','SNAPSHOT','STORE PRD-0005 (PULSE.V_WM_STORE_PRD_0005_HU)','LIVE','Store HU aging from HU date'),
 (16,'Damage Report','','Damage','Store wise Maj Cat wise report',NULL,'LOCATIONS','EVENT','-','SOURCE PENDING','Damage source to be confirmed'),
 (17,'Scrap sales','','Scrap sales','Not booked in last 15 days - no of locations',15,'LOCATIONS','EVENT','Head cashier scrap sale (GOLD.MIS_HEAD_CASHIER.SCR_SALE)','LIVE','Head cashier data starts 01-06-2026'),
 (18,'Diesel Consumption','','Diesel','Diesel high purchase',NULL,'LOCATIONS','EVENT','-','SOURCE PENDING','Diesel purchase source to be confirmed'),
 (19,'Diesel Consumption','','Diesel','Diesel high consumption',NULL,'LOCATIONS','EVENT','-','SOURCE PENDING','Diesel consumption source to be confirmed'),
 (20,'Stock Take','','Stock Take','Not conducted more than 180 days',180,'LOCATIONS','SNAPSHOT','-','SOURCE PENDING','Stock take date source to be confirmed'),
 (21,'Blacklisted','','Blacklisted','Integrity vs Blacklisted',NULL,'CASES','EVENT','-','SOURCE PENDING','Blacklist source to be confirmed'),
 (22,'Void Bill','','Void Bill','Store wise high void bill',NULL,'LOCATIONS','EVENT','MIS_REPORTS.COUNTER_CASHIER_BILL_RECO_BILLWISE','SOURCE PENDING','Bill-wise data has only 25-09-2026 loaded'),
 (23,'SIS income','','SIS income','Overaged bills not credited - no and value',NULL,'CASES','EVENT','PULSE.V_BI_SIS_DETAILS','SOURCE PENDING','SIS master has counters/rent only, no bill credit status'),
 (24,'CCTV','','CCTV','Store grading',NULL,'LOCATIONS','SNAPSHOT','PULSE.OPSX_D_STGRADING','SOURCE PENDING','Sheet columns unlabeled in Snowflake, mapping needed'),
 (25,'CCTV','','CCTV','Store wise no of non working DVR & camera',NULL,'LOCATIONS','SNAPSHOT','PULSE.YNX_SM_8_CCTV_MONITORING','SOURCE PENDING','Sheet columns unlabeled in Snowflake, mapping needed'),
 (26,'CCTV','','CCTV','Zone wise low compliance',NULL,'LOCATIONS','SNAPSHOT','PULSE.YNX_SM_8_CCTV_MONITORING','SOURCE PENDING','Sheet columns unlabeled in Snowflake, mapping needed');
