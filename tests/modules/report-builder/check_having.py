from types import SimpleNamespace
from pulse.modules import bi
d = {"code": "t", "source_object": "V2RETAIL.X.V", "scope_column": None, "snapshot_dim": "asof",
     "dimensions": [{"key": "asof", "col": "AS_OF", "label": "As of", "type": "date"},
                    {"key": "month", "col": "AS_OF", "label": "Month", "grain": "month"},
                    {"key": "store", "col": "ST_CD", "label": "Store"}],
     "measures": [{"key": "sale", "col": "SALE_V", "label": "Sale", "agg": "sum"},
                  {"key": "stk", "col": "STK_Q", "label": "Stock", "agg": "sum", "time_agg": "last"},
                  {"key": "gm", "col": "GM_V", "label": "GM", "agg": "sum"},
                  {"key": "gmp", "label": "GM %", "agg": "ratio", "num": "gm", "den": "sale"}]}
ctx = SimpleNamespace(scope=None)
q = bi.Query(dataset="t", dims=["store"], measures=["sale", "stk"], having=[{"measure": "stk", "op": "gt", "value": 0}, {"measure": "sale", "op": "le", "value": 0}], sort={"by": "stk", "dir": "desc"}, limit=100)
print(bi.build_query(d, q, ctx))
print(bi.build_query(d, q, ctx, pg={"table": "mart.ds_t", "types": {"AS_OF": "date"}})[0])
q2 = bi.Query(dataset="t", dims=["month", "store"], measures=["gmp"], having=[{"measure": "gmp", "op": "lt", "value": 0.1}])
print(bi.build_query(d, q2, ctx)[0])
q3 = bi.Query(dataset="t", dims=[], measures=["sale"])
print(bi.build_query(d, q3, ctx)[0])
try:
    bi.build_query(d, bi.Query(dataset="t", dims=["store"], measures=["sale"], having=[{"measure": "nope"}]), ctx)
except Exception as e: print("REJECT", e.detail)
try:
    bi.build_query(d, bi.Query(dataset="t", dims=["store"], measures=["sale"], having=[{"measure": "sale", "op": "drop"}]), ctx)
except Exception as e: print("REJECT", e.detail)
