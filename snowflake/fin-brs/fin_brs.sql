-- 28-Dec-2026 (Finance, Dhyanu): BRS (bank reconciliation statement) for V2Pulse, from FinanceHUB Bank Reconciliation.
-- FinanceHUB writes each BRS as an xlsx (R2 bank-reco/results/<run>/); fin_brs_pulse.py (PC task) reads the latest
-- done run per bank account and as-on date, parses the statement + its 4 sections, and loads the 2 tables below.
-- Statements are separated by double semicolons (run_sql.py).
create table if not exists V2RETAIL.GOLD.FIN_BRS_RUN (
    RUN_ID varchar, BANK_ACCOUNT varchar, BANK_NAME varchar, AS_ON date, RUN_AT timestamp_ntz, REQUESTED_BY varchar,
    SAP_ENV varchar, BRS_NAME varchar,
    BANK_BAL number(18,2), S1_CNT number, S1_AMT number(18,2), S2_CNT number, S2_AMT number(18,2),
    S3_CNT number, S3_AMT number(18,2), S4_CNT number, S4_AMT number(18,2), BOOKS_BAL number(18,2),
    SAP_IN number(18,2), SAP_OUT number(18,2), SAP_MAIN number(18,2), SAP_NET number(18,2), DIFFERENCE number(18,2),
    MEMO_IN_CNT number, MEMO_IN_AMT number(18,2), MEMO_OUT_CNT number, MEMO_OUT_AMT number(18,2),
    LOADED_AT timestamp_ntz)
  comment = 'Dhyanu: V2Pulse BRS - one row per FinanceHUB BRS run (latest done run per bank + as-on date); loaded by fin_brs_pulse.py';;
create table if not exists V2RETAIL.GOLD.FIN_BRS_LINE (
    RUN_ID varchar, BANK_ACCOUNT varchar, AS_ON date, SECTION varchar, LINE_NO number, NAME varchar, TXN_DATE date,
    REF_NO varchar, AMOUNT number(18,2), REMARKS varchar, CLEARING_DATE varchar, DOC_NO varchar, BANK_LINE varchar,
    CLEARING_DOC varchar, BANK_DATE date, POST_TO_MAIN varchar, BANK_REF_NO varchar, LOADED_AT timestamp_ntz)
  comment = 'Dhyanu: V2Pulse BRS - lines of each BRS section (S1-S4, MEMO_IN, MEMO_OUT) per run; loaded by fin_brs_pulse.py';;

-- 28-Dec-2026 (PNB added): base views over both banks; each bank's PULSE views filter one bank, so each report's
-- latest-date default is that bank's own latest BRS. Statement labels come from the BRS file (STATEMENT lines), so each
-- bank shows its own SAP G/L numbers (BOM 171/172/174, PNB 131/132/133).
create or replace view V2RETAIL.GOLD.V_FIN_BRS_STATEMENT_BASE as
select r.BANK_ACCOUNT, r.BANK_NAME, r.AS_ON, r.RUN_AT, r.REQUESTED_BY, r.LOADED_AT, l.LINE_NO, l.NAME PARTICULAR,
       case l.LINE_NO when 2 then r.S1_CNT when 3 then r.S2_CNT when 4 then r.S3_CNT when 5 then r.S4_CNT end::number ITEMS,
       l.AMOUNT
  from V2RETAIL.GOLD.FIN_BRS_RUN r
  join V2RETAIL.GOLD.FIN_BRS_LINE l on l.RUN_ID = r.RUN_ID and l.SECTION = 'STATEMENT'
union all
select BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, LOADED_AT, 13,
       'Memo: credited by bank, in SAP incoming G/L, not yet in main (not part of BRS)', MEMO_IN_CNT, MEMO_IN_AMT
  from V2RETAIL.GOLD.FIN_BRS_RUN
union all
select BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, LOADED_AT, 14,
       'Memo: debited by bank, in SAP outgoing G/L, not yet in main (not part of BRS)', MEMO_OUT_CNT, MEMO_OUT_AMT
  from V2RETAIL.GOLD.FIN_BRS_RUN;;
create or replace view V2RETAIL.GOLD.V_FIN_BRS_LINE_BASE as
select BANK_ACCOUNT, AS_ON, SECTION, LINE_NO, NAME, TXN_DATE, REF_NO, AMOUNT, REMARKS, CLEARING_DATE, DOC_NO, BANK_LINE,
       CLEARING_DOC, datediff(day, TXN_DATE, AS_ON) AGE_DAYS,
       case when datediff(day, TXN_DATE, AS_ON) <= 7 then '1. 0-7 DAYS' when datediff(day, TXN_DATE, AS_ON) <= 30 then '2. 8-30 DAYS'
            when datediff(day, TXN_DATE, AS_ON) <= 90 then '3. 31-90 DAYS' else '4. ABOVE 90 DAYS' end AGE_BUCKET, LOADED_AT
  from V2RETAIL.GOLD.FIN_BRS_LINE where SECTION in ('S1', 'S2', 'S3', 'S4');;

-- BOM-7601
create or replace view V2RETAIL.PULSE.V_FIN_BRS_STATEMENT copy grants as
select * from V2RETAIL.GOLD.V_FIN_BRS_STATEMENT_BASE where BANK_ACCOUNT = 'BOM-7601';;
create or replace view V2RETAIL.PULSE.V_FIN_BRS_S1 copy grants as
select BANK_ACCOUNT, AS_ON, LINE_NO, NAME, TXN_DATE, REF_NO, AMOUNT, REMARKS, AGE_DAYS, AGE_BUCKET, LOADED_AT
  from V2RETAIL.GOLD.V_FIN_BRS_LINE_BASE where BANK_ACCOUNT = 'BOM-7601' and SECTION = 'S1';;
