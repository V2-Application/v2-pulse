-- B&M Head Cockpit: category -> division scope (APP + GM; SCRAP, SSNL and MA out: no buying, no sale). 9 MJs sit under two divisions in ZMC_MASTER: max() picks one.
create or replace view V2RETAIL.PULSE.V_BM_CKPT_SCOPE as
select maj_cat mc, max(seg) seg, max(division) dv from V2RETAIL.GOLD.ZMC_MASTER
where seg in ('APP', 'GM') and division not in ('SCRAP', 'SSNL', 'MA') and nullif(trim(maj_cat), '') is not null group by 1;

CREATE OR REPLACE PROCEDURE V2RETAIL.PULSE.SP_BM_CKPT_BUILD()
RETURNS VARCHAR
LANGUAGE SQL
COMMENT = 'B&M Head Cockpit (V2Pulse /bm/cockpit): rebuilds today (IST) in PULSE.BM_CKPT_FACT - 12 KPIs at company / division / major category / item level, RAG from PULSE.BM_CKPT_KPI.'
EXECUTE AS OWNER
AS
$$
declare
  asof date default convert_timezone('Asia/Kolkata', current_timestamp())::date;
  smax date;
  ms date;
  sdt date;
  adt date;
  ok int default 0;
  bad int default 0;
  e varchar;
