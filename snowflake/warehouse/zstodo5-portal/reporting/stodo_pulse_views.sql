-- ZSTODO5 portal business review (2026-11-11). Base tables loaded by reporting/load_stodo_report.py.
create or replace view V2RETAIL.PULSE.V_WM_ZSTODO5_GAP copy grants as
select g."RUN_DATE" as RUN_DATE, to_char(g."RUN_DATE", 'DD-MM-YYYY') as RUN_DAY,
       to_char(g."RUN_DATE", 'YYYY-MM (MON)') as RUN_MONTH,
       g."DC" as DC, g."HUB" as HUB, g."STORE" as STORE, g."ALLOC_NO" as ALLOC_NO, g."ARTICLE" as ARTICLE,
       nvl(p.p_seg, '') as SEG, nvl(p.p_div, '') as "DIV", nvl(p.p_sub, '') as SUB_DIV, nvl(p.p_maj, '') as MAJ_CAT,
       g."ALLOC_QTY" as ALLOC_QTY, g."STO_QTY" as STO_QTY, g."PLANNED_QTY" as PLANNED_QTY, g."CREATED_QTY" as CREATED_QTY,
       g."GAP_NO_STOCK" as GAP_NO_STOCK, g."GAP_NOT_PLANNED" as GAP_NOT_PLANNED, g."GAP_SAP_FAILED" as GAP_SAP_FAILED,
       g."GAP_NOT_SENT" as GAP_NOT_SENT, g."GAP_TOTAL" as GAP_TOTAL,
       case when g."GAP_TOTAL" = 0 then 'FULL'
            when g."GAP_NO_STOCK" >= g."GAP_TOTAL" then 'NO STOCK IN PICK BINS'
            when g."GAP_NO_STOCK" > 0 then 'PART STOCK + OTHER'
            when g."GAP_SAP_FAILED" > 0 then 'SAP FAILED (' || g."SAP_FAIL_REASON" || ')'
            when g."GAP_NOT_PLANNED" > 0 then 'BELOW MIN DO SIZE / PACK'
            when g."GAP_NOT_SENT" > 0 then 'NOT SENT TO SAP' else 'OTHER' end as GAP_REASON,
       iff(g."GAP_TOTAL" > 0, 'GAP', 'FULL') as GAP_FLAG,
       g."PORTAL_DOS" as PORTAL_DOS, g."FILE" as PICKLIST_FILE, g."RUN_ID" as RUN_ID, g."BATCH" as BATCH, g."LOADED_AT" as LAST_REFRESHED,
       nvl(g."SAP_FAIL_CATEGORY", '') as SAP_FAIL_CATEGORY, nvl(g."SAP_FAIL_REMARK", '') as SAP_FAIL_REMARK,
       iff(g."GAP_SAP_FAILED" > 0, 'SAP FAILED', 'NO SAP FAILURE') as SAP_FAIL_FLAG
  from V2RETAIL.GOLD.ZSTODO5_GAP_LINES g
  left join (select ltrim(MATNR, '0') m, any_value(SEG) p_seg, any_value("DIV") p_div, any_value(SUB_DIV) p_sub,
                    any_value(MAJ_CAT) p_maj
               from V2RETAIL.SILVER.V_DIM_PRODUCT_V2 group by 1) p on p.m = ltrim(g."ARTICLE", '0');

create or replace view V2RETAIL.PULSE.V_WM_ZSTODO5_DAY copy grants as
with d as (
  select "POST_DATE" dte, "DC" dc, "SOURCE" src, count(*) dos, sum(iff("CREATED" = 'Y', 1, 0)) created,
         sum(iff("STATUS" like 'FAILED%', 1, 0)) failed, sum(iff("STATUS" like '%TO FAILED%', 1, 0)) no_to,
         count(distinct "STORE") stores, sum(nvl("SAP_DO_QTY", 0)) do_qty,
         sum(iff("PGI_STATUS" = 'PGI DONE', 1, 0)) pgi_done, sum(iff("PGI_STATUS" in ('PGI PENDING', 'PARTLY PGI'), 1, 0)) pgi_pend,
         sum(iff("PGI_STATUS" = 'DO DELETED', 1, 0)) deleted, sum(nvl("TO_QTY", 0)) to_q, sum(nvl("PICKED_QTY", 0)) picked, sum(iff("ISSUE_TYPE" = 'Bin short', 1, 0)) bin_short, sum(iff("ISSUE_TYPE" = 'Not in plant', 1, 0)) not_listed,
         max("LOADED_AT") refreshed
    from (select x.* replace (coalesce(r.rd, x."POST_DATE") as "POST_DATE")   -- 13-11: date = allocation batch (run) date
            from V2RETAIL.GOLD.ZSTODO5_DO_DAILY x
            left join (select "RUN_ID" rid, max("RUN_DATE") rd from V2RETAIL.GOLD.ZSTODO5_GAP_LINES group by 1) r
              on r.rid = x."RUN_ID") group by 1, 2, 3),
