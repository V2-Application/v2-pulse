import collections
from load_putway_sap_pending import sap_call
F=["WERKS","SCDAT","EBELN","VND_HU","MBLNR"]
for w in ("DH24","DW01"):
  r=sap_call("sap_read_table",{"env":"prod","table":"ZWM_ITEM_PUTWAY","fields":F,"where":f"WERKS = '{w}' AND SCDAT >= '20261020'","limit":500000})["rows"]
  c=collections.defaultdict(lambda:[0,0,set(),set()])
  for x in r:
    k=c[x["SCDAT"]]; hu=x["VND_HU"].strip()!=""
    k[0 if not hu else 1]+=1; (k[3] if hu else k[2]).add(x["EBELN"])
  for d in sorted(c): print(w,d,"nonHU lines",c[d][0],"HU lines",c[d][1],"nonHU PO",len(c[d][2]),"HU PO",len(c[d][3]))
