-- RDC BLANK BIN TYPE tab (user 25-11-2026): E01 (DH24) / E03 (DW01) pick bins whose LAGP.LPTYP (bin type F1/G1) is blank
-- AND which hold stock. Bin x article, with last movement, how stock came in, and why the bin type is blank.
-- Rebuilt once a day 06:00 IST by GOLD.TASK_RDC_BLANK_BINTYPE (sources land ~23:30-02:00 IST).

create table if not exists V2RETAIL.GOLD.WM_MVT_TYPE_V2R (BWLVS varchar, LBWAT varchar);
-- T333T (LGNUM V2R, EN) copied from SAP PRD 25-11-2026
truncate table V2RETAIL.GOLD.WM_MVT_TYPE_V2R;
insert into V2RETAIL.GOLD.WM_MVT_TYPE_V2R values
('091','Putaway pre-pick. HU'),('092','Remove HU from Stock'),('093','GR handling unit'),('094','GI Handling Unit'),('099','Repack'),
('101','Goods Receipt for PO'),('102','Cancel GR for pur. order'),('103','GR production order'),('104','Cancel GR production ord.'),
('201','GI to cost center'),('202','Cancel GI to cost center'),('231','GI to sales order'),('232','Cancel GI to sales order'),
('241','GI to fixed assets'),('242','Cancel GI to fixed assets'),('255','GI general'),('256','Cancel GI general'),('261','GI to order'),
('262','Cancel GI to order'),('281','GI network'),('282','Cancel GI network'),('301','Stock tr.site st.rem.'),('302','Stock tr.site st.plcmnt'),
('311','Stock tr.stor.loc.st.rem.'),('312','Stock tr.stor.loc.st.plcm'),('317','Stck.tr.SLoc. StckRem JIT'),('318','Stck.tr.SLoc. StckPlcmJIT'),
('319','Replen. for production'),('321','Posting change, quality'),('331','GI to sample'),('332','Cancel GI to sample'),
('344','Transfer stock to block'),('350','Replenishment Kanban'),('375','Storage Type - St Type'),('451','Returns from customers'),
('494','Picked From MSA to ShadeC'),('501','Stock tr.stor.loc.st.rem.'),('502','Cancel GR without pur.or.'),('561','Init. entry of inv. data'),
('562','Cancel entry of inv.data'),('601','GI to delivery note'),('602','Cancellation GI delivery'),('603','GI delivery note, fix.bin'),
('651','Returns via delivery doc.'),('653','Returns via delivery doc.'),('694','Ecom Delivery Ready PGI'),('711','Decrease differences'),
('712','Increase differences'),('794','ECOPicking-Packing Single'),('795','QC Fail From Packing'),('801','GR production via WM'),
('802','Cancel.GR prod.via WM'),('811','Decrease differences'),('812','Increase differences'),('813','Pass on positive acc.data'),
('814','Pass on negative acc.data'),('849','V2R-Stock-take v04 trf v1'),('851','Retail TO b Pick From MSA'),('852','Retail Picked From MSA'),
('853','TPL -MSA Picked Inventory'),('854','PTL -V07-V08 Inv'),('855','GRT -V06-V09 Inv'),('856','GRT -V09-V10 Inv'),('857','GRT -V10-V12 Inv'),
('858','GRT -V08-V15 Inv'),('859','GRT -V15-V16 Inv'),('863','PTL -V19 Inv'),('864','PTL -V14-V18 Inv'),('865','PTL V60 HU PCKG & Weighin'),
('866','PTL V61 Pckd HU pend TRF'),('867','PTL V62 Floor DCLA'),('868','PTL V63 G Floor DCLA'),('869','PTL CLA area'),
('870','PTL V64 Pending Lorry Stg'),('871','PTL V65 lorry Loading Pro'),('874','ST GRT PUTAWAY AREA'),('881','Stock transfer E01 to V05'),
('882','Stock transfer V05 to V06'),('883','Picked as pr Wave V06-V09'),('884','Reciev at flr stg V19-V10'),('885','Reciev at gnd flr V10-V12'),
('886','Store stg area V12-V14'),('887','Store sort area V14-V07'),('888','PLT REC AT HUBSTATION-V23'),('889','Rec at HUB sorting - V24'),
('890','Stk move to V25'),('891','Stk move to V26'),('894','Picked From MSA'),('899','ECOM Picking Order'),('912','Stock tr.stor.loc.st.plcm'),
('940','ECOM Return Putway Proce'),('991','ECOM Cancel movment'),('992','Order Block Area'),('993','Picking Not Found'),
('994','Picking From MSA ECOM'),('998','Warehouse supervision'),('999','Warehouse Internal Movement');