create or replace view V2RETAIL.PULSE.V_FIN_BRS_S2 copy grants as
select BANK_ACCOUNT, AS_ON, LINE_NO, NAME, TXN_DATE, REF_NO, AMOUNT, REMARKS, AGE_DAYS, AGE_BUCKET, LOADED_AT
  from V2RETAIL.GOLD.V_FIN_BRS_LINE_BASE where BANK_ACCOUNT = 'BOM-7601' and SECTION = 'S2';;
create or replace view V2RETAIL.PULSE.V_FIN_BRS_S3 copy grants as
select BANK_ACCOUNT, AS_ON, LINE_NO, NAME, TXN_DATE, REF_NO, AMOUNT, CLEARING_DATE, AGE_DAYS, AGE_BUCKET, LOADED_AT
  from V2RETAIL.GOLD.V_FIN_BRS_LINE_BASE where BANK_ACCOUNT = 'BOM-7601' and SECTION = 'S3';;
create or replace view V2RETAIL.PULSE.V_FIN_BRS_S4 copy grants as
select BANK_ACCOUNT, AS_ON, LINE_NO, NAME, TXN_DATE, REF_NO, AMOUNT, DOC_NO, BANK_LINE, CLEARING_DOC, AGE_DAYS, AGE_BUCKET, LOADED_AT
  from V2RETAIL.GOLD.V_FIN_BRS_LINE_BASE where BANK_ACCOUNT = 'BOM-7601' and SECTION = 'S4';;

-- PNB-0252
create or replace view V2RETAIL.PULSE.V_FIN_BRS_PNB_STATEMENT copy grants as
select * from V2RETAIL.GOLD.V_FIN_BRS_STATEMENT_BASE where BANK_ACCOUNT = 'PNB-0252';;
create or replace view V2RETAIL.PULSE.V_FIN_BRS_PNB_S1 copy grants as
select BANK_ACCOUNT, AS_ON, LINE_NO, NAME, TXN_DATE, REF_NO, AMOUNT, REMARKS, AGE_DAYS, AGE_BUCKET, LOADED_AT
  from V2RETAIL.GOLD.V_FIN_BRS_LINE_BASE where BANK_ACCOUNT = 'PNB-0252' and SECTION = 'S1';;
create or replace view V2RETAIL.PULSE.V_FIN_BRS_PNB_S2 copy grants as
select BANK_ACCOUNT, AS_ON, LINE_NO, NAME, TXN_DATE, REF_NO, AMOUNT, REMARKS, AGE_DAYS, AGE_BUCKET, LOADED_AT
  from V2RETAIL.GOLD.V_FIN_BRS_LINE_BASE where BANK_ACCOUNT = 'PNB-0252' and SECTION = 'S2';;
create or replace view V2RETAIL.PULSE.V_FIN_BRS_PNB_S3 copy grants as
select BANK_ACCOUNT, AS_ON, LINE_NO, NAME, TXN_DATE, REF_NO, AMOUNT, CLEARING_DATE, AGE_DAYS, AGE_BUCKET, LOADED_AT
  from V2RETAIL.GOLD.V_FIN_BRS_LINE_BASE where BANK_ACCOUNT = 'PNB-0252' and SECTION = 'S3';;
create or replace view V2RETAIL.PULSE.V_FIN_BRS_PNB_S4 copy grants as
select BANK_ACCOUNT, AS_ON, LINE_NO, NAME, TXN_DATE, REF_NO, AMOUNT, DOC_NO, BANK_LINE, CLEARING_DOC, AGE_DAYS, AGE_BUCKET, LOADED_AT
  from V2RETAIL.GOLD.V_FIN_BRS_LINE_BASE where BANK_ACCOUNT = 'PNB-0252' and SECTION = 'S4';;

grant select on view V2RETAIL.PULSE.V_FIN_BRS_STATEMENT to role PULSE_SVC_ROLE;;
grant select on view V2RETAIL.PULSE.V_FIN_BRS_S1 to role PULSE_SVC_ROLE;;
grant select on view V2RETAIL.PULSE.V_FIN_BRS_S2 to role PULSE_SVC_ROLE;;
grant select on view V2RETAIL.PULSE.V_FIN_BRS_S3 to role PULSE_SVC_ROLE;;
grant select on view V2RETAIL.PULSE.V_FIN_BRS_S4 to role PULSE_SVC_ROLE;;
grant select on view V2RETAIL.PULSE.V_FIN_BRS_PNB_STATEMENT to role PULSE_SVC_ROLE;;
grant select on view V2RETAIL.PULSE.V_FIN_BRS_PNB_S1 to role PULSE_SVC_ROLE;;
grant select on view V2RETAIL.PULSE.V_FIN_BRS_PNB_S2 to role PULSE_SVC_ROLE;;
grant select on view V2RETAIL.PULSE.V_FIN_BRS_PNB_S3 to role PULSE_SVC_ROLE;;
grant select on view V2RETAIL.PULSE.V_FIN_BRS_PNB_S4 to role PULSE_SVC_ROLE
