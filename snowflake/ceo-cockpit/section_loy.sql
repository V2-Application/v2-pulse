  -- 2d. LOYALTY (V2 VIP card; same views as the loyalty dashboard on :8873): cards sold (GOLD.V_LOYALTY_CARD_SALES), bills / sale
  --     (GOLD.V_LOYALTY_STORE_DAY), member bills and benefit (GOLD.V_LOYALTY_HOLDER_BILLS, TIER_VALUE > 0 only - tier 0 = pre-card bills).
  --     Store drill LOYST per period; cells LOY/* per period x status.
  begin
    insert into V2RETAIL.PULSE.CEO_CKPT_DRILL (AS_OF, ENT_TYPE, PERIOD, ENT_CODE, ENT_NAME, GRP1, GRP2, M1, M2, M3, M4, M5, M6, M7, M8, M9, M10, M11, M12, FLAGS, ST_GRP)
    with per as (select 'TD' p, :asof f, :asof t union all select 'L7D', dateadd(day, -6, :asof), :asof
                 union all select 'MTD', :ms, :asof union all select 'YTD', :fys, :asof),
    sg as (select upper(trim(st_cd)) st, case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                  when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    c as (select per.p, upper(trim(c.store)) st, sum(c.cards) cards, sum(c.amount) amt,
                 sum(iff(c.card_value = 200, c.cards, 0)) c200, sum(iff(c.card_value = 500, c.cards, 0)) c500, sum(iff(c.card_value = 1000, c.cards, 0)) c1000
          from V2RETAIL.GOLD.V_LOYALTY_CARD_SALES c join per on c.business_date between per.f and per.t group by 1, 2),
    b as (select per.p, upper(trim(b.store)) st, sum(b.bills) bills, sum(b.sales) sales
          from V2RETAIL.GOLD.V_LOYALTY_STORE_DAY b join per on b.business_date between per.f and per.t group by 1, 2),
    h as (select per.p, upper(trim(h.store)) st, count(distinct h.transactionid) mbills, sum(h.sale_amt) msale, sum(h.benefit) benefit,
                 count(distinct h.cust_key) active, count(distinct iff(h.business_date > h.since, h.cust_key, null)) repeat_
          from V2RETAIL.GOLD.V_LOYALTY_HOLDER_BILLS h join per on h.business_date between per.f and per.t
          where h.tier_value > 0 group by 1, 2),
    m as (select upper(trim(home_store)) st, count(distinct cust_key) members from V2RETAIL.GOLD.V_LOYALTY_HOLDER_BILLS
          where tier_value > 0 and since <= :asof group by 1),
    k as (select p, st from c union select p, st from b union select p, st from h),
    a as (select upper(trim(store_code)) st, max(store_name) nm, max(zone_code) z, max(region_code) r from V2RETAIL.GOLD.MIS_STORE_ATTR group by 1)
    -- M1 cards, M2 card value, M3 bills, M4 conversion (cards / bills), M5 member sale, M6 member share of store sale, M7 benefit,
    -- M8 repeat members, M9 members (home store, to date), M10 store sale, M11 member bills, M12 active members; FLAGS carries the card mix
    select :asof, 'LOYST', k.p, k.st, a.nm, a.z, a.r, nvl(c.cards, 0), nvl(c.amt, 0), b.bills, nvl(c.cards, 0) / nullif(b.bills, 0),
           nvl(h.msale, 0), nvl(h.msale, 0) / nullif(b.sales, 0), nvl(h.benefit, 0), nvl(h.repeat_, 0), m.members, b.sales, nvl(h.mbills, 0), nvl(h.active, 0),
           'C200=' || nvl(c.c200, 0) || ';C500=' || nvl(c.c500, 0) || ';C1000=' || nvl(c.c1000, 0), coalesce(sg.g, 'OTHER')
    from k left join c on c.p = k.p and c.st = k.st left join b on b.p = k.p and b.st = k.st left join h on h.p = k.p and h.st = k.st
    left join m on m.st = k.st left join a on a.st = k.st left join sg on sg.st = k.st;

    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, VAL, QTY, BGT, PCT, NOTE, ST_GRP)
    with d as (select d.*, iff(x.k = 'ALL', 'ALL', d.ST_GRP) g,
                      try_to_number(regexp_substr(d.FLAGS, 'C200=([0-9]+)', 1, 1, 'e')) c200,
                      try_to_number(regexp_substr(d.FLAGS, 'C500=([0-9]+)', 1, 1, 'e')) c500,
                      try_to_number(regexp_substr(d.FLAGS, 'C1000=([0-9]+)', 1, 1, 'e')) c1000
               from V2RETAIL.PULSE.CEO_CKPT_DRILL d, (select 'ALL' k union all select 'BY') x
               where d.AS_OF = :asof and d.ENT_TYPE = 'LOYST' and (x.k = 'ALL' or d.ST_GRP in ('OLD', 'NEW', 'UPC')))
    -- CARDS: N cards, VAL card value, QTY stores selling cards, NOTE card mix
    select :asof, 'LOY', 'CARDS', PERIOD, sum(M1), sum(M2), count_if(M1 > 0), null, null,
           '₹200: ' || sum(c200) || ' · ₹500: ' || sum(c500) || ' · ₹1000: ' || sum(c1000), g from d group by PERIOD, g
    -- CONV: PCT cards / bills, N bills
    union all select :asof, 'LOY', 'CONV', PERIOD, sum(M3), null, sum(M1), null, sum(M1) / nullif(sum(M3), 0), null, g from d group by PERIOD, g
    -- MSALE: VAL member sale, PCT share of sale, N member bills, BGT all sale
    union all select :asof, 'LOY', 'MSALE', PERIOD, sum(M11), sum(M5), null, sum(M10), sum(M5) / nullif(sum(M10), 0), null, g from d group by PERIOD, g
    -- BENEFIT: VAL benefit, PCT benefit / member sale
    union all select :asof, 'LOY', 'BENEFIT', PERIOD, null, sum(M7), null, sum(M5), sum(M7) / nullif(sum(M5), 0), null, g from d group by PERIOD, g
    -- REPEAT: N repeat members, QTY active members, PCT repeat / active
    union all select :asof, 'LOY', 'REPEAT', PERIOD, sum(M8), null, sum(M12), null, sum(M8) / nullif(sum(M12), 0), null, g from d group by PERIOD, g
;

    -- MEMBERS: card holders to date by the status of the store that issued their first card (same figure on every period)
    insert into V2RETAIL.PULSE.CEO_CKPT_CELL (AS_OF, ROW_CODE, CELL_CODE, PERIOD, N, ST_GRP)
    with sg as (select upper(trim(st_cd)) st, case max(upper(trim(old_new))) when 'OLD' then 'OLD' when 'NEW' then 'NEW' when 'UPC' then 'UPC'
                  when 'CLOSED' then 'CLOSED' else 'OTHER' end g from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
    mm as (select h.cust_key, max(coalesce(sg.g, 'OTHER')) g from V2RETAIL.GOLD.V_LOYALTY_HOLDER_BILLS h
           left join sg on sg.st = upper(trim(h.home_store)) where h.tier_value > 0 and h.since <= :asof group by 1),
    pp as (select column1 p from values ('TD'), ('L7D'), ('MTD'), ('YTD'))
    select :asof, 'LOY', 'MEMBERS', pp.p, count(*), 'ALL' from mm, pp group by pp.p
    union all select :asof, 'LOY', 'MEMBERS', pp.p, count(*), mm.g from mm, pp where mm.g in ('OLD', 'NEW', 'UPC') group by pp.p, mm.g;
    ok := ok + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS) values (:asof, 'loyalty', 'OK');
  exception when other then
    e := sqlerrm; bad := bad + 1;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'loyalty', 'FAILED', :e);
  end;