create or replace procedure V2RETAIL.GOLD.SP_RDC_BLANK_BINTYPE()
returns varchar language sql execute as caller as
$$
begin
create or replace temporary table T_BLANK_BIN as
select decode(LGTYP, 'E01', 'DH24', 'E03', 'DW01', 'E04', 'DK04') as RDC_CD, LGTYP, LGPLA, coalesce(KOBER, '') as KOBER, KZLER, UNAME, LAEDT, BDATU, BTANR
from V2RETAIL.BRONZE.LAGP
where LGNUM = 'V2R' and LGTYP in ('E01', 'E03', 'E04') and coalesce(trim(LPTYP), '') = ''   -- 26-11 DK04 E04 added
  and coalesce(KOBER, '') not in ('BLK', 'BLF')
qualify row_number() over (partition by LGTYP, LGPLA order by LAEDT desc nulls last) = 1;

-- live quants (BRONZE.LQUA ~01:00 IST), only blank-type bins with stock
create or replace temporary table T_STK as
select b.RDC_CD, b.LGTYP, b.LGPLA, ltrim(q.MATNR, '0') as ART, max(q.LGORT) as LGORT,
       sum(try_to_number(q.GESME, 18, 3)) as QTY, max(q.WDATU) as WDATU
from V2RETAIL.BRONZE.LQUA q
join T_BLANK_BIN b on q.LGNUM = 'V2R' and q.LGTYP = b.LGTYP and q.LGPLA = b.LGPLA
group by 1, 2, 3, 4 having sum(try_to_number(q.GESME, 18, 3)) > 0;

-- last TO that brought stock INTO the bin
create or replace temporary table T_IN as
select p.NLTYP, p.NLPLA, p.TANUM, p.VLTYP, p.VLPLA, p.QDATU, p.QNAME
from V2RETAIL.BRONZE.LTAP p
join (select distinct LGTYP, LGPLA from T_STK) s on p.LGNUM = 'V2R' and p.NLTYP = s.LGTYP and p.NLPLA = s.LGPLA
qualify row_number() over (partition by p.NLTYP, p.NLPLA order by p.QDATU desc nulls last, p.TANUM desc) = 1;

-- last BIN-GRT pick out of the bin (bin -> V05/V06) since 31-08-2026 (ZBIN_GRT_DATA_SAVE clears LPTYP)
create or replace temporary table T_GRT as
select p.VLTYP, p.VLPLA, max(p.QDATU) as GRT_DATE
from V2RETAIL.BRONZE.LTAP p
join (select distinct LGTYP, LGPLA from T_STK) s on p.LGNUM = 'V2R' and p.VLTYP = s.LGTYP and p.VLPLA = s.LGPLA
where p.NLTYP in ('V05', 'V06') and p.QDATU >= '20260831'
group by 1, 2;

-- last MSA stock-take save into the bin (V11 -> bin; FM ZWM_RFC_STOCK_TAKE_SAVE_V11 sets LPTYP = IM_BIN_TYPE, blank if not passed)
create or replace temporary table T_V11 as
select p.NLTYP, p.NLPLA, max(p.QDATU) as V11_DATE
from V2RETAIL.BRONZE.LTAP p
join (select distinct LGTYP, LGPLA from T_STK) s on p.LGNUM = 'V2R' and p.NLTYP = s.LGTYP and p.NLPLA = s.LGPLA
where p.VLTYP = 'V11'
group by 1, 2;

create or replace temporary table T_TO as
select TANUM, BWLVS, BNAME from V2RETAIL.BRONZE.LTAK
where LGNUM = 'V2R' and TANUM in (select BTANR from T_BLANK_BIN where LGPLA in (select LGPLA from T_STK) union select TANUM from T_IN)
qualify row_number() over (partition by TANUM order by _LOADED_AT desc) = 1;