g as (
  select "RUN_DATE" dte, "DC" dc, sum("ALLOC_QTY") alloc, sum("CREATED_QTY") cre_q, sum("GAP_NO_STOCK") g_stock,
         sum("GAP_NOT_PLANNED") g_plan, sum("GAP_SAP_FAILED") g_sap, sum("GAP_NOT_SENT") g_sent
    from V2RETAIL.GOLD.ZSTODO5_GAP_LINES group by 1, 2)
select d.dte as POST_DATE, to_char(d.dte, 'DD-MM-YYYY') as POST_DAY, to_char(d.dte, 'YYYY-MM (MON)') as POST_MONTH,
       d.dc as DC, d.src as SOURCE, d.stores as STORES, d.dos as PORTAL_DOS, d.created as DOS_CREATED, d.failed as DOS_FAILED,
       d.no_to as DOS_NO_TO, round(d.created / nullif(d.dos, 0) * 100, 1) as CREATE_PCT, d.do_qty as DO_QTY,
       d.pgi_done as PGI_DONE, d.pgi_pend as PGI_PENDING, d.deleted as DOS_DELETED, d.to_q as TO_QTY, d.picked as PICKED_QTY, d.bin_short as FAIL_BIN_SHORT, d.not_listed as FAIL_NOT_LISTED,
       g.alloc as ALLOC_QTY, g.cre_q as CREATED_QTY, round(g.cre_q / nullif(g.alloc, 0) * 100, 1) as ALLOC_FILL_PCT,
       g.g_stock as GAP_NO_STOCK, g.g_plan as GAP_BELOW_MIN, g.g_sap as GAP_SAP_FAILED, g.g_sent as GAP_NOT_SENT,
       to_char(d.dte, 'DD-MM') || ' ' || d.dc || ': ' || d.created || '/' || d.dos || ' DOs created ('
         || nvl(round(d.created / nullif(d.dos, 0) * 100)::varchar, '-') || '%) for ' || d.stores || ' stores, '
         || trim(to_varchar(d.do_qty, '999,999,990')) || ' pcs'
         || iff(g.alloc is null, '', ' = ' || round(g.cre_q / nullif(g.alloc, 0) * 100) || '% of allocation '
              || trim(to_varchar(g.alloc, '999,999,990')) || ' (gap: ' || trim(to_varchar(g.g_stock, '999,990')) || ' no stock, '
              || trim(to_varchar(g.g_plan, '999,990')) || ' below min DO, ' || trim(to_varchar(g.g_sap, '999,990')) || ' SAP failed)')
         || ' | picked ' || trim(to_varchar(d.picked, '999,999,990')) || '/' || trim(to_varchar(d.to_q, '999,999,990')) || ' pcs of TO'
         || ' | PGI ' || d.pgi_done || ' done / ' || d.pgi_pend || ' pending' || iff(d.deleted > 0, ', ' || d.deleted || ' DO deleted', '')
         as ONE_LINER,
       d.refreshed as LAST_REFRESHED
  from d left join g on g.dte = d.dte and g.dc = d.dc and d.src = 'PORTAL';

