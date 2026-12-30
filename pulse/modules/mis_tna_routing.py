"""T&A routing (23-Dec-2026, Pinku: "add on column according to routing ... process done and process pending ... after crnt
state", Excel TNA ROUTING FINAL_v2.xlsx, sheet FINAL = MACRO & MICRO ROUTING - PO TO GRC). For a line's CRNT STAT (SRM's
STATUS) this gives:

  PROCESS DONE    = the last "... DONE" step of the routing up to the current status (the status itself when it is a DONE step;
                    for a PENDING / hold / reject status the DONE step before it)
  PROCESS PENDING = the next "... PENDING" step after the current status (the status itself when it is a PENDING step)

Optional steps (the sheet's OLD - OPTIONAL = Yes: PRINTING, EMBROIDERY, VALUE ADDITION) are skipped when looking for the next
pending step or the done step before a pending one, as most POs do not go through them (FINISHING PENDING -> STITCHING DONE): CUTTING DONE -> STITCHING PENDING, STITCHING DONE -> FINISHING PENDING.
A line whose status is one of them still shows it (PRINTING PENDING stays PRINTING PENDING).
"""

# (MACRO ROUTING, MICRO ROUTING) in the sheet's SEQ order 1..72
ROUTING = [
    ("PO CREATION PROCESS", "PO CREATE DONE"),
    ("FABRIC PROCESS", "FABRIC ORDER PENDING"), ("FABRIC PROCESS", "FABRIC ORDER DONE"),
    ("FABRIC PROCESS", "FABRIC RECEIVE PENDING"), ("FABRIC PROCESS", "FABRIC RECEIVE DONE"),
    ("PP PROCESS", "PP MAKING PENDING"), ("PP PROCESS", "PP MAKING DONE"),
    ("PP PROCESS", "PP SEND TO V2 PENDING"), ("PP PROCESS", "PP SEND TO V2 DONE"),
    ("PP PROCESS", "PP RECEIVE AT V2 PENDING"), ("PP PROCESS", "PP RECEIVE AT V2 DONE"),
    ("PP PROCESS", "PP APPROVAL PENDING"), ("PP PROCESS", "PP REJECTED"), ("PP PROCESS", "PP APPROVAL DONE"),
    ("PP PROCESS", "PP DISPATCH TO VENDOR PENDING"), ("PP PROCESS", "PP DISPATCH TO VENDOR DONE"),
    ("PP PROCESS", "PP RECEIVE TO VENDOR PENDING"), ("PP PROCESS", "PP RECEIVE BY VENDOR DONE"),
    ("PO HOLD PROCESS", "PO HOLD BY V2"),
    ("CUTTING PROCESS", "CUTTING PENDING"), ("CUTTING PROCESS", "CUTTING DONE"),
    ("PRINTING PROCESS", "PRINTING PENDING"), ("PRINTING PROCESS", "PRINTING DONE"),
    ("EMBROIDERY PROCESS", "EMBROIDERY PENDING"), ("EMBROIDERY PROCESS", "EMBROIDERY DONE"),
    ("STITCHING PROCESS", "STITCHING PENDING"), ("STITCHING PROCESS", "STITCHING DONE"),
    ("VALUE ADDITION PROCESS", "VALUE ADDITION PENDING"), ("VALUE ADDITION PROCESS", "VALUE ADDITION DONE"),
    ("FINISHING PROCESS", "FINISHING PENDING"), ("FINISHING PROCESS", "FINISHING DONE"),
    ("FINISHING PROCESS", "BARCODING PENDING"), ("FINISHING PROCESS", "BARCODING DONE"),
    ("FINISHING PROCESS", "PACKING THROUGH HU PENDING"), ("FINISHING PROCESS", "PACKING THROUGH HU DONE"),
    ("QC PROCESS", "RFQC PENDING"), ("QC PROCESS", "RFQC DONE"), ("QC PROCESS", "QC PENDING"),
    ("QC PROCESS", "QC HOLD"), ("QC PROCESS", "QC REJECT"), ("QC PROCESS", "QC PASS DONE"),
    ("ASN PROCESS", "ASN APPLY PENDING"), ("ASN PROCESS", "ASN APPLY DONE"), ("ASN PROCESS", "ASN APPROVAL PENDING"),
    ("ASN PROCESS", "ASN ON HOLD"), ("ASN PROCESS", "ASN REJECTED"), ("ASN PROCESS", "ASN RE-APPLY PENDING"),
    ("ASN PROCESS", "ASN RE-APPLY DONE"), ("ASN PROCESS", "ASN APPROVAL DONE"),
    ("DISPATCH PROCESS", "DISPATCH PENDING"), ("DISPATCH PROCESS", "DISPATCH TO TP DONE"),
    ("DISPATCH PROCESS", "DISPATCH TO V2 DONE"), ("DISPATCH PROCESS", "REC. BY TP PENDING"),
    ("DISPATCH PROCESS", "REC. BY V2 PENDING"), ("DISPATCH PROCESS", "REC. BY TP DONE"), ("DISPATCH PROCESS", "REC. BY V2 DONE"),
    ("IN TRANSIT PROCESS", "IN SEA"), ("IN TRANSIT PROCESS", "IN INDIA PORT"),
    ("IN TRANSIT PROCESS", "IN TRANSIT PENDING"), ("IN TRANSIT PROCESS", "IN TRANSIT DONE"),
    ("GRC PROCESS", "GATE ENTRY PENDING"), ("GRC PROCESS", "GATE ENTRY DONE"),
    ("GRC PROCESS", "VEHICLE UNLOADING PENDING"), ("GRC PROCESS", "VEHICLE UNLOADING DONE"),
    ("GRC PROCESS", "SORTING PENDING"), ("GRC PROCESS", "SORTING DONE"),
    ("GRC PROCESS", "BARCODING DC PENDING"), ("GRC PROCESS", "BARCODING DC DONE"),
    ("GRC PROCESS", "STAGING PENDING"), ("GRC PROCESS", "STAGING DONE"),
    ("GRC PROCESS", "GRC PENDING"), ("GRC PROCESS", "GRC DONE"),
]
OPTIONAL = {"PRINTING PROCESS", "EMBROIDERY PROCESS", "VALUE ADDITION PROCESS"}

