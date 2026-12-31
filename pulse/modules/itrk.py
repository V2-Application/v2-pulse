"""RETAIL INTERVIEW TRACKER (22-Dec-2026, V64150: "check the excel \\\\retail\\02-RETAIL-SUPPORT\\03-RETAIL HR\\01-RETAIL HR\\04-REPORTS\\
02-INTERVIEW REPORT\\RETAIL_INTERVIEW_TRACKER.xlsx ... created under the INTERVIEW folder under Retail Support > DEPT STRUCTURE >
03-RETAIL HR, the exact Excel colour and format, each sheet one tab"): one page /retail-interview-tracker with a tab per sheet of the
workbook, in the BGV TRACKER REPORT page (pulse/bgvx/index.html: table only, no dashboard options), the Excel's header colours:

  ALL OVER SUMMARY          stage x PENDING / DONE / HOLD / REJECTED (the Excel's TD block)
  HR RECRUITMENT DASHBOARD  state x INT-1 / INT-2 / INT-3: interviews TD / MTD and SELECTED / REJECTED / HOLD TD / MTD
  CURRENT COMPANY           the same, by the candidate's current company under one standard name (_BRANDS) (23-Dec-2026;
                            its first GAP tab removed the same day on the user's request)
  CURRENT COMPANY GAP       (23-Dec-2026) companies with a REJECTED / HOLD interview this month: per round INTERVIEWS TD / MTD and
                            SELECTED / REJECTED / HOLD as a % of them; library GAP section: "... CURRENT COMPANY GAP - ONE LINER"
                            (one liner dashboard, its own charts in rsmp/itrk-charts.js)
  CURRENT COMPANY GAP - DETAIL  those rejected / hold interviews, one row each; library: "... CURRENT COMPANY GAP - DETAILED"
  INTERVIEW SUMMARY         day wise: handover (BGT) date x round x interviewer: NO. OF CV, PENDING, SELECTED, REJECTED, HOLD
  PENDING                   the Excel's PENDING sheet: candidates still in the interview rounds (STATUS active; holds moved to FUTURE
                            on 23-Dec-2026)
  FUTURE- HOLD & NOT INT.   the same candidate columns, every candidate on hold (STATUS hold)          (23-Dec-2026)
  REJECTED                  the same candidate columns, STATUS rejected                                 (23-Dec-2026)
  DOCUMENTATION             the same candidate columns, handed over to documentation (STATUS handed_over) (23-Dec-2026)
  The 4 candidate tabs split on the live STATUS, so a candidate is in exactly one of them. The Excel's Sheet1 (a draft with the
  later PART-5..10 stages) is not a tab.

DATA: live from Snowflake, nothing built or scheduled - V2RETAIL.RETAIL_HUB.IT_CANDIDATES (one row per candidate), IT_STAGES (one row
per candidate per round: screening, int1, int2, int3, doc), read once per sheet and cached (sopchk.CACHE_SECONDS). The Excel's DOC /
BGV / S-NEG. / OFFER LETTER rows and the dashboard's RECRUITMENT block are the later stages, not in the IT_ tables (the RC_ tracker,
BGV TRACKER REPORT) - left out. No CONTACT NUMBER / EMAIL / RESUME / RECORDING (the folder is open to every user); the resume file
name is also taken out of HR REMARKS. Columns the tables do not hold (DEPT. / DESGN. / ROLE / NO. OF VACANT POSITION, V2 OFFERED,
SM & ASM BGT, SR.MANAGER / MANAGER) are left out.

AGING (the Excel's formula): days from the current round's BGT date to its ACT date, or to today while it is open.
Library: Reports > Retail Support > DEPT STRUCTURE > 03-RETAIL HR > INTERVIEW: RETAIL INTERVIEW TRACKER - ONE LINER (One liner: the
Retail Support one-liner dashboard, ?view=oneliner) and RETAIL INTERVIEW TRACKER - DETAILED (Detailed, every tab, opens PENDING;
23-Dec-2026). Gate: reports.view."""
import re
import time

from fastapi import APIRouter

from . import sopchk

PAGE = "/retail-interview-tracker"
API = "/api/v1/retail-interview-tracker"
RH = "V2RETAIL.RETAIL_HUB."

# the workbook's colours (Office theme): headings accent2 +40% (F4B183), summary accent2 +60%, yellow / green blocks, black bold text
OR4, OR6, YEL, GRN, AMB, BLU, GRY = "#F4B183", "#F8CBAD", "#FFFF00", "#92D050", "#FFF2CC", "#B4C7E7", "#DBDBDB"
DONE_RULES = [["eq", "SELECTED", "good"], ["eq", "SHORTLISTED", "good"], ["eq", "REJECTED", "bad"], ["eq", "HOLD", "warn"],
              ["eq", "PENDING", "warn"]]


def _c(name, fmt="text", groups=(), gbg=None, bg=OR4, cw=None, al=None, **kw):
    c = {"groups": list(groups), "name": name, "fmt": fmt, "bg": bg, "fg": "#000000"}
    if gbg is not None:
        c["gbg"] = list(gbg)
    if cw:
        c["cw"] = cw
    c["al"] = al or ("r" if fmt == "num" else "l")
    return dict(c, **kw)


def _number(cols):
    for i, c in enumerate(cols):
        c["col"] = "C%03d" % (i + 1)
    return cols


def _wrap(rows_sql, order, exprs, tot=None, alias="it"):
    """rows_sql -> the Pack's subquery: ROW_NO, C001 (S.NO. / TOTAL), C002.. (exprs); tot = the TOTAL row's expressions."""
    sel = ", ".join("%s AS C%03d" % (x, i + 2) for i, x in enumerate(exprs))
    body = "SELECT ROW_NUMBER() OVER (ORDER BY %s) AS ROW_NO, %s FROM r" % (order, sel)
    if tot:
        body += " UNION ALL SELECT 0, %s FROM r" % ", ".join("%s" % (t or "NULL") for t in tot)
    return "(WITH r AS (%s), u AS (%s) SELECT u.*, IFF(ROW_NO = 0, 'TOTAL', TO_VARCHAR(ROW_NO)) AS C001 FROM u) %s" % (rows_sql, body, alias)


# ---------------------------------------------------------------- ALL OVER SUMMARY (stage x status)
_STAGES = [("screening", "SCREENING", 1), ("int1", "INTW-1", 2), ("int2", "INTW-2", 3), ("int3", "INTW-3", 4), ("doc", "DOC", 5)]
_RES = [("PENDING", "R = 'PENDING'"), ("DONE", "R IN ('SELECTED', 'SHORTLISTED', 'EXCEPTION APPROVED', 'HANDED OVER')"),
        ("HOLD", "R = 'HOLD'"), ("REJECTED", "R = 'REJECTED'")]


def _sum_cols():
    return _number([_c("S.NO.", cw=60, al="c", bg=OR6), _c("STAGE", cw=170, bg=OR6)] +
                   [_c(n, "num", ["TD"], [YEL], bg=OR6, cw=100, al="c") for n, _x in _RES])


def _sum_sql():
    st = " UNION ALL ".join("SELECT '%s' K, '%s' NM, %d O" % s for s in _STAGES)
    rows = ("SELECT g.NM, g.O, %s FROM (%s) g LEFT JOIN (SELECT STAGE, UPPER(RESULT) R FROM %sIT_STAGES) s ON s.STAGE = g.K GROUP BY g.NM, g.O"
            % (", ".join("COUNT_IF(%s) AS %s" % (x, n) for n, x in _RES), st, RH))
    return _wrap(rows, "O", ["NM"] + [n for n, _x in _RES], [None] + ["SUM(%s)" % n for n, _x in _RES], "su")