create or replace view V2RETAIL.PULSE.V_WM_ZSTODO5_DO copy grants as
select d."POST_DATE"                                         as POST_DATE,
       to_char(d."POST_DATE", 'DD-MM-YYYY')                 as POST_DAY,
       to_char(d."POST_DATE", 'YYYY-MM (MON)')              as POST_MONTH,
       case when d."POST_DATE" = convert_timezone('Asia/Kolkata', current_timestamp())::date then 'TD'
            when d."POST_DATE" = convert_timezone('Asia/Kolkata', current_timestamp())::date - 1 then 'YD' else 'EARLIER' end as DAY_FLAG,
       d."POST_TIME" as POST_TIME, d."SOURCE" as SOURCE, d."DC" as DC, d."HUB" as HUB, d."STORE" as STORE,
       d."PORTAL_DO" as PORTAL_DO, d."DO_GROUP" as DO_GROUP, d."STATUS" as STATUS, d."CREATED" as CREATED,
       d."STO" as STO, d."SAP_DO" as SAP_DO, d."SAP_TO" as SAP_TO,
       to_char(d."DO_DATE", 'DD-MM-YYYY') as DO_DAY, nvl(d."DO_TIME", '') as DO_TIME,
       coalesce(d."PGI_STATUS", '') as PGI_STATUS, to_char(d."PGI_DATE", 'DD-MM-YYYY') as PGI_DAY,
       case when d."PGI_STATUS" in ('PGI PENDING', 'PARTLY PGI') then datediff(day, d."POST_DATE", convert_timezone('Asia/Kolkata', current_timestamp())::date) end as PGI_PENDING_DAYS,
       case when d."PGI_STATUS" not in ('PGI PENDING', 'PARTLY PGI') then ''
            when datediff(day, d."POST_DATE", convert_timezone('Asia/Kolkata', current_timestamp())::date) <= 1 then '0-1 DAY'
            when datediff(day, d."POST_DATE", convert_timezone('Asia/Kolkata', current_timestamp())::date) <= 3 then '2-3 DAYS'
            when datediff(day, d."POST_DATE", convert_timezone('Asia/Kolkata', current_timestamp())::date) <= 7 then '4-7 DAYS' else '>7 DAYS' end as PGI_AGEING,
       nvl(d."ISSUE_TYPE", '') as ISSUE_TYPE, nvl(d."ISSUE_BIN", '') as ISSUE_BIN,
       nvl(d."ISSUE_ARTICLE", '') as ISSUE_ARTICLE, nvl(d."ISSUE_PLANT", '') as ISSUE_PLANT,
       d."NEED_QTY" as NEED_QTY, d."AVAIL_QTY" as AVAIL_QTY,
       d."PLAN_QTY" as PLAN_QTY, d."PLAN_LINES" as PLAN_LINES, d."PLAN_BINS" as PLAN_BINS,
       d."SAP_DO_QTY" as SAP_DO_QTY, nvl(d."DELETED_QTY", 0) as DELETED_QTY,
       iff(d."CREATED" = 'Y', d."PLAN_QTY", 0) as CREATED_DO_QTY, iff(nvl(d."SAP_TO", '') <> '', d."PLAN_QTY", 0) as TO_CREATED_QTY,
       iff(nvl(d."STO", '') <> '', 1, 0) as STO_CREATED_CNT, iff(nvl(d."SAP_TO", '') <> '', 1, 0) as TO_CREATED_CNT,
       d."ORIG_DO_QTY" as ORIG_DO_QTY, nvl(d."SPLIT_QTY", 0) as SPLIT_QTY, nvl(d."SPLIT_DOS", '') as SPLIT_DOS,
       nvl(d."SPLIT_BY", '') as SPLIT_BY, nvl(d."PGI_QTY", 0) as PGI_QTY,   -- 13-11: VLSPS split deliveries at loading
       iff(d."CREATED" = 'Y', 1, 0) as DO_CREATED_CNT,
       iff(d."STATUS" like 'FAILED%', 1, 0) as DO_FAILED_CNT,
       iff(d."STATUS" like '%TO FAILED%', 1, 0) as DO_NO_TO_CNT,
       iff(d."PGI_STATUS" = 'PGI DONE', 1, 0) as PGI_DONE_CNT,
       iff(d."PGI_STATUS" in ('PGI PENDING', 'PARTLY PGI'), 1, 0) as PGI_PENDING_CNT, iff(d."PGI_STATUS" = 'PARTLY PGI', 1, 0) as PGI_PARTLY_CNT,
       iff(d."PGI_STATUS" in ('PGI PENDING', 'PARTLY PGI'), nvl(d."SAP_DO_QTY", 0) - nvl(d."PGI_QTY", 0), 0) as PGI_PENDING_QTY,
       iff(d."PGI_STATUS" = 'DO DELETED', 1, 0) as DO_DELETED_CNT,
       d."SAP_MESSAGE" as SAP_MESSAGE, d."POSTED_BY" as POSTED_BY, d."FILE" as PICKLIST_FILE, d."RUN_ID" as RUN_ID, d."BATCH" as BATCH,
       d."TO_QTY" as TO_QTY, d."PICKED_QTY" as PICKED_QTY, nvl(d."PICK_STATUS", '') as PICK_STATUS,
       round(d."PICKED_QTY" / nullif(d."TO_QTY", 0) * 100, 1) as PICK_PCT, nvl(d."PICKER", '') as PICKER,
       nvl(d."PICK_START", '') as PICK_START, nvl(d."PICK_END", '') as PICK_END,
       iff(d."PICK_STATUS" = 'NOT STARTED', 1, 0) as PICK_NOT_STARTED_CNT,
       iff(d."PICK_STATUS" = 'PARTLY PICKED', 1, 0) as PICK_PARTLY_CNT,
       iff(d."PICK_STATUS" = 'FULLY PICKED', 1, 0) as PICK_FULL_CNT,
       nvl(d."BINS_TOUCHED", 0) as BINS_TOUCHED, nvl(d."BINS_EMPTY_AFTER", 0) as BINS_EMPTY_AFTER,
       nvl(d."BINS_LEFT_LT5", 0) as BINS_LEFT_LT5, nvl(d."BINS_TO_LT5", 0) as BINS_TO_LT5,
       nvl(y.ONE_LINER, '') as ONE_LINER, d."LOADED_AT" as LAST_REFRESHED
  from (select x.* replace (coalesce(r.rd, x."POST_DATE") as "POST_DATE")   -- 13-11: date = allocation batch (run) date
            from V2RETAIL.GOLD.ZSTODO5_DO_DAILY x
            left join (select "RUN_ID" rid, max("RUN_DATE") rd from V2RETAIL.GOLD.ZSTODO5_GAP_LINES group by 1) r
              on r.rid = x."RUN_ID") d
  left join V2RETAIL.PULSE.V_WM_ZSTODO5_DAY y
    on y.POST_DATE = d."POST_DATE" and y.DC = d."DC" and y.SOURCE = d."SOURCE";


