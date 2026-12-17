"""Audit Cockpit page (CEO-cockpit style). audit_cockpit.html is the live page: served on the Pulse origin it reads
masters aud-cockpit-summary / aud-cockpit-location via /api/v1/masters/<code>/export.
This script re-profiles the location master and writes audit_cockpit_preview.html = same page with today's data built in.
Run with env PE / PP (Pulse login)."""
import csv, io, json, os, sys, datetime
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
import register_audit_cockpit_pulse as reg
if "--profile" in sys.argv:
    reg.masters()
def rows(code):
    r = pulse.s.get(pulse.B + f"/api/v1/masters/{code}/export")
    r.raise_for_status()
    import re
    return [{re.sub(r"[^A-Z0-9]+", "_", k.strip().upper()): v for k, v in d.items()}
            for d in csv.DictReader(io.StringIO(r.content.decode("utf-8-sig")))]
summ, loc = rows("aud-cockpit-summary"), rows("aud-cockpit-location")
print("summary", len(summ), "location", len(loc), "cols", list(loc[0].keys()))
print(summ[0])
print(loc[0])
snap = {"taken": datetime.datetime.now().strftime("%d-%m-%Y %H:%M"), "summary": summ, "loc": loc}
page = open(os.path.join(HERE, "audit_cockpit.html"), encoding="utf-8").read()
out = page.replace("window.AUD_SNAPSHOT = null; /*SNAPSHOT*/", "window.AUD_SNAPSHOT = " + json.dumps(snap, separators=(",", ":")).replace("</", "<" + "\/") + ";")
open(os.path.join(HERE, "audit_cockpit_preview.html"), "w", encoding="utf-8").write(out)
print("preview written", len(out))