# ---------------------------------------------------------------- HR RECRUITMENT DASHBOARD (state x round, TD / MTD)
_ROUNDS = [("int1", "INT-1"), ("int2", "INT-2"), ("int3", "INT-3")]
_TOP = "INTERVIEW · SM & ASM TTL"


def _dash_parts():
    """(round label, result or None, TD / MTD, SQL condition) in the Excel's column order."""
    out = []
    for k, lab in _ROUNDS:
        for per in ("TD", "MTD"):
            out.append((lab, None, per, "STAGE = '%s' AND %s" % (k, per)))
        for res in ("SELECTED", "REJECTED", "HOLD"):
            for per in ("TD", "MTD"):
                out.append((lab, res, per, "STAGE = '%s' AND R = '%s' AND %s" % (k, res, per)))
    return out


def _dash_cols(label="STATE", cw=170):
    cols = [_c("S.NO.", cw=60, al="c", bg=AMB), _c(label, cw=cw, bg=AMB)]
    for lab, res, per, _x in _dash_parts():
        if res:
            cols.append(_c(per, "num", [_TOP, lab, res], [GRY, BLU, AMB], bg=AMB, cw=58, al="c"))
        else:
            cols.append(_c(per, "num", [_TOP, lab], [GRY, BLU], bg=AMB, cw=58, al="c"))
    return _number(cols)