create or replace view V2RETAIL.PULSE.V_WM_ZSTODO5_TO_PICK copy grants as
select t."POST_DATE" as POST_DATE, to_char(t."POST_DATE", 'DD-MM-YYYY') as POST_DAY,
       to_char(t."POST_DATE", 'YYYY-MM (MON)') as POST_MONTH, t."SOURCE" as SOURCE, t."DC" as DC, t."HUB" as HUB,
       t."STORE" as STORE, t."PORTAL_DO" as PORTAL_DO, t."BATCH" as BATCH, t."STO" as STO, t."SAP_DO" as SAP_DO, t."SAP_TO" as SAP_TO,
       t."TO_ITEMS" as TO_ITEMS, t."STORAGE_TYPE" as STORAGE_TYPE, t."BIN" as BIN, t."ARTICLE" as ARTICLE,
       nvl(p.p_seg, '') as SEG, nvl(p.p_div, '') as "DIV", nvl(p.p_maj, '') as MAJ_CAT,
       t."TO_QTY" as TO_QTY, t."PICKED_QTY" as PICKED_QTY, t."DIFF_QTY" as DIFF_QTY, t."SHORT_QTY" as SHORT_QTY,
       t."PICK_STATUS" as PICK_STATUS, t."PICKER" as PICKER, t."HU" as HU, t."FIRST_SCAN" as FIRST_SCAN,
       t."LAST_SCAN" as LAST_SCAN, t."PGI_STATUS" as PGI_STATUS, 1 as LINE_CNT,
       iff(t."PICK_STATUS" = 'SHORT PICKED', 1, 0) as SHORT_LINE_CNT, iff(t."PICK_STATUS" = 'NOT PICKED', 1, 0) as NOT_PICKED_LINE_CNT,
       t."LOADED_AT" as LAST_REFRESHED
  from V2RETAIL.GOLD.ZSTODO5_TO_PICK t
  left join (select ltrim(MATNR, '0') m, any_value(SEG) p_seg, any_value("DIV") p_div, any_value(MAJ_CAT) p_maj
               from V2RETAIL.SILVER.V_DIM_PRODUCT_V2 group by 1) p on p.m = t."ARTICLE";

create or replace view V2RETAIL.PULSE.V_WM_ZSTODO5_BATCH_BIN copy grants comment = 'ZSTODO5 batch bin impact: per batch x bin, TO qty (SAP LTAP) vs bin stock at plan time, stock left after picking' as
select b."POST_DATE" as POST_DATE, to_char(b."POST_DATE", 'DD-MM-YYYY') as POST_DAY, b."BATCH" as BATCH, b."DC" as DC,
       b."HUB" as HUB, b."STORE" as STORE, b."OWNER_DO" as SAP_DO, b."STORAGE_TYPE" as STORAGE_TYPE, b."BIN" as BIN,
       b."ARTICLES" as ARTICLES, b."DOS" as DOS, b."ARTICLE_LIST" as ARTICLE_LIST, b."TO_QTY" as TO_QTY,
       b."STOCK_PICKED_ARTS" as STOCK_PICKED_ARTS, b."STOCK_OTHER_ARTS" as STOCK_OTHER_ARTS, b."STOCK_BEFORE" as STOCK_BEFORE,
       b."STOCK_AFTER" as STOCK_AFTER, b."BIN_RESULT" as BIN_RESULT, b."TO_SIZE" as TO_SIZE, b."LOADED_AT" as LAST_REFRESHED
  from V2RETAIL.GOLD.ZSTODO5_BATCH_BIN b;

grant select on view V2RETAIL.PULSE.V_WM_ZSTODO5_BATCH_BIN to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_WM_ZSTODO5_TO_PICK to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_WM_ZSTODO5_DO to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_WM_ZSTODO5_GAP to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_WM_ZSTODO5_DAY to role PULSE_SVC_ROLE;

create or replace view V2RETAIL.PULSE.V_WM_ZSTODO5_DO_ART copy grants comment = 'ZSTODO5 DO list article-wise (user 13-11: creation only, no PGI): portal DO x article, allocation qty (Excel upload) -> qty created as STO + DO (+ TO), with the reason qty for what was not created; allocation with no DO = rows with STATUS NO DO' as
with g as (   -- allocation uploaded through Excel, per run x store x article, with the portal gap split
  select "RUN_ID" run, "STORE" st, ltrim("ARTICLE", '0') art, sum("ALLOC_QTY") aq, sum("STO_QTY") sq,
         sum("GAP_NO_STOCK") ns, sum("GAP_NOT_PLANNED") np, sum("GAP_SAP_FAILED") sf, sum("GAP_NOT_SENT") nt,
         sum("CREATED_QTY") cq, max("RUN_DATE") rd, max("BATCH") b, max("DC") dc, max("HUB") hub, max("FILE") f,
         max("LOADED_AT") la
    from V2RETAIL.GOLD.ZSTODO5_GAP_LINES group by 1, 2, 3),
