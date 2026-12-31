"""SEG OP PR · the options behind an OTB (30-Dec-2026): /otb-opts adds up to the summary view's own row, for every kind.
Reads Snowflake only. A DFS Execute between the two reads changes the session: the check says so instead of failing.
Run with the settings of env.bat loaded:  python tests/modules/pln-oppr-otb/check_otb_opts.py"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.getcwd())
from fastapi import HTTPException  # noqa: E402

from pulse.modules import mis_pln_explorers as px  # noqa: E402

VIEW = "V2RETAIL.AKS_GOLD.VW_OPT_PRPO_SUMMARY_SEG"
opts = lambda maj, seg, month, kind="all": px.oppr_seg_otb_opts(maj, seg, month, kind, None)  # noqa: E731

for bad in (("", "E", "MAY-2027"), ("X", "", "MAY-2027"), ("X", "E", "2027-05"), ("X", "E", "ABC-2027"), ("X", "E", "MAY-2027", "zz")):
    try:
        opts(*bad)
    except HTTPException as e:
        assert e.status_code == 400, e
    else:
        raise AssertionError(f"{bad} must be refused")

# the biggest dialog, a 0 and a negative OTB, the most tags, and the three rows of the DFS guide
_n, rows = px._read(f"""SELECT MAJ_CAT, RNG_SEG, MONTH_YEAR, SESSION_ID, TOTAL_OPT, PUR_QTY, LM_OTB, REV_PUR_QTY, PEND_PO_QTY, OTB,
       GEN_CLR_TAGGED, OPT_TO_BE_TAG, OPT_TAGGED, OPT_UNTAGGED FROM {VIEW}
QUALIFY ROW_NUMBER() OVER (ORDER BY TOTAL_OPT DESC, MAJ_CAT, RNG_SEG, MONTH_DATE) = 1
     OR ROW_NUMBER() OVER (ORDER BY IFF(OTB = 0, 0, 1), GEN_CLR_TAGGED DESC, MAJ_CAT, RNG_SEG, MONTH_DATE) = 1
     OR ROW_NUMBER() OVER (ORDER BY OTB, MAJ_CAT, RNG_SEG, MONTH_DATE) = 1
     OR ROW_NUMBER() OVER (ORDER BY GEN_CLR_TAGGED DESC, MAJ_CAT, RNG_SEG, MONTH_DATE) = 1
     OR (MAJ_CAT, RNG_SEG, MONTH_YEAR) IN (('CLN_BTHRM_CLNR','E','MAY-2027'),('CLN_FLOOR CLEANER','E','MAR-2027'),('LS_NAIL_PAINT','E','MAR-2027'))""")
assert rows, "the summary view is empty"


def one(r):
    maj, seg, mon, sid, n_opt, pur, lm, rev, pend, otb, tagged, *kinds = r
    t0 = time.time()
    a = opts(maj, seg, mon)
    took = time.time() - t0
    if a["session"]["id"] != sid:
        return f"SKIP {maj} · {seg} · {mon}: a newer session {a['session']['id']} than the view's {sid}"
    assert a["options"] == n_opt and a["gen_clrs"] == tagged, (r, a["options"], a["gen_clrs"])
    assert [a["totals"][k] for k in ("PUR", "LM_OTB", "REV_PUR", "TAGGED", "OTB")] == [int(x) for x in (pur, lm, rev, pend, otb)], (r, a["totals"])
    assert [o["OPT"] for o in a["rows"]] == sorted(o["OPT"] for o in a["rows"]), "options in OPT order"
    for o in a["rows"]:
        assert len(o["tags"]) == o["N_GEN"] and sum(t["QTY"] for t in o["tags"]) == o["TAGGED"], (maj, seg, mon, o)
    if maj == "CLN_BTHRM_CLNR":   # the filtered kinds count what the summary's three columns count
        assert [opts(maj, seg, mon, k)["options"] for k in ("tobe", "tagged", "untagged")] == kinds, (r, kinds)
    lines = sum(max(1, len(o["tags"])) for o in a["rows"])
    return f"OK   {maj} · {seg} · {mon}: {a['options']} options, {a['gen_clrs']} GEN-CLRs, {lines} lines, PEND PO {a['totals']['TAGGED']}, OTB {a['totals']['OTB']} ({took:.1f}s)"


print("session", rows[0][3])
with ThreadPoolExecutor(3) as ex:
    out = list(ex.map(one, rows))
print("\n".join(out))
none = opts("NO SUCH MAJ-CAT", "E", "MAY-2027")
assert none["options"] == 0 and none["session"], none
assert not all(x.startswith("SKIP") for x in out), "every row was skipped - run again"
print("all good")