# ---------------------------------------------------------------- CURRENT COMPANY: one standard name per company
# The candidate's CURRENT COMPANY (the PENDING sheet's PREVIOUS COMPANY DETAIL > CURRENT COMPANY > NAME) is typed free text. 23-Dec-2026
# (V64150: "in company there are multiple names of one company, so group them and use the company standard name"; brand level - the
# user's choice: Reliance Trends / Smart Bazaar / Zudio / Westside / Pantaloons stay separate brands, only one brand's spellings merge):
#   1. cleaned: upper case, punctuation out, PVT / PRIVATE / LTD / LIMITED / LLP / INC / CO words out, spaces collapsed, and a note typed
#      into the name cut off ("VISHAL MEGA MART ROLE LISTED THROUGH DEC 2025", "... AS STATED")
#   2. the FIRST rule below whose pattern is found in the cleaned name gives the standard name (so a brand comes before its parent's
#      catch-all, e.g. "PANTALOONS ADITYA BIRLA FASHION" = PANTALOONS); no rule = the cleaned name as it is.
# Built from the 1,099 names in IT_CANDIDATES on 23-Dec-2026; a new spelling of a listed brand needs its pattern widened here.
_BRANDS = [
    # Vishal Mega Mart (its company was Airplaza Retail Holdings) - first: "AIRPLAZA ... SWIGGY INSTAMART BOTH LISTED"
    (r"\bVISHAL ?M(EGA|AGA|EAG|EGHA) ?MART|\bAIR ?PLAZA\b", "VISHAL MEGA MART"),
    # Reliance Retail brands, then Reliance Retail itself
    (r"\bSMART POINT\b", "RELIANCE SMART POINT"),
    (r"\bSMART BAZAA?R\b|\bRELIANCE( RETAIL)? SMART\b|\bSMART RELIANCE\b", "RELIANCE SMART BAZAAR"),
    (r"\bTRE?NDS\b.*\bREL(IA|AI)NCE\b|\bREL(IA|AI)NCE\b.*\bTRE?NDS\b", "RELIANCE TRENDS"),
    (r"\bRELIANCE DIGITAL\b", "RELIANCE DIGITAL"),
    (r"\bJIO ?MART\b", "JIOMART"),
    (r"\bRELIANCE JIO\b|^JIO$", "RELIANCE JIO"),
    (r"\bFASHION FACTORY\b", "RELIANCE FASHION FACTORY"),
    (r"\bRELIANCE JEWELS\b", "RELIANCE JEWELS"),
    (r"\bAJIO\b", "AJIO"),
    (r"\bVISION EXPRESS\b", "VISION EXPRESS"),
    (r"\bCLOVIA\b", "CLOVIA"),
    (r"\bAZORTE\b", "AZORTE"),
    (r"\bGAP\b", "GAP"),
    (r"\bMARKS & SPENCER\b", "MARKS & SPENCER"),
    (r"\bMOTHERCARE\b", "MOTHERCARE"),
    (r"\bJOHN PLAYERS\b", "JOHN PLAYERS"),
    (r"\bPERFORMAX\b", "PERFORMAX"),
    (r"^REL(IA|AI)NCE( RELIANCE)?( RETAILS?)?( INDIA| COMPANY| INDUSTRIES)?$|\b3PL OF RELIANCE RETAIL\b|^RELIANCERETAIL", "RELIANCE RETAIL"),
    # Tata / Trent
    (r"\bZUDIO\b", "ZUDIO"),
    (r"\bWEST ?SIDE\b", "WESTSIDE"),
    (r"\bCROMA\b|\bINFINITI?Y? RETAIL\b", "CROMA"),
    (r"\b1 ?MG\b", "TATA 1MG"),
    (r"\bCARATLANE\b", "CARATLANE"),
    (r"\bSTARBUCKS\b", "TATA STARBUCKS"),
    (r"\bBIG ?BASKET\b", "BIGBASKET"),
    # Aditya Birla brands, then the companies
    (r"\bPANTALOONS\b", "PANTALOONS"),
    (r"\bALLEN SOLLY\b", "ALLEN SOLLY"),
    (r"\bPETER ENGLAND\b", "PETER ENGLAND"),
    (r"\bLOUIS PHILIPPE\b", "LOUIS PHILIPPE"),
    (r"\bVAN HEUSEN\b", "VAN HEUSEN"),
    (r"\bOWND\b", "OWND"),
    (r"\bTASVA\b", "TASVA"),
    (r"\bBEWAKOOF\b", "BEWAKOOF"),
    (r"\bADITYA BIRLA LIFE ?STYLE BRANDS?\b", "ADITYA BIRLA LIFESTYLE BRANDS (ABLBL)"),
    (r"\bADITYA BIRLA FASHION\b|^ABFRL$", "ADITYA BIRLA FASHION & RETAIL (ABFRL)"),
    (r"^ADITYA BIRLA( GROUP)?$", "ADITYA BIRLA GROUP"),
    (r"^ADITYA VISION\b", "ADITYA VISION"),
    # quick commerce / e-commerce
    (r"\bBLINK ?IT\b|\bBLINK E? ?COMMERCE\b", "BLINKIT"),
    (r"\bFLIPKART MINUTES\b", "FLIPKART MINUTES"),
    (r"\bINSTAKART\b|^FLIPKART\b", "FLIPKART"),
    (r"\bINSTAMART\b|^SWIGGY\b", "SWIGGY INSTAMART"),
    (r"\bFIRST ?CRY\b|\bBRAINBE+SS?\b|^DIGITAL AGE\b", "FIRSTCRY"),
    (r"\bLENSKARTS?\b|\bDEALS ?KART\b", "LENSKART"),
    (r"\bNYKAA\b", "NYKAA"),
    (r"\bPAYTM\b", "PAYTM"),
    (r"\bSHADOWFAX\b", "SHADOWFAX"),
    # value retail / supermarkets
    (r"^V ?MART\b|\bUNLIMITED V MART\b", "V MART"),
    (r"^V BAZZ?AA?R\b", "V BAZAAR"),
    (r"^V2\b", "V2 RETAIL"),
    (r"\bSTYLE BAA?ZAA?R\b|\bBAA?ZAA?R STYLE\b|^BAA?ZAA?R RETAIL\b", "STYLE BAAZAR"),
    (r"^BAAZAR KOLKATA\b", "BAAZAR KOLKATA"),
    (r"\bCITY ?KART\b", "CITYKART"),
    (r"\bMETRO RETAIL\b|\bM ?BAAZAR\b", "METRO RETAIL (M BAZAAR)"),
    (r"\bMETRO (CASH|WHOLESALE)\b", "METRO CASH & CARRY"),
    (r"^MORE\b", "MORE RETAIL"),
    (r"\bD ?MART\b|\bAVENUE SUPERMARTS?\b", "DMART"),
    (r"\bMR D ?I ?Y\b|\bDUA LIMA\b", "MR DIY"),
    (r"\bS(H)?UBHAM K ?MART\b", "SHUBHAM K MART"),
    (r"\bAPNA ?MART\b", "APNA MART"),
    (r"\bMARKET ?(99|NINETY NINE)\b", "MARKET 99"),
    (r"\bSUVIDHA SUPER ?MARKET\b", "SUVIDHA SUPERMARKET"),
    (r"\bCOSMO BAZAAR\b", "COSMO BAZAAR"),
    (r"\bKPN (FARM )?FRESH\b", "KPN FRESH"),
    (r"\bYATRIKART\b", "YATRIKART"),
    (r"\bCOCOCART\b", "COCOCART"),
    # Landmark group
    (r"^MAX (FASHIONS?|A UNIT|LIFESTYLE|RETAIL)\b|\bMAX RETAIL DIVISION\b", "MAX FASHION"),
    (r"\bEASY ?BUY\b", "EASYBUY"),
    (r"\bHOME CENTRE\b", "HOME CENTRE"),
    (r"^LIFESTYLE\b", "LIFESTYLE"),
    # fashion / footwear / other brands
    (r"\bSHOPPERS? S? ?STOP\b", "SHOPPERS STOP"),
    (r"\bGO COLOU?RS?\b|\bGO FASHION\b", "GO COLORS"),
    (r"\bCANTABIL\b", "CANTABIL"),
    (r"\bJOCKEY\b", "JOCKEY"),
    (r"\bHUSH PUPPIES\b", "HUSH PUPPIES"),
    (r"^BATA\b", "BATA INDIA"),
    (r"\bRED ?TAPE?\b", "REDTAPE"),
    (r"\bRELAXO\b", "RELAXO"),
    (r"^CAMPUS\b", "CAMPUS"),
    (r"\bMEBAZ\b", "MEBAZ"),
    (r"\bMANA?YAVAR\b|\bVEDANT FASHIONS?\b", "MANYAVAR"),
    (r"\bRAYMONDS?\b", "RAYMOND"),
    (r"\bTITAN EYE\b", "TITAN EYEPLUS"),
    (r"\bTITAN WORLD\b", "TITAN WORLD"),
    (r"^TITAN\b", "TITAN COMPANY"),
    (r"\bU ?S POLO\b", "US POLO ASSN"),
    (r"\bBENETTON\b", "UNITED COLORS OF BENETTON"),
    (r"\bSOCH\b", "SOCH"),
    (r"^BIBA\b", "BIBA"),
    (r"\bBLUE ?STONE\b", "BLUESTONE"),
    (r"^KIAASA\b", "KIAASA"),
    (r"^BEING HUMAN\b", "BEING HUMAN"),
    (r"^BESTSELLER\b", "BESTSELLER"),
    (r"^OCTAVE\b", "OCTAVE"),
    (r"^SPYKAR\b", "SPYKAR"),
    (r"^SKECHERS\b", "SKECHERS"),
    (r"^ADIDAS\b", "ADIDAS"),
    (r"^COLUMBIA\b", "COLUMBIA"),
    (r"^DECATHLON\b", "DECATHLON"),
    (r"^LEVI ?S\b", "LEVI'S"),
    (r"^BLACKBERRYS\b", "BLACKBERRYS"),
    (r"^MONTEIL\b", "MONTEIL"),
    (r"^ROSSO BRUNELLO\b", "ROSSO BRUNELLO"),
    (r"^AJANTA FOOTCARE\b", "AJANTA FOOTCARE"),
    (r"\bMANGLA APPARELS\b", "MANGLA APPARELS"),
    (r"^KASAM FASHION", "KASAM FASHION"),
    (r"^TYNIMO\b", "TYNIMO"),
    (r"^LAKSHITA\b", "LAKSHITA"),
    (r"^GIVA\b", "GIVA"),
    (r"^SWAROVSKI\b", "SWAROVSKI"),
    (r"^KAMAL WATCH", "KAMAL WATCH"),
    (r"^LOTUS\b", "LOTUS ELECTRONICS"),
    (r"^IMAGINE APPLE STORE\b", "IMAGINE APPLE STORE"),
    (r"^WAKEFIT\b", "WAKEFIT"),
    (r"^DUROFLEX\b", "DUROFLEX"),
    (r"\bOLA ELECTRIC\b", "OLA ELECTRIC"),
    (r"\bJUBILANT\b|\bDOMINO S\b", "JUBILANT FOODWORKS"),
    (r"^LENEXIS FOODWORKS?\b", "LENEXIS FOODWORKS"),
    (r"^BURGER SINGH\b", "BURGER SINGH"),
    (r"^PVR\b", "PVR INOX"),
    (r"^DR AGARWALS?\b", "DR AGARWAL'S EYE HOSPITAL"),
    (r"^CBM RETAILS?\b", "CBM RETAIL"),
    (r"^LAL RETAIL VENTURES?\b", "LAL RETAIL VENTURES"),
    (r"^MAGSON RETAIL\b", "MAGSON RETAIL"),
    (r"^SWEET DREAMS\b", "SWEET DREAMS"),
    (r"^AMARTEX\b", "AMARTEX"),
    (r"^AURELIA\b", "AURELIA"),
    (r"^ZOUK\b", "ZOUK"),
]
# a note typed into the name, cut off
_NOTES = r" (AS STATED|STATED AS|LISTED|LATEST LISTED|MOST RECENT|ROLE|RESUME|PROFILE|EMPLOYMENT|CURRENT ROLE|DATES?) .*$| (AS STATED|LISTED)$"


def _lit(s):
    """a Python regex / text -> a Snowflake string literal (backslashes and quotes doubled)."""
    return "'" + s.replace("\\", "\\\\").replace("'", "''") + "'"


def _company_cands():
    """IT_CANDIDATES + COMPANY_STD, the candidate's current company under its standard name ((BLANK) when not given)."""
    clean = ("TRIM(REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(UPPER(c0.PREV_COMPANIES[0]:name::STRING),"
             " '[^A-Z0-9& ]', ' '), '\\\\b(PVT|PRIVATE|LTD|LIMITED|LLP|INC|CO)\\\\b', ' '), '\\\\s+', ' '), %s, ''))" % _lit(_NOTES))
    std = " ".join("WHEN REGEXP_INSTR(c1.CN, %s) > 0 THEN %s" % (_lit(p), _lit(n)) for p, n in _BRANDS)
    # a name typed with no spaces that IS a standard name ("APNAMART", "RELIANCERETAIL" after LIMITED is cut) - exact only, so
    # "SHREE LIFESTYLE" never becomes LIFESTYLE
    glued = {}
    for _p, n in _BRANDS:
        glued.setdefault(re.sub(r"[^A-Z0-9]", "", n), n)
    std += " " + " ".join("WHEN REPLACE(c1.CN, ' ', '') = %s THEN %s" % (_lit(k), _lit(n)) for k, n in glued.items())
    return ("(SELECT c1.*, COALESCE(NULLIF(CASE %s ELSE c1.CN END, ''), '(BLANK)') AS COMPANY_STD"
            " FROM (SELECT c0.*, %s AS CN FROM %sIT_CANDIDATES c0) c1)" % (std, clean, RH))