a as (        -- article on a portal DO; allocation + reasons go to the DO taking most of the article (split cases)
  select a."RUN_ID" run, a."PORTAL_DO" pdo, ltrim(a."ARTICLE", '0') art, a."ART_BINS" bins, a."ART_PLAN_QTY" plan,
         a."ART_DO_QTY" doq, a."LOADED_AT" la, d.STORE st, d.CREATED = 'Y' cre, d.SAP_TO <> '' has_to,
         sum(iff(d.CREATED = 'Y', a."ART_PLAN_QTY", 0)) over (partition by a."RUN_ID", d.STORE, ltrim(a."ARTICLE", '0')) cre_all,
         row_number() over (partition by a."RUN_ID", d.STORE, ltrim(a."ARTICLE", '0') order by a."ART_PLAN_QTY" desc, a."PORTAL_DO") rn
    from V2RETAIL.GOLD.ZSTODO5_DO_ART a
    join V2RETAIL.PULSE.V_WM_ZSTODO5_DO d on d.RUN_ID = a."RUN_ID" and d.PORTAL_DO = a."PORTAL_DO"
   where a."ART_PLAN_QTY" > 0),
x as (
  select a.run, a.pdo, a.st, a.art, a.bins, a.plan, a.doq, null::varchar nodo,
         iff(a.rn = 1, nvl(g.aq, 0), 0) aq, iff(a.rn = 1, nvl(g.ns, 0), 0) ns, iff(a.rn = 1, nvl(g.np, 0), 0) np,
         iff(a.rn = 1, nvl(g.sf, 0), 0) sf, iff(a.rn = 1, nvl(g.nt, 0), 0) nt,
         iff(a.cre, a.plan, 0) cre_q, iff(a.has_to, a.plan, 0) to_q,
         iff(a.rn = 1, nvl(g.aq, 0) - a.cre_all, 0) gapq,   -- 13-11: article split over 2 DOs -> whole gap on the allocation line
         a.la, null::date rd, null::varchar b, null::varchar dc, null::varchar hub, null::varchar f
    from a left join g on g.run = a.run and g.st = a.st and g.art = a.art
  union all
  select g.run, null, g.st, g.art, '', 0, null,
         case when g.sf > 0 then 'NO DO - SAP FAILED' when g.sq = 0 then 'NO DO - NO STOCK IN PICK BINS'
              when g.np > 0 then 'NO DO - BELOW MIN DO SIZE / PACK' when g.nt > 0 then 'NO DO - NOT SENT TO SAP'
              else 'NO DO - OTHER' end,
         g.aq, g.ns, g.np, g.sf, g.nt, 0, 0, g.aq, g.la, g.rd, g.b, g.dc, g.hub, g.f
    from g where not exists (select 1 from a where a.run = g.run and a.st = g.st and a.art = g.art))