begin
  smax := (select max(dt) from V2RETAIL.GOLD.MART_SALE_STORE_MAJCAT_DAILY where dt < :asof);
  ms := date_trunc('month', :smax);
  sdt := (select max(stock_date) from V2RETAIL.PULSE.V_CEO_DW_STOCK where stock_date <= :asof);
  adt := (select max(closing_date) from V2RETAIL.GOLD.INV_SLOC_AGEING where closing_date <= :asof);

  -- temp tables first: DDL would commit the open transaction, so they are built before it starts
  delete from V2RETAIL.PULSE.BM_CKPT_RUN where AS_OF = :asof;
  begin
    create or replace temporary table BM_TMP_AGE as
    select sc.dv, sc.mc, coalesce(p.gen_art_number_txt, a.article) ga, max(p.gen_art_desc) gd,
           sum(a.cl_stk_val) v, sum(iff(a.age_days > 180, a.cl_stk_val, 0)) av, sum(iff(a.age_days > 180, a.cl_stk_qty, 0)) aq,
           max(a.age_days) mx, count(distinct iff(a.age_days > 180, a.werks, null)) pl
    from V2RETAIL.GOLD.INV_SLOC_AGEING a
    join V2RETAIL.GOLD.DIM_PRODUCT_V2 p on p.matnr = a.article
    join V2RETAIL.PULSE.V_BM_CKPT_SCOPE sc on sc.mc = p.maj_cat
    where a.closing_date = :adt and a.aging_slab <> 'UNKNOWN'
    group by 1, 2, 3;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'bm_tmp_age', 'FAILED', :e);
  end;
  begin
    create or replace temporary table BM_TMP_CART as
    with c as (select distinct to_varchar(article_cd::number) a from V2RETAIL.BRONZE.BUDGET_C_ART_DATA where article_cd is not null)
    select sc.dv, sc.mc, coalesce(p.gen_art_number_txt, s.matnr) ga, max(p.gen_art_desc) gd, (c.a is not null) is_c,
           sum(s.stk_val) v, sum(s.stk_qty) q, count(distinct iff(s.stk_qty > 0, s.st_cd, null)) locs
    from V2RETAIL.PULSE.V_CEO_DW_STOCK s
    join V2RETAIL.PULSE.V_BM_CKPT_SCOPE sc on sc.mc = s.maj_cat
    left join c on c.a = s.matnr
    left join V2RETAIL.GOLD.DIM_PRODUCT_V2 p on p.matnr = s.matnr
    where s.stock_date = :sdt
    group by 1, 2, 3, 5;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'bm_tmp_cart', 'FAILED', :e);
  end;
  begin
    create or replace temporary table BM_TMP_PO as
    select r.po, r.division dv, max(r.maj_cat) mc, max(r.vend_nm) vnd, max(r.vend_cd) vcd,
           sum(r.pend_val) pv, sum(nvl(r.red_v, 0)) rv, sum(nvl(r.extra_v, 0)) xv,
           max(r.priority) pri, max(iff(r.red_v > 0, r.rag_reason, null)) reason, max(iff(r.red_v > 0, r.action, null)) act,
           max(iff(r.red_v > 0, r.action_owner, null)) own, max(r.days_past_exf) dpe, min(r.ex_fac_dt) exf, max(r.crnt_stat) stat,
           max(r.design) dz, min(r.dz_first_doc) dz1, max(r.doc_dt) docdt, max(r.as_of) d
    from V2RETAIL.PULSE.V_BI_PO_PND_RAG r
    where r.division in (select dv from V2RETAIL.PULSE.V_BM_CKPT_SCOPE)
    group by r.po, r.division;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'bm_tmp_po', 'FAILED', :e);
  end;
  begin
    create or replace temporary table BM_TMP_TNA as
    select to_varchar(g.po_number) po, max(g.division) dv, max(g.major_category) mc, max(g.vendor_name) vnd,
           listagg(distinct g.gap_name, '; ') gaps, count(distinct g.gap_code) ng, max(g.gap_days) gd, max(g.pend_value) pv,
           max(g.routing_stage) stage, max(g.ta_name) ta, max(g.snapshot_date) d
    from V2RETAIL.PULSE.V_TNA_GAP_PO g
    where g.snapshot_date = (select max(snapshot_date) from V2RETAIL.PULSE.V_TNA_GAP_PO)
      and g.division in (select dv from V2RETAIL.PULSE.V_BM_CKPT_SCOPE)
    group by 1;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'bm_tmp_tna', 'FAILED', :e);
  end;
  begin
    create or replace temporary table BM_TMP_VND as
    select l.division dv, l.maj_cat mc, l.vendor v, max(l.vendor_name) vn, max(l.vendor_city) vc, max(l.vendor_grade) vg,
           sum(nvl(l.otd_f, 0)) otd, sum(l.due_f) due, sum(nvl(l.otd_orig_f, 0)) otdo, sum(iff(nvl(l.otd_f, 0) = 0, nvl(l.pend_po_val, 0), 0)) late_v, max(l.as_of) d
    from V2RETAIL.SILVER.VND_PERF_PO_LINE l
    where l.po_delivery_date between dateadd(day, -90, :asof) and dateadd(day, -1, :asof) and l.due_f > 0
      and l.division in (select dv from V2RETAIL.PULSE.V_BM_CKPT_SCOPE)
    group by 1, 2, 3;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'bm_tmp_vnd', 'FAILED', :e);
  end;

  -- one transaction: the page keeps the previous figures until the rebuild commits
  begin transaction;
  delete from V2RETAIL.PULSE.BM_CKPT_FACT where AS_OF = :asof;

  -- 1. SALE_ACH / GM_PCT by major category, month to date up to the sale mart's last day
  begin
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, TGT, X1, X2, DATA_DT)
    with sc as (select * from V2RETAIL.PULSE.V_BM_CKPT_SCOPE),
    bd as (select ST_CD st, DT dt, sum(BGT) bgt from V2RETAIL.PULSE.CEO_CKPT_BGT_DAY where DT between :ms and :smax group by 1, 2),
    s as (select m.major_category mc, sum(m.sale_val_net_ret) sale, sum(m.gm_net_ret) gm, sum(iff(bd.bgt > 0, m.sale_val_net_ret, 0)) sale_b
          from V2RETAIL.GOLD.MART_SALE_STORE_MAJCAT_DAILY m
          left join bd on bd.st = upper(trim(m.store_code)) and bd.dt = m.dt
          where m.dt between :ms and :smax group by 1),
    own as (select distinct ST_CD from V2RETAIL.PULSE.CEO_CKPT_MC_SHARE where MONTH = :ms and ST_CD <> '*'),
    b2 as (select bd.st, bd.bgt, iff(own.ST_CD is null, '*', bd.st) k from bd left join own on own.ST_CD = bd.st where bd.bgt <> 0),
    bm as (select sh.MAJ_CAT mc, sum(b2.bgt * sh.SHARE) bgt from b2
           join V2RETAIL.PULSE.CEO_CKPT_MC_SHARE sh on sh.MONTH = :ms and sh.ST_CD = b2.k group by 1),
    x as (select sc.mc, sc.dv, nvl(s.sale, 0) sale, nvl(s.gm, 0) gm, nvl(s.sale_b, 0) sale_b, nvl(bm.bgt, 0) bgt
          from sc left join s on s.mc = sc.mc left join bm on bm.mc = sc.mc)
    select :asof, 'SALE_ACH', 'MJ', mc, mc, dv, mc, sale_b, bgt, sale, sale - sale_b, :smax from x where bgt > 0
    union all
    select :asof, 'GM_PCT', 'MJ', mc, mc, dv, mc, gm, sale, null, null, :smax from x where sale > 0;
    ok := ok + 1;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'sale', 'FAILED', :e);
  end;

  -- 2. SELL_THRU / COVER_DAYS by major category: closing stock (stores + RDCs) against the last 30 days' sale qty
  begin
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, TGT, VAL, X1, X2, DATA_DT)
    with sc as (select * from V2RETAIL.PULSE.V_BM_CKPT_SCOPE),
    -- sell-through counts only positive stock rows (negative book stock, e.g. RDC SLoc 0044, would shrink it);
    -- cover is by value: stock value / average daily cost of goods sold (COGS) of the last 30 days
    st as (select s.maj_cat mc, sum(iff(s.stk_qty > 0, s.stk_qty, 0)) q, sum(s.stk_val) v from V2RETAIL.PULSE.V_CEO_DW_STOCK s
           where s.stock_date = :sdt group by 1),
    sl as (select major_category mc, sum(sale_qty) q, sum(cogs) c from V2RETAIL.GOLD.MART_SALE_STORE_MAJCAT_DAILY
           where dt between dateadd(day, -29, :smax) and :smax group by 1),
    x as (select sc.mc, sc.dv, nvl(st.q, 0) sq, greatest(nvl(st.v, 0), 0) sv, greatest(nvl(sl.q, 0), 0) lq, greatest(nvl(sl.c, 0), 0) lc
          from sc left join st on st.mc = sc.mc left join sl on sl.mc = sc.mc)
    select :asof, 'SELL_THRU', 'MJ', mc, mc, dv, mc, lq, lq + sq, null, sq, null, :sdt from x where lq + sq > 0
    union all
    -- stock with no sale in 30 days: cover shown as 999 days (Red). X1 stock qty, X2 30-day COGS
    select :asof, 'COVER_DAYS', 'MJ', mc, mc, dv, mc, sv, lc / 30, iff(lc = 0, 999, null), sq, lc, :sdt from x where sv > 0;
    ok := ok + 1;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'stock_cover', 'FAILED', :e);
  end;

  -- 3. AGED_180: stock value with last GR > 180 days (all plants, UNKNOWN slab out). Items = generic article, top 100 per category.
  begin
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, TGT, X1, DATA_DT)
    select :asof, 'AGED_180', 'MJ', mc, mc, dv, mc, sum(av), sum(v), sum(aq), :adt from BM_TMP_AGE group by dv, mc having sum(v) > 0;
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, TGT, VAL, RAG, N, X1, X2, DATA_DT)
    select :asof, 'AGED_180', 'ITEM', ga, gd, dv, mc, av, v, av / nullif(v, 0) * 100, iff(av / nullif(v, 0) > 0.5, 'R', 'A'), pl, aq, mx, :adt
    from BM_TMP_AGE where av > 0
    qualify row_number() over (partition by mc order by av desc) <= 100;
    ok := ok + 1;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'aged', 'FAILED', :e);
  end;

  -- 4. C_ART: stock value of C-list articles (BUDGET_C_ART_DATA holds variant numbers as DOUBLE). Items = generic article, top 100 per category.
  begin
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, TGT, X1, DATA_DT)
    select :asof, 'C_ART', 'MJ', mc, mc, dv, mc, sum(iff(is_c, v, 0)), sum(v), sum(iff(is_c, q, 0)), :sdt
    from BM_TMP_CART group by dv, mc having sum(v) > 0;
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, RAG, N, X1, DATA_DT)
    select :asof, 'C_ART', 'ITEM', ga, gd, dv, mc, v, 'R', locs, q, :sdt from BM_TMP_CART where is_c and v > 0
    qualify row_number() over (partition by mc order by v desc) <= 100;
    ok := ok + 1;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'c_article', 'FAILED', :e);
  end;

  -- 5. OTB_UTIL: (GRC + PO + WIP) / budget, pcs, this month; X1 / X2 = next month committed / budget, X3 = OTB left this month
  begin
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, TGT, X1, X2, X3, DATA_DT, RAG, T1)
    with o as (select o.maj_cat mc, o.div dv, o.month_start m, sum(nvl(o.grc, 0) + nvl(o.po, 0) + nvl(o.wip, 0)) c, sum(nvl(o.budget, 0)) b,
                      sum(nvl(o.otb_adj, 0)) otb
               from V2RETAIL.GOLD.PRPO_OTB o
               where o.div in (select dv from V2RETAIL.PULSE.V_BM_CKPT_SCOPE)
                 and o.month_start in (date_trunc('month', :asof), dateadd(month, 1, date_trunc('month', :asof)))
               group by 1, 2, 3)
    select :asof, 'OTB_UTIL', 'MJ', mc, mc, dv, mc,
           sum(iff(m = date_trunc('month', :asof), c, 0)), sum(iff(m = date_trunc('month', :asof), b, 0)),
           sum(iff(m > date_trunc('month', :asof), c, 0)), sum(iff(m > date_trunc('month', :asof), b, 0)),
           sum(iff(m = date_trunc('month', :asof), otb, 0)), :asof,
           iff(sum(iff(m = date_trunc('month', :asof), b, 0)) = 0, 'R', null), iff(sum(iff(m = date_trunc('month', :asof), b, 0)) = 0, 'No budget', null)
    from o group by mc, dv
    having sum(iff(m = date_trunc('month', :asof), b, 0)) > 0 or sum(iff(m = date_trunc('month', :asof), c, 0)) > 0;
    ok := ok + 1;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'otb', 'FAILED', :e);
  end;

  -- 6. PR_GRC_PACE: capped GRC (MJ-MIN) / PR x share of month gone, current month (month_idx 0); X1 PR, X2 GRC
  begin
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, TGT, X1, X2, T1, DATA_DT)
    select :asof, 'PR_GRC_PACE', 'MJ', r.maj_cat, r.maj_cat, r.division, r.maj_cat,
           sum(r.cur_mj_min), sum(r.pace_target), sum(r.cur_pr), sum(r.cur_grc), max(r.rag_reason), max(r.as_of)
    from V2RETAIL.PULSE.V_BI_PRGRC_RAG r
    where r.month_idx = 0 and r.division in (select dv from V2RETAIL.PULSE.V_BM_CKPT_SCOPE)
    group by r.maj_cat, r.division having sum(r.cur_pr) > 0;
    ok := ok + 1;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'pr_grc', 'FAILED', :e);
  end;

  -- 7. PO_RED / DUP_PO / TNA_GAP from the PO-pending RAG view (line level) and the T&A gap snapshot.
  --    EXTRA_PO / RED_PO hold the PO number on flagged lines, so they are counted distinct.
  begin
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, TGT, N, DATA_DT)
    select :asof, 'PO_RED', 'MJ', mc, mc, dv, mc, sum(rv), sum(pv), count_if(rv > 0), max(d) from BM_TMP_PO group by dv, mc having sum(pv) > 0
    union all
    select :asof, 'DUP_PO', 'MJ', mc, mc, dv, mc, sum(xv), sum(pv), count_if(xv > 0), max(d) from BM_TMP_PO group by dv, mc having sum(pv) > 0;
    -- items: Red POs (X1 days past ex-factory, X2 pending value; T1 priority, T2 reason, T3 suggested action · owner)
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, TGT, VAL, RAG, X1, X2, T1, T2, T3, DATA_DT)
    select :asof, 'PO_RED', 'ITEM', po, vnd, dv, mc, rv, pv, rv / nullif(pv, 0) * 100, 'R', dpe, pv, pri, reason,
           act || iff(own is null, '', ' · ' || own), d
    from BM_TMP_PO where rv > 0 qualify row_number() over (partition by mc order by rv desc) <= 300;
    -- items: re-ordered POs (cancel candidates); T1 design, T2 first ordered on, T3 PO date
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, TGT, RAG, X2, T1, T2, T3, DATA_DT)
    select :asof, 'DUP_PO', 'ITEM', po, vnd, dv, mc, xv, pv, 'R', pv, dz, to_varchar(dz1), to_varchar(docdt), d
    from BM_TMP_PO where xv > 0 qualify row_number() over (partition by mc order by xv desc) <= 300;
    ok := ok + 1;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'po_pending', 'FAILED', :e);
  end;

  begin
    -- open POs per category (denominator) from the PO-pending table built in section 7
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, TGT, N, X1, DATA_DT)
    with o as (select dv, mc, count(*) n from BM_TMP_PO where pv > 0 group by 1, 2),
    g as (select dv, mc, count(*) n, sum(pv) v, max(d) d from BM_TMP_TNA group by 1, 2)
    select :asof, 'TNA_GAP', 'MJ', coalesce(o.mc, g.mc), coalesce(o.mc, g.mc), coalesce(o.dv, g.dv), coalesce(o.mc, g.mc),
           nvl(g.n, 0), greatest(nvl(o.n, 0), nvl(g.n, 0)), nvl(g.n, 0), nvl(g.v, 0), (select max(d) from BM_TMP_TNA)
    from o full join g on g.dv = o.dv and g.mc = o.mc;
    -- items: one row per PO (X1 worst gap days, X2 pending value; T1 gaps, T2 routing stage, T3 T&A owner). Red if > 7 days in the gap.
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, RAG, N, X1, X2, T1, T2, T3, DATA_DT)
    select :asof, 'TNA_GAP', 'ITEM', po, vnd, dv, mc, pv, iff(gd > 7, 'R', 'A'), ng, gd, pv, gaps, stage, ta, d
    from BM_TMP_TNA qualify row_number() over (partition by mc order by gd desc nulls last, pv desc) <= 300;
    ok := ok + 1;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'tna_gap', 'FAILED', :e);
  end;

  -- 8. VND_OTD: PO lines due in the last 90 days; X1 = on time against the original date. Items = vendor within the category.
  begin
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, TGT, N, X1, X2, DATA_DT)
    select :asof, 'VND_OTD', 'MJ', mc, mc, dv, mc, sum(otd), sum(due), count(*), sum(otdo), sum(late_v), max(d) from BM_TMP_VND group by dv, mc;
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, TGT, X1, X2, T1, T2, DATA_DT)
    select :asof, 'VND_OTD', 'ITEM', v, vn, dv, mc, otd, due, otdo, late_v, vc, vg, d from BM_TMP_VND
    qualify row_number() over (partition by mc order by due - otd desc) <= 200;
    ok := ok + 1;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'vendor_otd', 'FAILED', :e);
  end;

  -- 8b. STK_VS_PR: MSA (V02 before allocation, DH24 + DW01, latest ARS session) + store stock (non-DC plants, positive rows)
  --     + this month's PR still to arrive, against this month's daily sale rate. X1 MSA, X2 store stock, X3 month PR, X4 PR pending,
  --     X5 sale qty MTD, X6 sale value MTD (pcs, Rs); TGT = sale qty per day MTD. PR / GRC in V_BI_PRGRC_RAG are thousand pcs.
  begin
    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, MJ, ACT, TGT, VAL, X1, X2, X3, X4, X5, X6, T1, DATA_DT)
    with sc as (select * from V2RETAIL.PULSE.V_BM_CKPT_SCOPE),
    ses as (select max(session_id) s from V2RETAIL.BRONZE.ALC_ARS_MSA_OP_CL where level = 'MAJ_CAT'),
    msa as (select maj_cat mc, sum(nvl(v02_before_alc, 0)) q from V2RETAIL.BRONZE.ALC_ARS_MSA_OP_CL
            where level = 'MAJ_CAT' and session_id = (select s from ses) group by 1),
    stq as (select maj_cat mc, sum(iff(stk_qty > 0, stk_qty, 0)) q from V2RETAIL.PULSE.V_CEO_DW_STOCK
            where stock_date = :sdt and st_cd not like 'D%' group by 1),
    pr as (select maj_cat mc, sum(cur_pr) * 1000 pr, greatest(sum(cur_pr) - sum(cur_grc), 0) * 1000 pend
           from V2RETAIL.PULSE.V_BI_PRGRC_RAG where month_idx = 0 group by 1),
    sl as (select major_category mc, sum(sale_qty) q, sum(sale_val_net_ret) v from V2RETAIL.GOLD.MART_SALE_STORE_MAJCAT_DAILY
           where dt between :ms and :smax group by 1),
    x as (select sc.mc, sc.dv, nvl(msa.q, 0) msa, nvl(stq.q, 0) st, nvl(pr.pr, 0) pr, nvl(pr.pend, 0) pend,
                 greatest(nvl(sl.q, 0), 0) sq, nvl(sl.v, 0) sv
          from sc left join msa on msa.mc = sc.mc left join stq on stq.mc = sc.mc left join pr on pr.mc = sc.mc left join sl on sl.mc = sc.mc)
    select :asof, 'STK_VS_PR', 'MJ', mc, mc, dv, mc, msa + st + pend, sq / day(:smax),
           iff(sq = 0, 999, null), msa, st, pr, pend, sq, sv,
           case when pend > 0 and (msa + st) / nullif(sq / day(:smax), 0) > 120 then 'Stock alone covers 120+ days: review the pending PR'
                when pend > 0 and (msa + st + pend) / nullif(sq / day(:smax), 0) > 120 then 'Pending PR takes cover past 120 days: trim it'
                when pr = 0 and (msa + st) / nullif(sq / day(:smax), 0) < 45 then 'Under 45 days of stock and no PR this month' end,
           (select max(try_to_date(left(s, 8), 'YYYYMMDD')) from ses)
    from x where msa + st + pr > 0 or sq > 0;
    ok := ok + 1;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'stock_vs_pr', 'FAILED', :e);
  end;

  -- 9. value + RAG on category rows, then roll up to division and company (sums of ACT / TGT, count of categories by RAG)
  begin
    update V2RETAIL.PULSE.BM_CKPT_FACT f set VAL = f.ACT / nullif(f.TGT, 0) * k.MULT
    from V2RETAIL.PULSE.BM_CKPT_KPI k where k.KPI = f.KPI and f.AS_OF = :asof and f.VAL is null and f.LVL in ('MJ', 'ITEM');
    update V2RETAIL.PULSE.BM_CKPT_FACT f set RAG = case when f.VAL is null then 'N'
        when (k.G_LO is null or f.VAL >= k.G_LO) and (k.G_HI is null or f.VAL <= k.G_HI) then 'G'
        when (k.A_LO is null or f.VAL >= k.A_LO) and (k.A_HI is null or f.VAL <= k.A_HI) then 'A' else 'R' end
    from V2RETAIL.PULSE.BM_CKPT_KPI k where k.KPI = f.KPI and f.AS_OF = :asof and f.RAG is null and f.LVL in ('MJ', 'ITEM');

    insert into V2RETAIL.PULSE.BM_CKPT_FACT (AS_OF, KPI, LVL, CODE, NAME, DIV, ACT, TGT, N, NR, NA, NG, X1, X2, X3, X4, X5, X6, DATA_DT)
    select :asof, KPI, 'DIV', DIV, DIV, DIV, sum(ACT), sum(TGT), sum(N), count_if(RAG = 'R'), count_if(RAG = 'A'), count_if(RAG = 'G'),
           sum(X1), sum(X2), sum(X3), sum(X4), sum(X5), sum(X6), max(DATA_DT)
    from V2RETAIL.PULSE.BM_CKPT_FACT where AS_OF = :asof and LVL = 'MJ' group by KPI, DIV
    union all
    select :asof, KPI, 'CO', 'ALL', 'APP + GM', null, sum(ACT), sum(TGT), sum(N), count_if(RAG = 'R'), count_if(RAG = 'A'), count_if(RAG = 'G'),
           sum(X1), sum(X2), sum(X3), sum(X4), sum(X5), sum(X6), max(DATA_DT)
    from V2RETAIL.PULSE.BM_CKPT_FACT where AS_OF = :asof and LVL = 'MJ' group by KPI;

    update V2RETAIL.PULSE.BM_CKPT_FACT f set VAL = f.ACT / nullif(f.TGT, 0) * k.MULT
    from V2RETAIL.PULSE.BM_CKPT_KPI k where k.KPI = f.KPI and f.AS_OF = :asof and f.LVL in ('DIV', 'CO');
    update V2RETAIL.PULSE.BM_CKPT_FACT f set RAG = case when f.VAL is null then 'N'
        when (k.G_LO is null or f.VAL >= k.G_LO) and (k.G_HI is null or f.VAL <= k.G_HI) then 'G'
        when (k.A_LO is null or f.VAL >= k.A_LO) and (k.A_HI is null or f.VAL <= k.A_HI) then 'A' else 'R' end
    from V2RETAIL.PULSE.BM_CKPT_KPI k where k.KPI = f.KPI and f.AS_OF = :asof and f.LVL in ('DIV', 'CO');
    ok := ok + 1;
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'rollup', 'FAILED', :e);
  end;

  insert into V2RETAIL.PULSE.BM_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR)
    values (:asof, 'build', iff(:bad = 0, 'OK', 'PARTIAL'), :ok || ' sections ok, ' || :bad || ' failed');
  commit;
  return 'B&M cockpit ' || :asof || ': ' || ok || ' sections ok, ' || bad || ' failed';
end;
$$;