def _dash_rows(group, cands=None, having=None):
    """G + M0..M23 (the _dash_parts counts) per group; having = the rows kept (default: an interview this month)."""
    parts = _dash_parts()
    base = ("SELECT " + group + " AS G, s.STAGE, UPPER(s.RESULT) R,"
            " COALESCE(s.ACT_DATE, s.RESULT_ON) = CURRENT_DATE() AS TD,"
            " COALESCE(s.ACT_DATE, s.RESULT_ON) BETWEEN DATE_TRUNC('month', CURRENT_DATE()) AND CURRENT_DATE() AS MTD"
            " FROM %sIT_STAGES s JOIN %s c ON c.ID = s.CANDIDATE_ID WHERE s.STAGE IN ('int1', 'int2', 'int3')"
            " AND COALESCE(s.ACT_DATE, s.RESULT_ON) IS NOT NULL AND UPPER(s.RESULT) <> 'NOT REQUIRED'"
            % (RH, cands or RH + "IT_CANDIDATES"))   # INT-3 skipped
    agg = ", ".join("COUNT_IF(%s) AS M%d" % (x, i) for i, (_l, _r, _p, x) in enumerate(parts))
    # states with an interview this month (each round's MTD column: 8 columns a round, MTD second)
    having = having or " + ".join("M%d" % (8 * i + 1) for i in range(len(_ROUNDS))) + " > 0"
    return "SELECT G, %s FROM (%s) GROUP BY G HAVING %s" % (agg, base, having)


def _dash_sql(group="COALESCE(NULLIF(UPPER(TRIM(c.STATE)), ''), '(BLANK)')", alias="da", cands=None):
    """HR RECRUITMENT DASHBOARD (state wise); CURRENT COMPANY (group c.COMPANY_STD over cands=_company_cands())."""
    n = len(_dash_parts())
    return _wrap(_dash_rows(group, cands), "G = '(BLANK)', M1 DESC, G", ["G"] + ["M%d" % i for i in range(n)],
                 [None] + ["SUM(M%d)" % i for i in range(n)], alias)


# ---------------------------------------------------------------- CURRENT COMPANY GAP (23-Dec-2026)
# V64150: "the current company report as a gap report ... the percentage of selected, rejected, hold from total MTD and TD for
# INT-1, 2, 3; detailed report and one-liner dashboard of gap". The gap (user's choice): a company with a REJECTED or HOLD interview
# in any of the 3 rounds this month. Summary GAP_COMP: per round the interviews TD / MTD (the total) and SELECTED / REJECTED / HOLD
# as a % of it; the counts behind the % are hidden columns ("omit"), so a filtered SUB TOTAL / card recomputes the % ("ratio").
# Detail GAP_COMP_DET: those rejected / hold interviews of this month, one row each.
_GTOP = "CURRENT COMPANY GAP · % OF TOTAL INTERVIEWS"
_GRES = [("SELECTED", 2, None), ("REJECTED", 4, [["gt", 0, "bad"]]), ("HOLD", 6, [["gt", 0, "warn"]])]
# the one liner's 8 cards: (round index, result or None, period)
_GTILES = {(0, None, "MTD"): "INT-1 INTERVIEWS · MTD", (0, "SELECTED", "MTD"): "INT-1 SELECTED % · MTD",
           (0, "REJECTED", "MTD"): "INT-1 REJECTED % · MTD", (0, "HOLD", "MTD"): "INT-1 HOLD % · MTD",
           (1, "REJECTED", "MTD"): "INT-2 REJECTED % · MTD", (1, "HOLD", "MTD"): "INT-2 HOLD % · MTD",
           (2, "REJECTED", "MTD"): "INT-3 REJECTED % · MTD", (2, "HOLD", "MTD"): "INT-3 HOLD % · MTD"}


def _gap_layout():
    """[(column, row SQL, TOTAL row SQL)]: S.NO., CURRENT COMPANY, per round INTERVIEWS TD / MTD + the 3 results' % TD / MTD, then
    the hidden counts (M<8r+k>, k: 2/3 SELECTED, 4/5 REJECTED, 6/7 HOLD TD/MTD)."""
    out = [(_c("S.NO.", cw=60, al="c", bg=AMB), None, None), (_c("CURRENT COMPANY", cw=230, bg=AMB), "G", None)]
    hidden = []
    for r, (_k, lab) in enumerate(_ROUNDS):
        for j, per in enumerate(("TD", "MTD")):
            t = 8 * r + j
            kw = {"tile": _GTILES[(r, None, per)]} if (r, None, per) in _GTILES else {}
            out.append((_c(per, "num", [_GTOP, lab, "INTERVIEWS"], [GRY, BLU, AMB], bg=AMB, cw=62, al="c", **kw),
                        "M%d" % t, "SUM(M%d)" % t))
        for res, k, rules in _GRES:
            for j, per in enumerate(("TD", "MTD")):
                m, t = 8 * r + k + j, 8 * r + j
                kw = {"tile": _GTILES[(r, res, per)]} if (r, res, per) in _GTILES else {}
                if rules:
                    kw["rules"] = rules
                pc = _c(per, "pct", [_GTOP, lab, res + " %"], [GRY, BLU, AMB], bg=AMB, cw=62, al="c", **kw)
                cnt = _c(per, "num", [_GTOP, lab, res], [GRY, BLU, AMB], bg=AMB, cw=62, al="c", omit=True)
                pc["_ratio"] = (cnt, out[2 + 8 * r + j][0])   # set to column codes after _number
                out.append((pc, "M%d / NULLIF(M%d, 0)" % (m, t), "SUM(M%d) / NULLIF(SUM(M%d), 0)" % (m, t)))
                hidden.append((cnt, "M%d" % m, "SUM(M%d)" % m))
    out += hidden
    _number([c for c, _x, _t in out])
    for c, _x, _t in out:
        if "_ratio" in c:
            a, b = c.pop("_ratio")
            c["ratio"] = [a["col"], b["col"]]
    return out


def _gap_cols():
    return [c for c, _x, _t in _gap_layout()]


def _gap_sql():
    lay = _gap_layout()
    rh = " + ".join("M%d + M%d" % (8 * r + 5, 8 * r + 7) for r in range(len(_ROUNDS)))   # rejected + hold MTD, every round
    rows = _dash_rows("c.COMPANY_STD", _company_cands(), rh + " > 0")
    return _wrap(rows, "G = '(BLANK)', %s DESC, G" % rh, [x for _c2, x, _t in lay[1:]], [t for _c2, _x, t in lay[1:]], "gc")


