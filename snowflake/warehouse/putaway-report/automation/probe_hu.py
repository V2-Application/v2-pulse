import sys, collections
from load_putway_sap_pending import sap_call
F=["WERKS","SCDAT","BUDAT","EBELN","EDOCNO","CRATE","VND_HU","MATNR","MENGE","GR_MENGE","MBLNR","LGPLA"]
for d in ("20261103",):
  for w in ("DH24","DW01"):
    r=sap_call("sap_read_table",{"env":"prod","table":"ZWM_ITEM_PUTWAY","fields":F,"where":f"WERKS = '{w}' AND SCDAT = '{d}'","limit":500000})["rows"]
    c=collections.Counter((x["VND_HU"].strip()!="", x["MBLNR"].strip()!="", x["BUDAT"]) for x in r)
    print(w,d,len(r),c.most_common(10))
    for hu in (True,False):
      s=[x for x in r if (x["VND_HU"].strip()!="")==hu and x["MBLNR"].strip()]
      print(" HU" if hu else " NONHU","po",len({x["EBELN"] for x in s}),"ge",len({x["EDOCNO"] for x in s}),"hu",len({x["VND_HU"] for x in s}),"crates",len({x["CRATE"] for x in s}),"grcqty",sum(float(x["GR_MENGE"] or 0) for x in s))
    print(" mixed POs", len({x["EBELN"] for x in r if x["VND_HU"].strip()} & {x["EBELN"] for x in r if not x["VND_HU"].strip()}))
    print(" sample HU rows", [ (x["VND_HU"],x["CRATE"]) for x in r if x["VND_HU"].strip()][:3])
