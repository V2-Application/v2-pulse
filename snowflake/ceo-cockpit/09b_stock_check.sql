grant usage on function V2RETAIL.PULSE.CEO_STOCK(date) to role PULSE_SVC_ROLE;
select GRP, round(sum(VAL) / 1e7, 2) cr from table(V2RETAIL.PULSE.CEO_STOCK('2026-11-11'::date)) group by rollup(GRP) order by 1;