def _gapd_spec():
    return [(_c("S.NO.", cw=55, al="c"), None),
            (_c("CURRENT COMPANY", cw=200), "c.COMPANY_STD"),
            (_c("COMPANY (AS TYPED)", cw=200), "NULLIF(TRIM(c.PREV_COMPANIES[0]:name::STRING), '')"),
            (_c("APPLICANT NM", cw=160), "UPPER(c.NAME)"),
            (_c("STATE", cw=120), "UPPER(c.STATE)"),
            (_c("LOC.", cw=130), "c.LOCATION"),
            (_c("APPLIED FOR", cw=85, al="c"), "UPPER(c.APPLIED_FOR)"),
            (_c("ROUND", cw=70, al="c"), "DECODE(s.STAGE, 'int1', 'INT-1', 'int2', 'INT-2', 'INT-3')"),
            (_c("INTERVIEW DATE", cw=105, al="c"), _dt("COALESCE(s.ACT_DATE, s.RESULT_ON)")),
            (_c("RESULT", cw=90, al="c", rules=DONE_RULES), "UPPER(s.RESULT)"),
            (_c("INTERVIEWER", cw=150), "s.OWNER"),
            (_c("INTERVIEWER DESGN.", cw=110), "s.OWNER_DESG"),
            (_c("REMARKS", cw=260), "COALESCE(NULLIF(TRIM(s.REMARKS), ''), s.REASON)"),
            (_c("CANDIDATE STATUS", cw=110, al="c"), "UPPER(c.STATUS)")]


def _gapd_cols():
    return _number([c for c, _x in _gapd_spec()])


def _gapd_sql():
    exprs = [x for _c2, x in _gapd_spec()[1:]]
    sel = ", ".join("%s AS X%d" % (x, i) for i, x in enumerate(exprs))
    rows = ("SELECT %s, c.COMPANY_STD AS O1, COALESCE(s.ACT_DATE, s.RESULT_ON) AS O2, s.STAGE AS O3 FROM %sIT_STAGES s JOIN %s c"
            " ON c.ID = s.CANDIDATE_ID WHERE s.STAGE IN ('int1', 'int2', 'int3') AND UPPER(s.RESULT) IN ('REJECTED', 'HOLD')"
            " AND COALESCE(s.ACT_DATE, s.RESULT_ON) BETWEEN DATE_TRUNC('month', CURRENT_DATE()) AND CURRENT_DATE()"
            % (sel, RH, _company_cands()))
    return _wrap(rows, "O1 = '(BLANK)', O1, O2 DESC, O3", ["X%d" % i for i in range(len(exprs))], None, "gd")


# ---------------------------------------------------------------- the one liners' own lists (31-Dec-2026, V64150: a filter button, and a click
# on a chart "should show the details of that"). Two sheets with no tab ("hidden"), one row per candidate and stage:
#   STAGES   every stage row the ALL OVER SUMMARY counts, with the flags its charts count by (interview TD / MTD, handover date)
#   GAP_INT  every interview TD / MTD of the companies in the gap, with CURRENT COMPANY GAP's own columns hidden on each
_ACT = "COALESCE(s.ACT_DATE, s.RESULT_ON)"
_STG = "DECODE(s.STAGE, %s)" % ", ".join("'%s', '%s'" % (k, nm) for k, nm, _o in _STAGES)
_RGRP = "CASE %s END" % " ".join("WHEN %s THEN '%s'" % (x.replace("R ", "UPPER(s.RESULT) ", 1), n) for n, x in _RES)


def _stg_spec():
    return [(_c("S.NO.", cw=55, al="c"), None),
            (_c("STAGE", cw=90, al="c", ol=True), _STG), (_c("RESULT", cw=90, al="c", rules=DONE_RULES), "UPPER(s.RESULT)"),
            (_c("APPLICANT NM", cw=160), "UPPER(c.NAME)"), (_c("CURRENT COMPANY", cw=200), "c.COMPANY_STD"),
            (_c("STATE", cw=120), "COALESCE(NULLIF(UPPER(TRIM(c.STATE)), ''), '(BLANK)')"), (_c("LOC.", cw=130), "c.LOCATION"),
            (_c("ACCOUNTABLE", cw=95), "c.ACCOUNTABLE"), (_c("SOURCE", cw=130), "UPPER(c.SOURCE)"),
            (_c("APPLIED FOR", cw=85, al="c"), "UPPER(c.APPLIED_FOR)"),
            (_c("HANDOVER DATE", cw=105, al="c"), _dt("s.BGT_DATE")), (_c("INTERVIEW DATE", cw=105, al="c"), _dt(_ACT)),
            (_c("HANDOVER TO", cw=150), "COALESCE(NULLIF(UPPER(TRIM(s.OWNER)), ''), 'NOT ASSIGNED YET')"),
            (_c("REMARKS", cw=260), "COALESCE(NULLIF(TRIM(s.REMARKS), ''), s.REASON)"),
            (_c("CANDIDATE STATUS", cw=110, al="c"), "UPPER(c.STATUS)"),
            (_c("ROUND", omit=True), "DECODE(s.STAGE, 'int1', 'INT-1', 'int2', 'INT-2', 'int3', 'INT-3')"),
            (_c("GROUP", omit=True), _RGRP),
            (_c("INT_MTD", omit=True), "IFF(s.STAGE IN ('int1', 'int2', 'int3') AND UPPER(s.RESULT) <> 'NOT REQUIRED' AND %s BETWEEN"
                                       " DATE_TRUNC('month', CURRENT_DATE()) AND CURRENT_DATE(), 'Y', 'N')" % _ACT)] + \
           [(_c(n, "num", ["TD"], omit=True, ol=True), "IFF(%s = '%s', 1, 0)" % (_RGRP, n)) for n, _x in _RES]


def _stg_sql():
    spec = _stg_spec()[1:]
    rows = ("SELECT %s, s.BGT_DATE AS O1, s.STAGE AS O2 FROM %sIT_STAGES s LEFT JOIN %s c ON c.ID = s.CANDIDATE_ID WHERE s.STAGE IN (%s)"
            % (", ".join("%s AS X%d" % (x, i) for i, (_c2, x) in enumerate(spec)), RH, _company_cands(),
               ", ".join("'%s'" % k for k, _n, _o in _STAGES)))
    return _wrap(rows, "O1 DESC NULLS LAST, X2, O2", ["X%d" % i for i in range(len(spec))], None, "st")


def _gint_spec():
    """The interview's own columns, then CURRENT COMPANY GAP's: a count = 1 / 0, a % = 1 / 0 on the interviews it is taken of (avg)."""
    out = [(c, x) for c, x in _gapd_spec()]
    out.append((_c("CURRENT COMPANY", omit=True, ol=True), "c.COMPANY_STD"))
    part = ["s.STAGE = '%s' AND %s" % (k, "%s = CURRENT_DATE()" % _ACT if per == "TD" else "TRUE") for k, _l in _ROUNDS for per in ("TD", "MTD")]
    for c, x, _t in _gap_layout()[2:]:
        r = [lab for _k, lab in _ROUNDS].index(c["groups"][1])
        base, res = part[2 * r + (c["name"] == "MTD")], c["groups"][2].replace(" %", "")
        cond = base if res == "INTERVIEWS" else "%s AND UPPER(s.RESULT) = '%s'" % (base, res)
        kw = {"agg": "avg"} if c["fmt"] == "pct" else {}
        out.append((_c(c["name"], c["fmt"], c["groups"], omit=True, ol=True, **kw),
                    "IFF(%s, IFF(%s, 1, 0), NULL)" % (base, cond) if kw else "IFF(%s, 1, 0)" % cond))
    return out