create or replace table V2RETAIL.GOLD.RDC_BLANK_BINTYPE_STK as
with price as (
    select BWKEY, MATNR as ART, try_to_number(VERPR, 18, 3) / nullif(try_to_number(PEINH), 0) as MAP
    from V2RETAIL.BRONZE.MBEW where BWKEY in ('DH24', 'DW01', 'DK04') and coalesce(BWTAR, '') = ''
    qualify row_number() over (partition by BWKEY, MATNR order by TIMESTAMP desc) = 1
), art as (
    select VAR_ARTICLE_TXT as ART, SEG, DIV, SUB_DIV, MAJ_CAT, GEN_ART_NUMBER_TXT as GEN_ART, ARTICLE_DESC, MRP, SIZE_1
    from V2RETAIL.SILVER.V_VAR_ARTICLE_MASTER
    qualify row_number() over (partition by VAR_ARTICLE_TXT order by MODIFY_DATE desc nulls last) = 1
), bin_tot as (
    select LGTYP, LGPLA, sum(QTY) as BIN_QTY, count(*) as BIN_ARTS from T_STK group by 1, 2
), x as (
select s.RDC_CD, decode(s.RDC_CD, 'DH24', 'FRK-RDC', 'DW01', 'KOL-RDC', 'DK04', 'BLR-RDC') as RDC, s.LGTYP as STORAGE_TYPE, s.LGORT as SLOC,
       iff(s.LGPLA rlike '^[A-Z][0-9]-[0-9]{4}-.*', substr(s.LGPLA, 2, 1), 'BLANK') as FLOOR,
       iff(s.LGPLA rlike '^[A-Z][0-9]-[0-9]{4}-.*', left(s.LGPLA, 1), 'BLANK') as SECTION,
       s.LGPLA as BIN, coalesce(nullif(b.KOBER, ''), 'BLANK') as PICK_AREA,
       case b.KOBER when 'F01' then 'F1' when 'G01' then 'G1' else 'NOT KNOWN' end as EXPECTED_BIN_TYPE,
       coalesce(a.SEG, 'BLANK') as SEGMENT, coalesce(a.DIV, 'BLANK') as DIVISION, coalesce(a.SUB_DIV, 'BLANK') as SUB_DIVISION,
       coalesce(a.MAJ_CAT, 'BLANK') as MAJ_CATEGORY, a.GEN_ART as GEN_ARTICLE, s.ART as ARTICLE, a.ARTICLE_DESC, a.SIZE_1 as SIZE, a.MRP,
       s.QTY as STK_QTY, round(s.QTY * coalesce(p.MAP, 0), 2) as STK_VAL, bt.BIN_QTY as BIN_STK_QTY, bt.BIN_ARTS as BIN_ARTICLES,
       -- last movement of the bin (LAGP last TO)
       to_varchar(try_to_date(b.BDATU, 'YYYYMMDD'), 'YYYY-MM-DD') as LAST_MOVEMENT_DATE,
       datediff('day', try_to_date(b.BDATU, 'YYYYMMDD'), current_date()) as DAYS_SINCE_LAST_MOVEMENT,
       ltrim(b.BTANR, '0') as LAST_TO, lt.BWLVS as LAST_TO_MVT, lt.BWLVS || ' ' || coalesce(lm.LBWAT, '') as LAST_TO_MOVEMENT,
       lt.BNAME as LAST_TO_USER,
       -- how the stock came into the bin (last TO with this bin as destination)
       to_varchar(try_to_date(i.QDATU, 'YYYYMMDD'), 'YYYY-MM-DD') as LAST_PUTAWAY_DATE, ltrim(i.TANUM, '0') as LAST_PUTAWAY_TO,
       it.BWLVS || ' ' || coalesce(im.LBWAT, '') as LAST_PUTAWAY_MOVEMENT, i.VLTYP || ' / ' || i.VLPLA as PUTAWAY_FROM,
       coalesce(nullif(i.QNAME, ''), it.BNAME) as PUTAWAY_USER,
       case when i.VLTYP = 'V11' then 'MSA -> pick bin putaway (HHT, V11 to ' || s.LGTYP || ')'
            when i.VLTYP = 'V04' then 'Re-putaway from V04 (inventory / pick return, HHT)'
            when i.VLTYP in ('E01', 'E03', 'E04', 'G01', 'G03', 'G04') then 'Bin to bin transfer (HHT / LT01)'
            when i.VLTYP = 'V01' then 'Putaway from V01 (GRC area)'
            when i.VLTYP is null then 'No putaway TO found'
            else 'Putaway from ' || i.VLTYP end as PUTAWAY_PROCESS,
       case when coalesce(nullif(i.QNAME, ''), it.BNAME) = 'BATCHUSER' then 'HHT / RFC (BATCHUSER)'
            when coalesce(nullif(i.QNAME, ''), it.BNAME) ilike '%SCAN%' then 'HHT scanner user'
            when coalesce(nullif(i.QNAME, ''), it.BNAME) ilike 'SCM_HO%' or coalesce(nullif(i.QNAME, ''), it.BNAME) = 'POWERBI' then 'Portal RFC user'
            when coalesce(nullif(i.QNAME, ''), it.BNAME) ilike '%INV%' then 'Inventory team'
            when i.TANUM is null then 'NA'
            else 'SAP dialog user' end as PUTAWAY_CHANNEL,
       to_varchar(try_to_date(g.GRT_DATE, 'YYYYMMDD'), 'YYYY-MM-DD') as LAST_BIN_GRT_PICK_DATE,
       b.UNAME as BIN_MASTER_CHANGED_BY, to_varchar(try_to_date(b.LAEDT, 'YYYYMMDD'), 'YYYY-MM-DD') as BIN_MASTER_CHANGED_ON,
       case when v.V11_DATE is not null and v.V11_DATE >= coalesce(g.GRT_DATE, '0') then 'MSA STOCK TAKE (V11) SAVE CLEARED BIN TYPE'
            when g.GRT_DATE is not null then 'BIN-GRT HHT PICK CLEARED BIN TYPE'
            else 'OTHER / NOT TRACED' end as BLANK_REASON,
       case when v.V11_DATE is not null and v.V11_DATE >= coalesce(g.GRT_DATE, '0')
            then 'HHT MSA stock-take save (RFC FM ZWM_RFC_STOCK_TAKE_SAVE_V11, user BATCHUSER) puts V11 stock into the bin with a 999 TO and overwrites the bin master with LPTYP = bin type sent by HHT; HHT sends none, so LPTYP becomes blank. Last V11 save into bin ' || to_varchar(try_to_date(v.V11_DATE, 'YYYYMMDD'), 'DD-MM-YYYY') || '.'
            when g.GRT_DATE is not null
            then 'HHT BIN-GRT pick save (RFC FM ZBIN_GRT_DATA_SAVE, live since 31-08-2026) blanks LPTYP of every picked bin; putaway does not set it back. Last BIN-GRT pick ' || to_varchar(try_to_date(g.GRT_DATE, 'YYYYMMDD'), 'DD-MM-YYYY') || '.'
            else 'No V11 stock-take save or BIN-GRT pick found on this bin. Bin master last changed by ' || coalesce(b.UNAME, '?') || ' on ' || coalesce(to_varchar(try_to_date(b.LAEDT, 'YYYYMMDD'), 'DD-MM-YYYY'), '?') || ' (bin created via ZLS01 without bin type, or type removed manually).' end as REASON_DETAIL,
       case when v.V11_DATE is not null and v.V11_DATE >= coalesce(g.GRT_DATE, '0') then 'HHT MSA STOCK TAKE V11 (FM ZWM_RFC_STOCK_TAKE_SAVE_V11)'
            when g.GRT_DATE is not null then 'HHT BIN-GRT PICK (FM ZBIN_GRT_DATA_SAVE)'
            else 'NOT TRACED (' || coalesce(b.UNAME, '?') || ')' end as CLEARED_BY_PROCESS_TCODE,
       to_varchar(try_to_date(v.V11_DATE, 'YYYYMMDD'), 'YYYY-MM-DD') as LAST_V11_SAVE_DATE,
       'Set bin type ' || case b.KOBER when 'F01' then 'F1' when 'G01' then 'G1' else 'F1/G1' end || ' via ZWM_LS02_UPD (Excel) or LS02N' as FIX,
       s.RDC_CD || '|' || s.LGPLA as RDC_BIN,
       to_varchar(convert_timezone('Asia/Kolkata', current_timestamp()), 'DD-MM-YYYY HH24:MI') as LAST_REFRESHED
from T_STK s
join T_BLANK_BIN b on b.LGTYP = s.LGTYP and b.LGPLA = s.LGPLA
join bin_tot bt on bt.LGTYP = s.LGTYP and bt.LGPLA = s.LGPLA
left join art a on a.ART = s.ART
left join price p on p.BWKEY = s.RDC_CD and p.ART = s.ART
left join T_TO lt on lt.TANUM = b.BTANR
left join V2RETAIL.GOLD.WM_MVT_TYPE_V2R lm on lm.BWLVS = lt.BWLVS
left join T_IN i on i.NLTYP = s.LGTYP and i.NLPLA = s.LGPLA
left join T_TO it on it.TANUM = i.TANUM
left join V2RETAIL.GOLD.WM_MVT_TYPE_V2R im on im.BWLVS = it.BWLVS
left join T_GRT g on g.VLTYP = s.LGTYP and g.VLPLA = s.LGPLA
left join T_V11 v on v.NLTYP = s.LGTYP and v.NLPLA = s.LGPLA
)
select * from x;
return 'ok';
end;
$$;

call V2RETAIL.GOLD.SP_RDC_BLANK_BINTYPE();

select RDC_CD, BLANK_REASON, count(distinct BIN) bins, sum(STK_QTY) qty, sum(STK_VAL) val from V2RETAIL.GOLD.RDC_BLANK_BINTYPE_STK group by 1, 2 order by 1, 2;