select nvl(d.POST_DATE, x.rd) as POST_DATE, to_char(nvl(d.POST_DATE, x.rd), 'DD-MM-YYYY') as POST_DAY,
       to_char(nvl(d.POST_DATE, x.rd), 'YYYY-MM (MON)') as POST_MONTH,
       case when nvl(d.POST_DATE, x.rd) = convert_timezone('Asia/Kolkata', current_timestamp())::date then 'TD' when nvl(d.POST_DATE, x.rd) = convert_timezone('Asia/Kolkata', current_timestamp())::date - 1 then 'YD'
            else 'EARLIER' end as DAY_FLAG,
       nvl(d.BATCH, x.b) as BATCH, nvl(d.DC, x.dc) as DC, nvl(d.HUB, nvl(x.hub, '')) as HUB, x.st as STORE,
       x.pdo as PORTAL_DO, nvl(d.DO_GROUP, '') as DO_GROUP, nvl(d.STATUS, x.nodo) as STATUS,
       nvl(d.STO, '') as STO, nvl(d.SAP_DO, '') as SAP_DO, nvl(d.SAP_TO, '') as SAP_TO, d.DO_DAY as DO_DAY,
       nvl(d.DO_TIME, '') as DO_TIME, nvl(d.PGI_STATUS, '') as PGI_STATUS, d.PGI_DAY as PGI_DAY,
       x.art as ARTICLE, nvl(p.p_desc, '') as ARTICLE_DESC, nvl(p.p_gen, '') as GEN_ART, nvl(p.p_col, '') as COLOR,
       nvl(p.p_size, '') as SIZE, nvl(p.p_seg, '') as SEG, nvl(p.p_div, '') as DIV, nvl(p.p_sub, '') as SUB_DIV,
       nvl(p.p_maj, '') as MAJ_CAT, nvl(x.bins, '') as PICK_BINS,
       x.aq as ALLOC_QTY, x.plan as ART_PLAN_QTY, x.doq as ART_DO_QTY, nvl(x.doq, 0) - x.plan as ART_DIFF_QTY,
       0::float as ART_DELETED_QTY,
       x.cre_q as ART_CREATED_QTY, x.to_q as ART_TO_QTY,
       x.gapq as ALLOC_GAP_QTY,                 -- 13-11 user: allocation vs what was CREATED (no PGI / later SAP changes)
       x.ns as RSN_NO_STOCK, x.np as RSN_BELOW_MIN, x.sf as RSN_SAP_FAILED, x.nt as RSN_NOT_SENT,
       0::float as RSN_DO_DELETED, 0::float as RSN_DO_REDUCED,
       case when greatest(x.ns, x.np, x.sf, x.nt) = 0 then 'NO REDUCTION'
            -- 17-11: label from the DO's actual SAP failure (was hardcoded BIN SHORT for every failure)
            when x.sf >= greatest(x.ns, x.np, x.nt) then
                 case when d.CREATED = 'Y' then      -- failure was on the OTHER portal DO of this store x article
                           case when gl.cat ilike '%PROXY%' or gl.cat ilike '%NETWORK%' then 'SAP FAILED - NETWORK / PROXY DROP (NOT CREATED, RE-POST)'
                                when gl.cat ilike '%BIN%' then 'SAP FAILED - BIN SHORT (WHOLE DO)'
                                when gl.cat ilike '%PLANT%' then 'SAP FAILED - ARTICLE NOT EXTENDED TO PLANT'
                                when gl.cat ilike '%BLOCKED%' then 'SAP FAILED - ARTICLE BLOCKED FOR PROCUREMENT'
                                else 'SAP FAILED - OTHER SAP ERROR' end
                      when d.SAP_MESSAGE ilike '%Call to SAP failed%' or d.SAP_MESSAGE ilike '%524%'
                           then 'SAP FAILED - NETWORK / PROXY DROP (NOT CREATED, RE-POST)'
                      when d.ISSUE_TYPE = 'Bin short' then 'SAP FAILED - BIN SHORT (WHOLE DO)'
                      when d.ISSUE_TYPE = 'Not in plant' then 'SAP FAILED - ARTICLE NOT EXTENDED TO PLANT'
                      when d.SAP_MESSAGE ilike '%Blocked for proc%' or d.SAP_MESSAGE ilike '%external procurement%'
                           then 'SAP FAILED - ARTICLE BLOCKED FOR PROCUREMENT'
                      else 'SAP FAILED - OTHER SAP ERROR' end
            when x.ns >= greatest(x.np, x.nt) then 'NO STOCK IN PICK BINS'
            when x.np >= x.nt then 'BELOW MIN DO SIZE / PACK'
            else 'NOT SENT TO SAP' end as REDUCTION_REASON,
       case when x.nodo is not null then x.nodo
            when d.CREATED <> 'Y' then 'DO NOT CREATED (SAP FAILED)'
            when nvl(d.SAP_TO, '') = '' then 'STO + DO CREATED - TO FAILED'
            else 'STO + DO + TO CREATED' end as ART_STATUS,
       nvl(d.POSTED_BY, '') as POSTED_BY, nvl(d.PICKLIST_FILE, x.f) as PICKLIST_FILE, x.run as RUN_ID, x.la as LAST_REFRESHED
  from x
  left join V2RETAIL.PULSE.V_WM_ZSTODO5_DO d on d.RUN_ID = x.run and d.PORTAL_DO = x.pdo
  left join (select "RUN_ID" run, "STORE" st, ltrim("ARTICLE", '0') art, max(nullif("SAP_FAIL_CATEGORY", '')) cat
               from V2RETAIL.GOLD.ZSTODO5_GAP_LINES where "GAP_SAP_FAILED" > 0 group by 1, 2, 3) gl
    on gl.run = x.run and gl.st = x.st and gl.art = ltrim(x.art, '0')
  left join (select ltrim(MATNR, '0') m, any_value(ARTICLE_DESC) p_desc, any_value(GEN_ART_NUMBER)::varchar p_gen,
                    any_value(COLOR)::varchar p_col, any_value(SIZE_1)::varchar p_size, any_value(SEG) p_seg, any_value("DIV") p_div,
                    any_value(SUB_DIV) p_sub, any_value(MAJ_CAT) p_maj
               from V2RETAIL.SILVER.V_DIM_PRODUCT_V2 group by 1) p on p.m = x.art;

create or replace view V2RETAIL.PULSE.V_WM_ZSTODO5_DO_BI_LIVE copy grants comment = 'ZSTODO5 DO dashboard dataset (13-11: creation only): ROW_TYPE DO (one row per portal DO + one NO DO row per run x store x status for allocation that reached no DO) and ROW_TYPE ARTICLE (V_WM_ZSTODO5_DO_ART); every page filters one ROW_TYPE' as
with art as (select * from V2RETAIL.PULSE.V_WM_ZSTODO5_DO_ART),
da as (select RUN_ID, PORTAL_DO, sum(ALLOC_QTY) aq, sum(RSN_NO_STOCK) ns, sum(RSN_BELOW_MIN) np, sum(RSN_SAP_FAILED) sf,
              sum(RSN_NOT_SENT) nt
         from art where PORTAL_DO is not null group by 1, 2),
nd as (select RUN_ID, STORE, STATUS st, any_value(POST_DATE) pd, any_value(BATCH) b, any_value(DC) dc, any_value(HUB) hub,
              any_value(PICKLIST_FILE) f, max(LAST_REFRESHED) la, sum(ALLOC_QTY) aq, sum(RSN_NO_STOCK) ns,
              sum(RSN_BELOW_MIN) np, sum(RSN_SAP_FAILED) sf, sum(RSN_NOT_SENT) nt
         from art where PORTAL_DO is null group by 1, 2, 3)
