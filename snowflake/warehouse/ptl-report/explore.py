import sys, collections, datetime as dt
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bulk_bin_report import sap_call
c = collections.Counter()
d = dt.date(2026,7,1)
while d <= dt.date(2026,10,31):
    off=0
    while True:
        r = sap_call("sap_read_table", {"table":"ZWM_WAVE_ZONE","env":"prod","fields":["SWERKS","ETYPE","PICKED","PICKED_TO","PICKED_DATE"],
             "where":f"ERDAT = '{d:%Y%m%d}' AND ETYPE = 'PTL'","limit":50000,"offset":off})["rows"]
        for x in r:
            c[(f"{d:%Y%m%d}", x["SWERKS"].strip(), x["PICKED"].strip(), "TO" if x["PICKED_TO"].strip("0 ") else "noTO", "")]+=1
        if len(r)<50000: break
        off+=50000
    d+=dt.timedelta(days=1)
for k,v in sorted(c.items()): print(k,v)
