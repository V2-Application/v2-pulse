-- CREDITORS REPORT: advances with special GL indicator 'A' -> advance type, PO, PO GL, cashflow head (2026-12-05).
-- User 04-Dec: "check if there is advance with gl note as a then it is a advance entry use its po tagged or something
-- then use its gl type or name to show that in the cashflow"; 05-Dec: "do the point 1", "use snowflake".
-- Everything from Snowflake (no SAP reads):
--   advance GL   : BRONZE.BSIK (BUKRS 1100, UMSKZ, HKONT) -> GOLD.CREDITORS_ADV_DOC, kept across days so an advance
--                  that is cleared later keeps its 'A' on the old snapshots.
--                  GL names (BRONZE.SKAT): 2410000010 Advance to Trade Creditor, 2410000020 Service, 2410000021 Power &
--                  Fuel, 2410000030 Capex, 2410000040 Rent, 2410000110 Advertisement Service, 2411000010 Employees.
--   PO           : SAP's PO field is empty on every 'A' line; the PO is typed in the line text: "ADV AGAIN PO52*13421"
--                  = 5200013421 (2 digits + zero-filled to 10), or the full 10 digits. FN_TEXT_PO reads it; the PO is
--                  used only when BRONZE.EKKO says it is the same vendor's.
--   PO GL        : BRONZE.ACDOCA lines carrying the PO: KTOSL KBS = the PO's account-assigned GL (cost centre POs),
--                  else BSX = the stock GL (stock POs). Only POs already received/invoiced have one.
--   PO material  : BRONZE.EKPO largest item -> MATKL -> BRONZE.T023T name, and KNTTP (K cost centre, A asset, blank stock).
-- Idempotent. Apply with sf_admin.py --user DHYANU_SVC --role PROGRAMMER_DEV_ROLE --run snowflake_creditors_adv.sql

create or replace function V2RETAIL.GOLD.FN_TEXT_PO(T varchar)
  returns varchar
  comment = 'PO number typed in an FI line text: 10 digits starting 4/5, or the short form 52*13421 = 5200013421'
as
$$
  coalesce(regexp_substr(T, '(^|[^0-9])([45][0-9]{9})([^0-9]|$)', 1, 1, 'e', 2),
           regexp_substr(upper(T), '([45][0-9]) *[*]+ *([0-9]{3,8})', 1, 1, 'e', 1)
             || lpad(regexp_substr(upper(T), '([45][0-9]) *[*]+ *([0-9]{3,8})', 1, 1, 'e', 2), 8, '0'))
$$;

create table if not exists V2RETAIL.GOLD.CREDITORS_ADV_DOC (
  BELNR VARCHAR, GJAHR VARCHAR, VENDOR VARCHAR,   -- unpadded, as in CREDITORS_OPEN_ITEM
  UMSKZ VARCHAR,                                   -- special GL indicator (A = advance / down payment)
  ADV_GL VARCHAR,                                  -- the special GL account the item sits on (BSIK.HKONT)
  FIRST_SEEN DATE, LAST_SEEN DATE);

create table if not exists V2RETAIL.GOLD.CREDITORS_ADV_PO (
  EBELN VARCHAR, VENDOR VARCHAR, BSART VARCHAR,
  ACCT_ASSIGN VARCHAR,                             -- COST CENTRE / ASSET / STOCK / other KNTTP
  MATKL VARCHAR, MATGRP_NAME VARCHAR,
  PO_GL VARCHAR, PO_GL_SRC VARCHAR,                -- KBS (account-assigned) / BSX (stock) / null = nothing booked yet
  LOADED_AT TIMESTAMP_NTZ);

create or replace procedure V2RETAIL.GOLD.SP_REFRESH_CREDITORS_ADV()
  returns varchar
  language sql
  execute as owner
as
$$
declare
  n_doc integer;
  n_po integer;
