"""MR-ST-MJ-CO-STK-REPORT (30-Dec-2026, V64150: the Excel MR-ST-MJ-CO-STK-REPORT-<date>.xlsb "inside the Planning > CO folder, one-liner
and detailed report like the FA report"): consumables (NT, DIV CO) stock of every store by SLOC. The workbook has the FA report's tabs, columns
and formulas, so everything comes from fastk.py; only the division, the name and the folder are different. FA_CO is in the FA report."""
from fastapi import APIRouter

from . import fastk, sopchk

PAGE = "/co-stk-report"
API = "/api/v1/co-stk-report"
NAME = "MR-ST-MJ-CO-STK-REPORT"
DIVS = ("CO",)
# the crate / carton / bora "PACKING MATERIAL" articles: in SAP under CO, but in none of the workbook's tabs (28-Dec-2026: 2,995 rows, 64,028 pcs)
DROP = ("11", "22", "41", "51", "1512002250")
# MJ has about 22,000 rows but must stay over sopchk.BIG: only then is the TOTAL row its query carries kept out of the sums
SPEC = fastk.spec(NAME, "CO", DIVS, (sopchk.BIG + 1, 52000, 74000))


class CoPack(fastk.FaPack):
    divs, drop_arts = DIVS, DROP


try:
    COSTK = CoPack("costk", API, PAGE, SPEC, {"": "/CO"}, [], NAME, tree="MERCH")   # Planning > CO (an existing top-level folder)
    router = COSTK.router
except Exception:  # noqa: BLE001 - never stops the app
    import logging
    logging.getLogger("pulse").exception("MR-ST-MJ-CO-STK-REPORT not loaded")
    COSTK, router = None, APIRouter()


def seed(cur):
    if COSTK:
        COSTK.seed(cur)