def _gint_sql():
    spec = _gint_spec()[1:]
    rows = ("SELECT %s, c.COMPANY_STD AS O1, %s AS O2, s.STAGE AS O3 FROM %sIT_STAGES s JOIN %s c ON c.ID = s.CANDIDATE_ID"
            " WHERE s.STAGE IN ('int1', 'int2', 'int3') AND UPPER(s.RESULT) <> 'NOT REQUIRED'"
            " AND %s BETWEEN DATE_TRUNC('month', CURRENT_DATE()) AND CURRENT_DATE()"
            " QUALIFY MAX(IFF(UPPER(s.RESULT) IN ('REJECTED', 'HOLD'), 1, 0)) OVER (PARTITION BY c.COMPANY_STD) = 1"
            % (", ".join("%s AS X%d" % (x, i) for i, (_c2, x) in enumerate(spec)), _ACT, RH, _company_cands(), _ACT))
    return _wrap(rows, "O1 = '(BLANK)', O1, O2 DESC, O3", ["X%d" % i for i in range(len(spec))], None, "gi")


# ---------------------------------------------------------------- INTERVIEW SUMMARY (day wise handover)
_IS = [("NO. OF CV", "COUNT(*)"), ("INTERVIEW PENDING", "COUNT_IF(R = 'PENDING')"), ("SELECTED", "COUNT_IF(R = 'SELECTED')"),
       ("REJECTED", "COUNT_IF(R = 'REJECTED')"), ("HOLD", "COUNT_IF(R = 'HOLD')")]
_ISG = "INTERVIEW SUMMARY DAY WISE"


def _is_cols():
    cols = [_c("S.NO.", cw=60, al="c"), _c("HANDOVER DATE", "text", [_ISG], [YEL], cw=110, al="c"),
            _c("ROUND", "text", [_ISG], [YEL], cw=70, al="c"), _c("HANDOVER TO", "text", [_ISG], [YEL], cw=190)]
    cols += [_c(n, "num", [_ISG], [YEL], cw=95, al="c", **({"rules": [["gt", 0, "bad"]]} if n == "INTERVIEW PENDING" else {}))
             for n, _x in _IS]
    return _number(cols)


def _is_sql():
    rows = ("SELECT s.BGT_DATE D, DECODE(s.STAGE, 'int1', 'INT-1', 'int2', 'INT-2', 'INT-3') RND, COALESCE(NULLIF(UPPER(TRIM(s.OWNER)), ''),"
            " 'NOT ASSIGNED YET') TOW, %s FROM (SELECT *, UPPER(RESULT) R FROM %sIT_STAGES WHERE STAGE IN ('int1', 'int2', 'int3')"
            " AND BGT_DATE IS NOT NULL) s GROUP BY 1, 2, 3" % (", ".join("%s AS V%d" % (x, i) for i, (_n, x) in enumerate(_IS)), RH))
    return _wrap(rows, "D DESC, RND, TOW", ["TO_VARCHAR(D, 'DD-Mon-YYYY')", "RND", "TOW"] + ["V%d" % i for i in range(len(_IS))],
                 [None, None, None] + ["SUM(V%d)" % i for i in range(len(_IS))], "isu")


# ---------------------------------------------------------------- PENDING (the candidate sheet)
P1, P2, P3, P4 = "PART-1 (SCREENING)", "PART-2 (INTERVIEW-1)", "PART-3 (INTERVIEW-2)", "PART-4 (INTERVIEW-3)"
PCD, APD = "PREVIOUS COMPANY DETAIL", "APPLICANT DETAIL"
SCORES = [("floor", "FLOOR EXPERIENCE (DPN/VISUAL MERCHANDISING)", 20), ("sop", "STORE OPERATION- & SOP COMPLIANCE", 20),
          ("sales", "SALE TARGET ACHIEVEMENT & BUSINESS GROWTH INITIATIVE", 10), ("team", "TEAM HANDLING- ( MANPOWER PLANNING)", 10),
          ("stock", "STOCK MANAGEMENT- ( SHRINKAGE )", 10), ("complaints", "CUSTOMER COMPLAINTS & TEAM CONFLICT HANDLING", 10),
          ("tenure", "AVG. JOB-TENURE ( NO. OF JOB SWICHED IN LAST 5 YR. )", 5), ("newstore", "NEW STORE OPEN READINESS/ LOC FLEXIBILITY", 5),
          ("excel", "EXCEL/SAP", 5), ("comm", "COMMUNICATION", 5)]


def _dt(x):
    return "TO_VARCHAR(%s, 'DD-Mon-YYYY')" % x


# the Excel's AGING: the current round's ACT - BGT date, or today - BGT while it is open
AGING = ("CASE c.CURRENT_STAGE WHEN 'int1' THEN DATEDIFF('day', s1.BGT_DATE, COALESCE(s1.ACT_DATE, CURRENT_DATE()))"
         " WHEN 'int2' THEN DATEDIFF('day', s2.BGT_DATE, COALESCE(s2.ACT_DATE, CURRENT_DATE()))"
         " WHEN 'int3' THEN DATEDIFF('day', s3.BGT_DATE, COALESCE(s3.ACT_DATE, CURRENT_DATE())) END")


_STAGE_NM = "DECODE(c.CURRENT_STAGE, 'int1', 'INT-1', 'int2', 'INT-2', 'int3', 'INT-3', UPPER(c.CURRENT_STAGE))"


