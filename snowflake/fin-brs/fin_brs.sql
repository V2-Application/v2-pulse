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

-- Main statement: one row per BRS line, in the BRS order.
create or replace view V2RETAIL.PULSE.V_FIN_BRS_STATEMENT copy grants as
select BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, LOADED_AT, 1 LINE_NO, 'Balance as per Bank Statement' PARTICULAR, null::number ITEMS, (BANK_BAL)::number(18,2) AMOUNT from V2RETAIL.GOLD.FIN_BRS_RUN
union all
select BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, LOADED_AT, 2 LINE_NO, 'Less: Credit received but entry not yet done in books' PARTICULAR, S1_CNT::number ITEMS, (S1_AMT)::number(18,2) AMOUNT from V2RETAIL.GOLD.FIN_BRS_RUN
union all
select BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, LOADED_AT, 3 LINE_NO, 'Add: Amount debited by Bank entry pending in books' PARTICULAR, S2_CNT::number ITEMS, (S2_AMT)::number(18,2) AMOUNT from V2RETAIL.GOLD.FIN_BRS_RUN
union all
select BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, LOADED_AT, 4 LINE_NO, 'Add: Cheques deposited but not yet credited by Bank' PARTICULAR, S3_CNT::number ITEMS, (S3_AMT)::number(18,2) AMOUNT from V2RETAIL.GOLD.FIN_BRS_RUN
union all
select BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, LOADED_AT, 5 LINE_NO, 'Less: Cheques Issued but not yet presented for payment' PARTICULAR, S4_CNT::number ITEMS, (S4_AMT)::number(18,2) AMOUNT from V2RETAIL.GOLD.FIN_BRS_RUN
union all
select BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, LOADED_AT, 6 LINE_NO, 'Balance as per books' PARTICULAR, null::number ITEMS, (BOOKS_BAL)::number(18,2) AMOUNT from V2RETAIL.GOLD.FIN_BRS_RUN
union all
select BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, LOADED_AT, 7 LINE_NO, 'Transactions as per SAP (In-coming)_2330000174' PARTICULAR, null::number ITEMS, (SAP_IN)::number(18,2) AMOUNT from V2RETAIL.GOLD.FIN_BRS_RUN
union all
select BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, LOADED_AT, 8 LINE_NO, 'Transactions as per SAP (Out-going)_2330000172' PARTICULAR, null::number ITEMS, (SAP_OUT)::number(18,2) AMOUNT from V2RETAIL.GOLD.FIN_BRS_RUN
union all
select BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, LOADED_AT, 9 LINE_NO, 'Transactions as per SAP (Main)_15202741/2330000171' PARTICULAR, null::number ITEMS, (SAP_MAIN)::number(18,2) AMOUNT from V2RETAIL.GOLD.FIN_BRS_RUN
union all
select BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, LOADED_AT, 10 LINE_NO, 'Net Balance as per SAP' PARTICULAR, null::number ITEMS, (SAP_NET)::number(18,2) AMOUNT from V2RETAIL.GOLD.FIN_BRS_RUN
union all
select BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, LOADED_AT, 11 LINE_NO, 'Difference (books - SAP)' PARTICULAR, null::number ITEMS, (DIFFERENCE)::number(18,2) AMOUNT from V2RETAIL.GOLD.FIN_BRS_RUN
union all
select BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, LOADED_AT, 12 LINE_NO, 'Memo: credited by bank, in SAP incoming 2330000174, not yet in main (not part of BRS)' PARTICULAR, MEMO_IN_CNT::number ITEMS, (MEMO_IN_AMT)::number(18,2) AMOUNT from V2RETAIL.GOLD.FIN_BRS_RUN
union all
select BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, LOADED_AT, 13 LINE_NO, 'Memo: debited by bank, in SAP outgoing 2330000172, not yet in main (not part of BRS)' PARTICULAR, MEMO_OUT_CNT::number ITEMS, (MEMO_OUT_AMT)::number(18,2) AMOUNT from V2RETAIL.GOLD.FIN_BRS_RUN;;