# the next pending step where the plain order is not the routing (a rejected PP is made again; a QC hold / reject is QC'd
# again; goods sent to V2 wait for V2, not for the transporter)
NEXT_PENDING = {"PP REJECTED": "PP MAKING PENDING", "QC HOLD": "QC PENDING", "QC REJECT": "QC PENDING",
                "DISPATCH TO V2 DONE": "REC. BY V2 PENDING"}

# SRM statuses that are not a FINAL step name: the sheet's own mapping (APPAREL ROUTING MASTER: IN PRODUCTION -> STITCHING DONE,
# READY FOR DISPATCH -> DISPATCH DONE = DISPATCH TO V2 DONE here) and the SRM phase-1 names (mis_tna_grc_explorer.P2_NAME)
ALIAS = {"IN PRODUCTION": "STITCHING DONE", "READY FOR DISPATCH": "DISPATCH TO V2 DONE", "QC REJECTED": "QC REJECT",
         "PP REJECTED DONE": "PP REJECTED", "PACKING DONE": "PACKING THROUGH HU DONE", "PACKING": "PACKING THROUGH HU DONE",
         "PO HOLD V2": "PO HOLD BY V2", "QC DONE": "QC PASS DONE"}


def step_map():
    """{step name: (PROCESS DONE, PROCESS PENDING)} for every routing step."""
    names = [s for _p, s in ROUTING]
    proc = dict((s, p) for p, s in ROUTING)
    out = {}
    for i, s in enumerate(names):
        done = s if s.endswith(" DONE") else next((x for x in reversed(names[:i]) if x.endswith(" DONE") and proc[x] not in OPTIONAL), None)
        if s.endswith(" PENDING"):
            pend = s
        else:
            pend = NEXT_PENDING.get(s) or next((x for x in names[i + 1:] if x.endswith(" PENDING") and proc[x] not in OPTIONAL), None)
        out[s] = (done, pend)
    return out


def status_map(p2_name=None):
    """step_map() plus every alias (old SRM names included) -> the same pair."""
    m = step_map()
    al = dict(ALIAS)
    for old, new in (p2_name or {}).items():
        al.setdefault(old, new)
    for old, new in al.items():
        if old not in m and new in m:
            m[old] = m[new]
    return m


def _q(s):
    return "'" + str(s).replace("'", "''") + "'"


def routing_sql(status_expr, p2_name=None):
    """', <CASE> AS PROCESS_DONE, <CASE> AS PROCESS_PENDING' over a STATUS column (compared UPPER(TRIM))."""
    m = status_map(p2_name)
    key = f"UPPER(TRIM({status_expr}))"
    out = ""
    for i, col in ((0, "PROCESS_DONE"), (1, "PROCESS_PENDING")):
        whens = " ".join(f"WHEN {_q(k)} THEN {_q(v[i])}" for k, v in m.items() if v[i])
        out += f", CASE {key} {whens} END AS {col}"
    return out


# ── T&A ROUTING DASHBOARD (30-Dec-2026, user: "change the routing according to this file ... both on macro and micro level",
# TNA ROUTING FINAL_v2.xlsx sheet FINAL). The routing explorer (/mis/tna-rtng-explorer, view PULSE.V_BI_TNA_RTNG_DSBD_V2)
# lists the 72 micro routings above under their macro routings, numbered in the sheet's order; a line's CRNT STAT is put on
# the step of that name, an older SRM name on the step it became (ALIAS, the GRC report's P2_NAME, then RTNG_EXTRA).
RTNG_EXTRA = {"YARDAGE RECEIVED": "FABRIC RECEIVE DONE", "FABRIC_RECEIVED": "FABRIC RECEIVE DONE", "PP_MAKING": "PP MAKING DONE",
              "PP PACKED BY V2": "PP APPROVAL DONE", "PP_DISPATCH_BY_V2": "PP DISPATCH TO VENDOR DONE",
              "END QC": "STITCHING DONE", "END LINE QC": "STITCHING DONE", "IRONING": "FINISHING DONE",
              "PACKING START": "PACKING THROUGH HU PENDING", "DISPATCH DONE": "DISPATCH TO V2 DONE", "REC. DONE": "REC. BY V2 DONE",
              "STAGING": "STAGING DONE", "ASN APPLY": "ASN APPLY DONE", "ASN RE-APPLIED": "ASN RE-APPLY DONE", "PI": "GRC DONE"}


def micro_routing(p2_name=None):
    """([(macro no, MACRO, micro no, MICRO)] in the sheet's order, {CRNT STAT: micro no}) for the routing dashboard."""
    route, mac_no = [], {}
    for i, (mac, mic) in enumerate(ROUTING, 1):
        mac_no.setdefault(mac, len(mac_no) + 1)
        route.append((mac_no[mac], mac, i, mic))
    no = {mic: i for _m, _mac, i, mic in route}
    stat = dict(no)
    for al in (ALIAS, p2_name or {}, RTNG_EXTRA):
        for old, new in al.items():
            if old not in stat and new in no:
                stat[old] = no[new]
    return route, stat
