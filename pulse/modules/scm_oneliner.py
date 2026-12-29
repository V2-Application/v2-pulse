"""SCM > SCM > LOG-OPS > MASTER: a one-liner dashboard for every report of the folder (29-Dec-2026, V64150: "I need ... MASTER reports'
one-liner dashboard inside the one-liner section, and in the detailed report link the one-liners: on click dashboard it should open the
one-liner dashboard, and also give the detailed report link in the one-liner dashboard").

Page /scm-oneliner/<code> (pulse/scmol/index.html + app.js, the house one-liner look rsmp/oneliner.css). It reads the detailed report's own
data API, and its KPI cards from the same /kpi, so both show the same figures. The detailed report's Dashboard button opens this page
(detail_switch); this page's "Detailed report" button goes back. Library entries: deploy/add_scm_logops_master_oneliners.sql.
"""
import html

PAGE = "/scm-oneliner"
_M = "scm-master"
# code -> (name, detailed report's address, data API)
REPORTS = {
    "scm-vehicle-master": ("ALL VEHICLE MASTER REPORT", "/scm-vehicle-master", "/api/v1/scm-vehicle-master"),
    **{c: (n, "/%s/%s" % (_M, c), "/api/v1/%s/%s" % (_M, c)) for c, n in (
        ("scm-route-master", "ROUTE MASTER"),
        ("scm-store-hub-mapping", "STORE TO NEAREST HUB MAPPING"),
        ("scm-driver-master", "DRIVER MASTER"),
        ("scm-freight-rate-comparison", "FREIGHT RATE MASTER"),
        ("scm-tyre-master", "TYRE MASTER REPORT"),
        ("scm-rdc-hub-st-master", "RDC-HUB-STORE MASTER"),
        ("scm-hub-master", "HUB MASTER"),
        ("scm-vehicle-battery-master", "VEHICLE BATTERY STATUS"),
        ("scm-vehicle-online-paper-2025", "VEHICLE ONLINE PAPER MASTER REPORT-2025"),
        ("scm-gps-lock-master", "GPS LOCK MASTER"),
        ("scm-gps-master", "GPS MASTER"))},
    **{"scm-vehpaper-" + k: (n, "/scm-vehicle-papers?f=" + k, "/api/v1/scm-vehicle-papers/" + k) for k, n in (
        ("01", "VEHICLE RC FILE"), ("02", "VEHICLE INSURANCE FILE"), ("03", "FITNESS CERTIFICATE"), ("04", "ROAD TAX FILE"),
        ("05", "PERMIT PART A & PART B"), ("06", "NATIONAL PERMIT"), ("07", "PUCC"), ("08", "VLTD FITMENT CERTIFICATE"),
        ("09", "GATE PASS"))},
}

# FREIGHT RATE MASTER: its detailed report has no cards ("remove all cards", 21-Dec-2026, scm_masters.KPI_DROP); the dashboard has its own
# (kpi?ol=1). Averages, not sums: a rate added up over lanes means nothing.
KPI = {"scm-freight-rate-comparison": [
    ["count", "LANES"], ["distinct", "HUBS", "Hub Code"], ["avg_inr", "AVG CURRENT RATE", "Current Rate"], ["avg_inr", "AVG P1 RATE", "P1 Rate"],
    ["eq", "SAVING LANES", "Status", "SAVING"], ["avg_inr", "AVG P1 / KM", "P1 INR / km"]]}


def page_body(body, code):
    name, detail, api = REPORTS[code]
    for k, v in (("NAME", name), ("CODE", code), ("DETAIL", detail), ("API", api)):
        body = body.replace("{{%s}}" % k, html.escape(v, quote=True))
    return body


def detail_switch(body, code):
    """The detailed report (rsmp/index.html): opens on its Table; Dashboard is a link to the one-liner dashboard."""
    if code not in REPORTS:
        return body
    a = body.find('<div class="views"')
    b = body.find("</div>", a)
    if a < 0 or b < 0:
        return body
    sw = ('<div class="views" role="group" aria-label="View"><a id="ol-link" href="%s/%s">Dashboard</a>'
          '<button type="button" aria-pressed="true">Table</button>' % (PAGE, code))
    css = ("<style>.views a{color:var(--muted);padding:5px 14px;font-size:13px;text-decoration:none}.views a:hover{color:var(--fg)}"
           ".views a:focus-visible{outline:2px solid var(--brand);outline-offset:-2px}</style></head>")
    body = body[:a] + sw + body[b:]
    return body.replace('class="dash" ', 'class="" ', 1).replace("</head>", css, 1)