def _pend_spec(stat):
    """[(column, SQL)] in the Excel's order (contacts / resume / recording and the columns with no source left out).
    stat = the sheet's column 19: (heading, SQL) - PENDING / documentation 'FINAL STATUS (PENDING)', the other sheets 'STATUS'."""
    T = "text"
    out = [(_c("S.NO.", cw=55, al="c"), None),
           (_c("ACCOUNTABLE", cw=95), "c.ACCOUNTABLE"), (_c("LOC.CODE", cw=75, al="c"), "c.LOC_CODE"), (_c("LOC.", cw=130), "c.LOCATION"),
           (_c("STATE", cw=120), "UPPER(c.STATE)"), (_c("SUB-DEPT.", cw=95), "c.SUB_DEPT"),
           (_c("REQUISITION GIVEN BY", cw=110), "c.REQUISITION_BY"), (_c("APPLICANT NM", cw=160), "UPPER(c.NAME)"),
           (_c("SOURCE", cw=130), "UPPER(c.SOURCE)"),
           (_c("NAME", T, ["", "", "REFERED BY"], [OR4, OR4, OR4], cw=110), "c.REFERRED_BY_NAME"),
           (_c("E-CODE", T, ["", "", "REFERED BY"], [OR4, OR4, OR4], cw=75, al="c"), "c.REFERRED_BY_ECODE"),
           (_c("APPLIED FOR", T, ["", "DESGN."], [OR4, YEL], cw=85, al="c"), "UPPER(c.APPLIED_FOR)"),
           (_c("SELECTED FOR", T, ["", "DESGN."], [OR4, YEL], cw=85, al="c"), "UPPER(c.SELECTED_FOR)"),
           (_c(stat[0], cw=125, al="c", rules=[["eq", "HOLD", "warn"]]), stat[1]),
           (_c("AGING", "num", cw=60, al="c"), AGING),
           (_c("HR REMARKS"), "NULLIF(TRIM(REGEXP_REPLACE(c.HR_REMARKS, ';?\\\\s*Resume file:[^;]*', '')), '')")]
    for i, lab in ((3, "P-COMPANY-3"), (2, "P-COMPANY-2"), (1, "P-COMPANY-1"), (0, "CURRENT COMPANY")):
        pc = "c.PREV_COMPANIES[%d]" % i
        out += [(_c("NAME", T, [PCD, lab], [OR4, OR4], cw=150), "NULLIF(%s:name::STRING, '')" % pc),
                (_c("DESIG.", T, [PCD, lab], [OR4, OR4], cw=100), "NULLIF(%s:desig::STRING, '')" % pc),
                (_c("YEARS", "num", [PCD, lab, "TENURE"], [OR4, OR4, YEL], cw=55, al="c"), "%s:years::FLOAT" % pc),
                (_c("MONTH", "num", [PCD, lab, "TENURE"], [OR4, OR4, YEL], cw=55, al="c"), "%s:months::FLOAT" % pc)]
    out += [(_c("AGE", "num", ["", APD], [OR4, YEL], cw=50, al="c"), "c.AGE"),
            (_c("NOTICE PERIOD", T, ["", APD], [OR4, YEL], cw=90), "c.NOTICE_PERIOD"),
            (_c("CURRENT LOCATION", T, ["", APD], [OR4, YEL], cw=120), "UPPER(c.CURRENT_LOCATION)"),
            (_c("CURRENT CTC", "num", ["", APD, "CTC"], [OR4, YEL, GRN], cw=85), "c.CURRENT_CTC"),
            (_c("INHAND", "num", ["", APD, "CTC"], [OR4, YEL, GRN], cw=75), "c.INHAND"),
            (_c("EXPECTED CTC", "num", ["", APD, "CTC"], [OR4, YEL, GRN], cw=85), "c.EXPECTED_CTC"),
            (_c("TOTAL EXP", "num", ["", APD, "EXPERIENCE"], [OR4, YEL, GRN], cw=65, al="c"), "c.TOTAL_EXP"),
            (_c("AVG. TENURE (LAST 5 YRS.)", "num", ["", APD, "EXPERIENCE"], [OR4, YEL, GRN], cw=115, al="c"), "c.AVG_TENURE"),
            (_c("EXP IN RETAIL", "num", ["", APD, "EXPERIENCE"], [OR4, YEL, GRN], cw=70, al="c"), "c.RETAIL_EXP"),
            (_c("RETAIL EXP. TYPE", T, ["", APD, "EXPERIENCE"], [OR4, YEL, GRN], cw=95), "c.RETAIL_EXP_TYPE"),
            (_c("HIGHEST EDUCATION", T, ["", APD], [OR4, YEL], cw=110), "UPPER(c.EDUCATION)"),
            (_c("UNIVERSITY/COLLEGE", T, ["", APD], [OR4, YEL], cw=180), "c.UNIVERSITY")]
    sc = [YEL, OR4]
    out += [(_c("DATE", T, [P1, "SCREEING"], sc, cw=95, al="c"), _dt("s0.ACT_DATE")),
            (_c("NM", T, [P1, "SCREEING"], sc, cw=90), "COALESCE(s0.OWNER, s0.DATA:screened_by::STRING)"),
            (_c("STATUS", T, [P1, "SCREEING"], sc, cw=95, al="c", rules=DONE_RULES), "UPPER(s0.RESULT)"),
            (_c("REMARKS", T, [P1, "SCREEING"], sc), "COALESCE(s0.DATA:ai_remarks::STRING, s0.RMK)"),
            (_c("ATS SCORE", "num", [P1], [YEL], bg=YEL, cw=60, al="c"), "s0.DATA:ats_score::FLOAT"),
            (_c("BGT DT", T, [P2, "INTERVIEW-1"], sc, cw=95, al="c"), _dt("s1.BGT_DATE")),
            (_c("ACT DT", T, [P2, "INTERVIEW-1"], sc, cw=95, al="c"), _dt("s1.ACT_DATE")),
            (_c("NM", T, [P2, "INTERVIEW-1"], sc, cw=110), "s1.OWNER"),
            (_c("DESGN.", T, [P2, "INTERVIEW-1"], sc, cw=80), "s1.OWNER_DESG"),
            (_c("STATUS", T, [P2, "INTERVIEW-1"], sc, cw=90, al="c", rules=DONE_RULES), "UPPER(s1.RESULT)"),
            (_c("AI MARKS", "num", [P2, "INTERVIEW-1"], sc, cw=60, al="c"), "s1.DATA:ai_marks::FLOAT"),
            (_c("REMARKS", T, [P2, "INTERVIEW-1"], sc), "s1.RMK")]
    for p, lab, a in ((P3, "INTERVIEW-2", "s2"), (P4, "INTERVIEW-3", "s3")):
        out += [(_c("BGT DT", T, [p, lab], sc, cw=95, al="c"), _dt(a + ".BGT_DATE")),
                (_c("ACT DT", T, [p, lab], sc, cw=95, al="c"), _dt(a + ".ACT_DATE")),
                (_c("NM", T, [p, lab], sc, cw=130), a + ".OWNER"),
                (_c("INTVER/DESIG", T, [p, lab], sc, cw=110), a + ".OWNER_DESG"),
                (_c("STATUS", T, [p, lab], sc, cw=90, al="c", rules=DONE_RULES), "UPPER(%s.RESULT)" % a),
                (_c("REMARKS", T, [p, lab], sc), a + ".RMK")]
        # the Excel's criterion (row 3) over its marks (row 4), in one wrapped heading so the score columns stay narrow
        out += [(_c("%s (%d)" % (nm, mx), "num", [p], [YEL], bg=YEL, cw=210, al="c"), "%s.DATA:scores:%s::FLOAT" % (a, k))
                for k, nm, mx in SCORES]
        out += [(_c("TOTAL", "num", [p], [YEL], bg=YEL, cw=60, al="c"), a + ".DATA:total::FLOAT")]
    return out


# the candidate sheets (23-Dec-2026, user: "create the detailed report all tabs"): the Excel's 4 candidate sheets, one tab each,
# split on the candidate's live STATUS so every candidate is in exactly one tab (user, 23-Dec-2026: every hold goes to FUTURE,
# PENDING = active only). key -> (STATUS filter, column 19 heading + SQL); the Excel's sheets show the round in column 19.
_STAT_STAGE = ("STATUS", _STAGE_NM)
DETAIL = {
    "PENDING": ("'active'", ("FINAL STATUS (PENDING)", _STAGE_NM)),
    "FUTURE": ("'hold'", _STAT_STAGE),
    "REJECTED": ("'rejected'", _STAT_STAGE),
    "DOC": ("'handed_over'", ("FINAL STATUS (PENDING)", _STAGE_NM)),
}


def _pend_cols(key="PENDING"):
    return _number([c for c, _x in _pend_spec(DETAIL[key][1])])


def _pend_sql(key="PENDING"):
    status, stat = DETAIL[key]
    st = ("(SELECT CANDIDATE_ID, STAGE, BGT_DATE, ACT_DATE, OWNER, OWNER_DESG, RESULT, DATA, COALESCE(NULLIF(TRIM(REMARKS), ''), REASON) RMK"
          " FROM %sIT_STAGES)" % RH)
    joins = " ".join("LEFT JOIN %s %s ON %s.CANDIDATE_ID = c.ID AND %s.STAGE = '%s'" % (st, a, a, a, k)
                     for a, k in (("s0", "screening"), ("s1", "int1"), ("s2", "int2"), ("s3", "int3")))
    exprs = [x for _c2, x in _pend_spec(stat)[1:]]
    sel = ", ".join("%s AS X%d" % (x, i) for i, x in enumerate(exprs))
    rows = ("SELECT %s, c.CREATED_ON AS O1, c.CAND_NO AS O2 FROM (SELECT * FROM %sIT_CANDIDATES WHERE STATUS IN (%s)) c %s"
            % (sel, RH, status, joins))
    return _wrap(rows, "O1, O2", ["X%d" % i for i in range(len(exprs))], None, "pe")


