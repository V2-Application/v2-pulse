import sys, json, collections
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bulk_bin_report import sap_call
rows=json.load(open("vekp_sample.json"))
by=collections.defaultdict(list)
for r in rows:
    if r["EXIDV2"].strip(): by[r["EXIDV2"]].append(r)
d={k:sorted(v,key=lambda r:r["VENUM"]) for k,v in by.items() if len(v)>1}
venums=[r["VENUM"] for v in d.values() for r in v]
dlvs=sorted({r["VPOBJKEY"] for v in d.values() for r in v})
def chunks(l,n):
    for i in range(0,len(l),n): yield l[i:i+n]
likp=[];vepo=[]
for c in chunks(dlvs,5):
    w=" OR ".join(f"VBELN = '{x}'" for x in c)
    likp+=sap_call("sap_read_table",{"env":"prod","table":"LIKP","fields":["VBELN","VSTEL","KUNNR","ERDAT","ERZET","ERNAM","LFART","WADAT_IST","VBTYP"],"where":w,"limit":100})["rows"]
for c in chunks(venums,5):
    w=" OR ".join(f"VENUM = '{x}'" for x in c)
    vepo+=sap_call("sap_read_table",{"env":"prod","table":"VEPO","fields":["VENUM","VEPOS","VBELN","POSNR","MATNR","VEMNG","WERKS","LGORT"],"where":w,"limit":1000})["rows"]
json.dump({"likp":likp,"vepo":vepo,"dups":d},open("dup_detail.json","w"))
print(len(likp),len(vepo))