select 'DO' as ROW_TYPE, d.*, nvl(da.aq, 0) as ALLOC_QTY, nvl(da.aq, 0) - d.CREATED_DO_QTY as ALLOC_GAP_QTY,
       nvl(da.ns, 0) as RSN_NO_STOCK, nvl(da.np, 0) as RSN_BELOW_MIN, nvl(da.sf, 0) as RSN_SAP_FAILED,
       nvl(da.nt, 0) as RSN_NOT_SENT, 0::float as RSN_DO_DELETED, 0::float as RSN_DO_REDUCED, null::varchar as REDUCTION_REASON,
       null::varchar as ARTICLE, null::varchar as ARTICLE_DESC, null::varchar as GEN_ART, null::varchar as COLOR,
       null::varchar as SIZE, null::varchar as SEG, null::varchar as DIV, null::varchar as SUB_DIV, null::varchar as MAJ_CAT,
       null::varchar as PICK_BINS, null::float as ART_PLAN_QTY, null::float as ART_DO_QTY, null::float as ART_DIFF_QTY,
       null::float as ART_DELETED_QTY, null::float as ART_CREATED_QTY, null::float as ART_TO_QTY, null::varchar as ART_STATUS
  from V2RETAIL.PULSE.V_WM_ZSTODO5_DO d
  left join da on da.RUN_ID = d.RUN_ID and da.PORTAL_DO = d.PORTAL_DO
union all
select 'DO', d.* replace (nd.pd as POST_DATE, to_char(nd.pd, 'DD-MM-YYYY') as POST_DAY, to_char(nd.pd, 'YYYY-MM (MON)') as POST_MONTH,
                          case when nd.pd = convert_timezone('Asia/Kolkata', current_timestamp())::date then 'TD' when nd.pd = convert_timezone('Asia/Kolkata', current_timestamp())::date - 1 then 'YD' else 'EARLIER' end as DAY_FLAG,
                          'PORTAL' as SOURCE, nd.dc as DC, nvl(nd.hub, '') as HUB, nd.STORE as STORE, nd.st as STATUS,
                          'NO DO' as CREATED, '' as STO, '' as SAP_DO, '' as SAP_TO, '' as DO_TIME, '' as PGI_STATUS, '' as PGI_AGEING,
                          '' as ISSUE_TYPE, '' as ISSUE_BIN, '' as ISSUE_ARTICLE, '' as ISSUE_PLANT, '' as PICK_STATUS, '' as PICKER,
                          '' as PICK_START, '' as PICK_END, '' as ONE_LINER, 0 as CREATED_DO_QTY, 0 as TO_CREATED_QTY,
                          0 as STO_CREATED_CNT, 0 as TO_CREATED_CNT,
                          nd.f as PICKLIST_FILE, nd.RUN_ID as RUN_ID, nd.b as BATCH, nd.la as LAST_REFRESHED),
       nd.aq, nd.aq, nd.ns, nd.np, nd.sf, nd.nt, 0, 0, null,
       null, null, null, null, null, null, null, null, null, null, null, null, null, null, null, null, null
  from nd left join V2RETAIL.PULSE.V_WM_ZSTODO5_DO d on 1 = 0
union all
select 'ARTICLE', d.* replace (art.POST_DATE as POST_DATE, art.POST_DAY as POST_DAY, art.POST_MONTH as POST_MONTH,
                               art.DAY_FLAG as DAY_FLAG, art.DC as DC, art.HUB as HUB, art.STORE as STORE, art.STATUS as STATUS,
                               nvl(d.CREATED, 'NO DO') as CREATED, art.BATCH as BATCH, art.RUN_ID as RUN_ID,
                               art.LAST_REFRESHED as LAST_REFRESHED),
       art.ALLOC_QTY, art.ALLOC_GAP_QTY, art.RSN_NO_STOCK, art.RSN_BELOW_MIN, art.RSN_SAP_FAILED, art.RSN_NOT_SENT,
       art.RSN_DO_DELETED, art.RSN_DO_REDUCED, art.REDUCTION_REASON, art.ARTICLE, art.ARTICLE_DESC, art.GEN_ART, art.COLOR,
       art.SIZE, art.SEG, art.DIV, art.SUB_DIV, art.MAJ_CAT, art.PICK_BINS, art.ART_PLAN_QTY, art.ART_DO_QTY, art.ART_DIFF_QTY,
       art.ART_DELETED_QTY, art.ART_CREATED_QTY, art.ART_TO_QTY, art.ART_STATUS
  from art left join V2RETAIL.PULSE.V_WM_ZSTODO5_DO d on d.RUN_ID = art.RUN_ID and d.PORTAL_DO = art.PORTAL_DO;

grant select on view V2RETAIL.PULSE.V_WM_ZSTODO5_DO_ART to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_WM_ZSTODO5_DO_BI to role PULSE_SVC_ROLE;

-- 12-11: dashboard reads a table materialised by the loader after every refresh (live view = 5-30 s per visual)
create table if not exists V2RETAIL.GOLD.ZSTODO5_DO_BI as select * from V2RETAIL.PULSE.V_WM_ZSTODO5_DO_BI_LIVE;