SPEC = {
    "source": "Retail interview tracker (RETAIL_HUB IT_CANDIDATES + IT_STAGES) via Snowflake, live",
    "loaded_at": "",
    "sheets": [
        {"key": "SUMMARY", "sheet": "ALL OVER SUMMARY", "kind": "one", "title": "Interview tracker - all over summary (stage wise)",
         # the One liner link: the Retail Support one-liner dashboard (rsmp/oneliner.js, as RETAIL RECRUITMENT TRACKER - ONE LINER,
         # rs_oneliners.py): KPI tiles + Stage filter on ALL OVER SUMMARY, the PENDING list under it (user, 23-Dec-2026)
         "link_title": "RETAIL INTERVIEW TRACKER - ONE LINER", "link_q": "detail=PENDING&view=oneliner", "drill": "STAGES", "table": "", "depth": 2, "store_col": None, "rows": 20, "export": True,
         "columns": _sum_cols()},
        {"key": "DASH", "sheet": "HR RECRUITMENT DASHBOARD", "kind": "one", "nolink": True,
         "title": "HR recruitment dashboard - state wise interviews TD / MTD", "table": "", "depth": 4, "store_col": None, "rows": 100,
         "export": True, "columns": _dash_cols()},
        # CURRENT COMPANY (user, 23-Dec-2026: "same format as HR RECRUITMENT DASHBOARD but instead of state ... current company wise")
        {"key": "COMP", "sheet": "CURRENT COMPANY", "kind": "one", "nolink": True,
         "title": "Current company wise interviews TD / MTD", "table": "", "depth": 4, "store_col": None, "rows": 3000,
         "export": True, "columns": _dash_cols("CURRENT COMPANY", 230)},
        # CURRENT COMPANY GAP (23-Dec-2026): the library's GAP section - one liner dashboard (GAP_COMP + its rejected / hold list)
        # and the detailed report (opens GAP_COMP_DET)
        {"key": "GAP_COMP", "sheet": "CURRENT COMPANY GAP", "kind": "one", "matrix": "gap",
         "link_title": "RETAIL INTERVIEW TRACKER - CURRENT COMPANY GAP - ONE LINER", "link_q": "detail=GAP_COMP_DET&view=oneliner", "drill": "GAP_INT",
         "title": "Current company gap - selected / rejected / hold % of total interviews TD / MTD (companies with a rejected or hold"
                  " interview this month)", "table": "", "depth": 4, "store_col": None, "rows": 3000, "export": True,
         "columns": _gap_cols()},
        {"key": "GAP_COMP_DET", "sheet": "CURRENT COMPANY GAP - DETAIL", "kind": "detail", "matrix": "gap",
         "link_title": "RETAIL INTERVIEW TRACKER - CURRENT COMPANY GAP - DETAILED",
         "title": "Current company gap - rejected / hold interviews (INT-1 / 2 / 3) this month", "table": "", "depth": 4,
         "store_col": None, "rows": 5000, "export": True, "columns": _gapd_cols()},
        {"key": "ISUM", "sheet": "INTERVIEW SUMMARY", "kind": "one", "nolink": True,
         "title": "Interview summary - day wise handover", "table": "", "depth": 2, "store_col": None, "rows": 3000, "export": True,
         "columns": _is_cols()},
        # PENDING carries the library's Detailed link (user, 23-Dec-2026: "i need detailed report in the detailed tab"): it opens the
        # page on PENDING with every tab, one liner and detailed (user, 23-Dec-2026: "in detailed it should have all tabs")
        {"key": "PENDING", "sheet": "PENDING", "kind": "detail", "link_title": "RETAIL INTERVIEW TRACKER - DETAILED",
         "title": "Pending candidates (active in the interview rounds)", "table": "", "depth": 4, "store_col": None, "rows": 5000,
         "export": True, "columns": _pend_cols("PENDING")},
        {"key": "FUTURE", "sheet": "FUTURE- HOLD & NOT INTRESTED", "kind": "detail", "nolink": True,
         "title": "Future - hold & not interested candidates", "table": "", "depth": 4, "store_col": None, "rows": 5000,
         "export": True, "columns": _pend_cols("FUTURE")},
        {"key": "REJECTED", "sheet": "REJECTED", "kind": "detail", "nolink": True,
         "title": "Rejected candidates", "table": "", "depth": 4, "store_col": None, "rows": 5000,
         "export": True, "columns": _pend_cols("REJECTED")},
        {"key": "DOC", "sheet": "DOCUMENTATION", "kind": "detail", "nolink": True,
         "title": "Documentation - candidates handed over after the interviews", "table": "", "depth": 4, "store_col": None,
         "rows": 5000, "export": True, "columns": _pend_cols("DOC")},
        {"key": "STAGES", "sheet": "CANDIDATE STAGES", "kind": "detail", "nolink": True, "hidden": True, "book": False, "title": "Every candidate and stage",
         "table": "", "depth": 4, "store_col": None, "rows": 40000, "export": True, "columns": _number([c for c, _x in _stg_spec()])},
        {"key": "GAP_INT", "sheet": "INTERVIEWS OF THE COMPANIES IN THE GAP", "kind": "detail", "nolink": True, "hidden": True, "book": False,
         "title": "Interviews this month of the companies in the gap", "table": "", "depth": 4, "store_col": None, "rows": 20000, "export": True,
         "columns": _number([c for c, _x in _gint_spec()])},
    ],
}


class ItPack(sopchk.Pack):
    """sopchk.Pack over live queries (no PULSE tables): report date = today, loaded at = the tracker's last update."""

    def _meta(self, uid, d=None):
        hit = sopchk.Pack._MEM.get(("meta", self.code, None))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        sql = ("select to_varchar(current_date(), 'DD-Mon-YYYY') TD, dayname(current_date()) DAY,"
               " to_varchar(convert_timezone('Asia/Kolkata', max(UPDATED_AT)), 'DD-Mon-YYYY HH24:MI') BUILT from %sIT_CANDIDATES" % RH)
        names, raw = self._run("meta", sql, {}, [int(time.time() // sopchk.META_SECONDS)], 1, uid)
        r = dict(zip(names, raw[0])) if raw else {}
        out = ({"title": "%s — %s" % (self.tag, r.get("TD") or ""), "td": r.get("TD") or "", "day": r.get("DAY") or ""}, r.get("BUILT") or "")
        sopchk.Pack._MEM[("meta", self.code, None)] = (time.time(), out)
        return out

    def _src(self, s, d):
        if s["key"] in DETAIL:
            return _pend_sql(s["key"])
        if s["key"] == "COMP":
            return _dash_sql("c.COMPANY_STD", "co", _company_cands())
        return {"SUMMARY": _sum_sql, "DASH": _dash_sql, "ISUM": _is_sql, "GAP_COMP": _gap_sql, "GAP_COMP_DET": _gapd_sql,
                "STAGES": _stg_sql, "GAP_INT": _gint_sql}[s["key"]]()


try:
    ITRK = ItPack("itrk", API, PAGE, SPEC, {"": "/DEPT STRUCTURE/03-RETAIL HR/INTERVIEW"}, [], "RETAIL INTERVIEW TRACKER", exclusive=True,
                  tree="custom:retailsupport", new_folders=True, owner="HR")
    router = ITRK.router
except Exception:  # noqa: BLE001 - never stops the app
    import logging
    logging.getLogger("pulse").exception("RETAIL INTERVIEW TRACKER not loaded")
    ITRK, router = None, APIRouter()


def seed(cur):
    if ITRK:
        ITRK.seed(cur)