begin
  merge into V2RETAIL.GOLD.CREDITORS_ADV_DOC t
  using (select ltrim(BELNR, '0') BELNR, GJAHR::varchar GJAHR, ltrim(LIFNR, '0') VENDOR, UMSKZ, max(HKONT) ADV_GL
         from V2RETAIL.BRONZE.BSIK where BUKRS = '1100' and nullif(trim(UMSKZ), '') is not null
         group by 1, 2, 3, 4) s
  on t.BELNR = s.BELNR and t.GJAHR = s.GJAHR and t.VENDOR = s.VENDOR and t.UMSKZ = s.UMSKZ
  when matched then update set ADV_GL = s.ADV_GL, LAST_SEEN = current_date()
  when not matched then insert (BELNR, GJAHR, VENDOR, UMSKZ, ADV_GL, FIRST_SEEN, LAST_SEEN)
    values (s.BELNR, s.GJAHR, s.VENDOR, s.UMSKZ, s.ADV_GL, current_date(), current_date());
  n_doc := (select count(*) from V2RETAIL.GOLD.CREDITORS_ADV_DOC where UMSKZ = 'A');

  begin transaction;
  delete from V2RETAIL.GOLD.CREDITORS_ADV_PO;
  insert into V2RETAIL.GOLD.CREDITORS_ADV_PO
  with p as (
    select distinct V2RETAIL.GOLD.FN_TEXT_PO(LINE_TEXT) EBELN, ltrim(VENDOR, '0') VENDOR
    from V2RETAIL.GOLD.CREDITORS_OPEN_ITEM where ADVANCE > 0 and V2RETAIL.GOLD.FN_TEXT_PO(LINE_TEXT) is not null),
  k as (
    select p.EBELN, p.VENDOR, max(k.BSART) BSART
    from p join V2RETAIL.BRONZE.EKKO k on k.EBELN = p.EBELN and ltrim(k.LIFNR, '0') = p.VENDOR
    group by 1, 2),
  e as (
    select e.EBELN, nullif(trim(e.KNTTP), '') KNTTP, e.MATKL
    from V2RETAIL.BRONZE.EKPO e where e.EBELN in (select EBELN from k)
    qualify row_number() over (partition by e.EBELN order by try_to_double(e.NETWR::varchar) desc nulls last, e.EBELP) = 1),
  g as (
    select EBELN, RACCT, KTOSL
    from (select EBELN, RACCT, KTOSL, count(*) n from V2RETAIL.BRONZE.ACDOCA
          where RBUKRS = '1100' and EBELN in (select EBELN from k) and KTOSL in ('KBS', 'BSX') group by 1, 2, 3)
    qualify row_number() over (partition by EBELN order by iff(KTOSL = 'KBS', 0, 1), n desc, RACCT) = 1),
  mg as (select MATKL, max(WGBEZ) WGBEZ from V2RETAIL.BRONZE.T023T where SPRAS in ('E', 'EN') group by 1)
  select k.EBELN, k.VENDOR, k.BSART,
         case e.KNTTP when 'K' then 'COST CENTRE' when 'A' then 'ASSET' when 'F' then 'ORDER' when 'P' then 'PROJECT'
                      else iff(e.KNTTP is null, 'STOCK', e.KNTTP) end,
         e.MATKL, mg.WGBEZ, g.RACCT, g.KTOSL,
         convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz
  from k left join e on e.EBELN = k.EBELN left join g on g.EBELN = k.EBELN left join mg on mg.MATKL = e.MATKL;
  commit;
  n_po := (select count(*) from V2RETAIL.GOLD.CREDITORS_ADV_PO);
  return 'CREDITORS ADV: ' || n_doc || ' advance (A) documents, ' || n_po || ' POs from line texts';
end;
$$;

-- the VM's creditors job (CRM_DEV_ROLE) calls it every morning, whether or not SAP's report loaded
grant usage on procedure V2RETAIL.GOLD.SP_REFRESH_CREDITORS_ADV() to role CRM_DEV_ROLE;
call V2RETAIL.GOLD.SP_REFRESH_CREDITORS_ADV();