create or replace view V2RETAIL.PULSE.V_WM_ZSTODO5_DO_BI copy grants comment = 'ZSTODO5 DO dashboard dataset (materialised GOLD.ZSTODO5_DO_BI from V_WM_ZSTODO5_DO_BI_LIVE by load_stodo_report.py)' as
select * replace (case when POST_DATE = convert_timezone('Asia/Kolkata', current_timestamp())::date then 'TD'
                       when POST_DATE = convert_timezone('Asia/Kolkata', current_timestamp())::date - 1 then 'YD'
                       else 'EARLIER' end as DAY_FLAG),
       -- 14-11 user: portal DO qty vs SAP DO qty (live LIPS of the portal DO + its split deliveries)
       iff(ROW_TYPE = 'DO' and PORTAL_DO is not null, nvl(PLAN_QTY, 0) - nvl(SAP_DO_QTY, 0), null) as PORTAL_SAP_DIFF,
       iff(ROW_TYPE = 'ARTICLE', nvl(ART_PLAN_QTY, 0) - nvl(ART_DO_QTY, 0), null) as ART_PORTAL_SAP_DIFF,
       case when PORTAL_DO is null then 'NO PORTAL DO'
            when CREATED = 'N' then 'SAP DO NOT CREATED (FAILED)'
            when PGI_STATUS = 'DO DELETED' then 'SAP DO DELETED'
            when nvl(iff(ROW_TYPE = 'ARTICLE', ART_PLAN_QTY, PLAN_QTY), 0) = nvl(iff(ROW_TYPE = 'ARTICLE', ART_DO_QTY, SAP_DO_QTY), 0) then 'MATCH'
            when nvl(iff(ROW_TYPE = 'ARTICLE', ART_PLAN_QTY, PLAN_QTY), 0) > nvl(iff(ROW_TYPE = 'ARTICLE', ART_DO_QTY, SAP_DO_QTY), 0) then 'SAP DO LESS'
            else 'SAP DO MORE' end as PORTAL_SAP_STATUS,
       -- 08-12 user: full tracker Uploaded Excel -> Portal DO -> SAP DO (live)
       nvl(ALLOC_QTY, 0) - nvl(iff(ROW_TYPE = 'ARTICLE', ART_PLAN_QTY, PLAN_QTY), 0) as TRK_XL_PORTAL_DIFF,
       nvl(iff(ROW_TYPE = 'ARTICLE', ART_PLAN_QTY, PLAN_QTY), 0) - nvl(iff(ROW_TYPE = 'ARTICLE', ART_DO_QTY, SAP_DO_QTY), 0) as TRK_PORTAL_SAP_DIFF,
       nvl(ALLOC_QTY, 0) - nvl(iff(ROW_TYPE = 'ARTICLE', ART_DO_QTY, SAP_DO_QTY), 0) as TRK_XL_SAP_DIFF,
       iff(PORTAL_DO is not null and CREATED = 'N', nvl(iff(ROW_TYPE = 'ARTICLE', ART_PLAN_QTY, PLAN_QTY), 0), 0) as TRK_SAP_FAILED_QTY,
       iff(PORTAL_DO is not null and CREATED <> 'N' and PGI_STATUS = 'DO DELETED', nvl(iff(ROW_TYPE = 'ARTICLE', ART_PLAN_QTY, PLAN_QTY), 0), 0) as TRK_SAP_DELETED_QTY,
       iff(PORTAL_DO is not null and CREATED <> 'N' and nvl(PGI_STATUS, '') <> 'DO DELETED',
           nvl(iff(ROW_TYPE = 'ARTICLE', ART_PLAN_QTY, PLAN_QTY), 0) - nvl(iff(ROW_TYPE = 'ARTICLE', ART_DO_QTY, SAP_DO_QTY), 0), 0) as TRK_SAP_LESS_QTY,
       case when PORTAL_DO is null then '1. EXCEL ONLY - NO PORTAL DO'
            when CREATED = 'N' then '3. PORTAL DO - SAP DO FAILED'
            when PGI_STATUS = 'DO DELETED' then '4. SAP DO DELETED'
            when nvl(iff(ROW_TYPE = 'ARTICLE', ART_PLAN_QTY, PLAN_QTY), 0) <> nvl(iff(ROW_TYPE = 'ARTICLE', ART_DO_QTY, SAP_DO_QTY), 0) then '5. SAP DO QTY DIFFERS FROM PORTAL DO'
            when sum(nvl(ALLOC_QTY, 0)) over (partition by ROW_TYPE, BATCH, STORE, iff(ROW_TYPE = 'ARTICLE', ARTICLE, null))
               > sum(nvl(iff(ROW_TYPE = 'ARTICLE', ART_PLAN_QTY, PLAN_QTY), 0)) over (partition by ROW_TYPE, BATCH, STORE, iff(ROW_TYPE = 'ARTICLE', ARTICLE, null))
                 then '2. PORTAL DO LESS THAN EXCEL (SAP = PORTAL)'
            else '6. FULLY CONVERTED (EXCEL = PORTAL = SAP)' end as TRK_STAGE
  from V2RETAIL.GOLD.ZSTODO5_DO_BI;

grant select on view V2RETAIL.PULSE.V_WM_ZSTODO5_DO_BI to role PULSE_SVC_ROLE;