create or replace view V2RETAIL.PULSE.V_FIN_BRS_S1 copy grants as
select BANK_ACCOUNT, AS_ON, LINE_NO, NAME, TXN_DATE, REF_NO, AMOUNT, REMARKS, datediff(day, TXN_DATE, AS_ON) AGE_DAYS,
       case when datediff(day, TXN_DATE, AS_ON) <= 7 then '1. 0-7 DAYS' when datediff(day, TXN_DATE, AS_ON) <= 30 then '2. 8-30 DAYS'
            when datediff(day, TXN_DATE, AS_ON) <= 90 then '3. 31-90 DAYS' else '4. ABOVE 90 DAYS' end AGE_BUCKET, LOADED_AT
  from V2RETAIL.GOLD.FIN_BRS_LINE where SECTION = 'S1';;
create or replace view V2RETAIL.PULSE.V_FIN_BRS_S2 copy grants as
select BANK_ACCOUNT, AS_ON, LINE_NO, NAME, TXN_DATE, REF_NO, AMOUNT, REMARKS, datediff(day, TXN_DATE, AS_ON) AGE_DAYS,
       case when datediff(day, TXN_DATE, AS_ON) <= 7 then '1. 0-7 DAYS' when datediff(day, TXN_DATE, AS_ON) <= 30 then '2. 8-30 DAYS'
            when datediff(day, TXN_DATE, AS_ON) <= 90 then '3. 31-90 DAYS' else '4. ABOVE 90 DAYS' end AGE_BUCKET, LOADED_AT
  from V2RETAIL.GOLD.FIN_BRS_LINE where SECTION = 'S2';;
create or replace view V2RETAIL.PULSE.V_FIN_BRS_S3 copy grants as
select BANK_ACCOUNT, AS_ON, LINE_NO, NAME, TXN_DATE, REF_NO, AMOUNT, CLEARING_DATE, datediff(day, TXN_DATE, AS_ON) AGE_DAYS,
       case when datediff(day, TXN_DATE, AS_ON) <= 7 then '1. 0-7 DAYS' when datediff(day, TXN_DATE, AS_ON) <= 30 then '2. 8-30 DAYS'
            when datediff(day, TXN_DATE, AS_ON) <= 90 then '3. 31-90 DAYS' else '4. ABOVE 90 DAYS' end AGE_BUCKET, LOADED_AT
  from V2RETAIL.GOLD.FIN_BRS_LINE where SECTION = 'S3';;
create or replace view V2RETAIL.PULSE.V_FIN_BRS_S4 copy grants as
select BANK_ACCOUNT, AS_ON, LINE_NO, NAME, TXN_DATE, REF_NO, AMOUNT, DOC_NO, BANK_LINE, CLEARING_DOC,
       datediff(day, TXN_DATE, AS_ON) AGE_DAYS,
       case when datediff(day, TXN_DATE, AS_ON) <= 7 then '1. 0-7 DAYS' when datediff(day, TXN_DATE, AS_ON) <= 30 then '2. 8-30 DAYS'
            when datediff(day, TXN_DATE, AS_ON) <= 90 then '3. 31-90 DAYS' else '4. ABOVE 90 DAYS' end AGE_BUCKET, LOADED_AT
  from V2RETAIL.GOLD.FIN_BRS_LINE where SECTION = 'S4';;

grant select on view V2RETAIL.PULSE.V_FIN_BRS_STATEMENT to role PULSE_SVC_ROLE;;
grant select on view V2RETAIL.PULSE.V_FIN_BRS_S1 to role PULSE_SVC_ROLE;;
grant select on view V2RETAIL.PULSE.V_FIN_BRS_S2 to role PULSE_SVC_ROLE;;
grant select on view V2RETAIL.PULSE.V_FIN_BRS_S3 to role PULSE_SVC_ROLE;;
grant select on view V2RETAIL.PULSE.V_FIN_BRS_S4 to role PULSE_SVC_ROLE
