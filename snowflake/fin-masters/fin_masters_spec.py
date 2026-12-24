r"""Finance masters (finance's index Masters-finance.xlsx) -> Snowflake GOLD.FIN_MST_<KEY> -> PULSE.V_FIN_MST_<KEY> -> V2Pulse.

One entry per master. Read by fin_masters_gold.py (the loader) and gen_migration.py (the V2Pulse migration).
  src      (folder under \\file\04-DEPARTMENT\01-FINANCE\08. MASTERS, file name)  or  (folder, "newest:<glob>")
  sheets   sheet names, or [0] for the first sheet; several sheets are stacked (sheet_col names the sheet a row came from)
  hdr      1-based header row; data starts on the next row (or at `first`)
  cols     Excel column letter -> (COLUMN, type, label). Types:
             text, code (a number kept as text, no .0), num, date,
             acct (masked: last 4 digits), phone (last 4), email (a***@domain), pan (digits masked: AABFT****B)
  key      a row is kept only when this column is not blank
  areas    V2Pulse finance areas whose MASTER folder links the report
  slicers  columns offered as filters
Sensitive data is masked here, before anything leaves the PC: bank account and card numbers, phone numbers, e-mail, PAN.
"""

ROOT = r"\\file\04-DEPARTMENT\01-FINANCE\08. MASTERS"
ALL4 = ["REVENUE", "EXPENSE", "COMMERCIAL", "TAX"]
EXPC = ["EXPENSE", "COMMERCIAL"]   # finance's index lists the same masters on EXP and Commercial


def c(col, typ="text", label=None):
    return (col, typ, label or col.replace("_", " "))


MASTERS = [
    # ---------------- company level (every area)
    dict(key="SITE", title="SITE_MASTER", areas=ALL4, src=("Revenue", "SITE_MASTER.xlsx"),
         sheets=["STORE", "RDC", "HUB", "HO"], sheet_col=c("SITE_GROUP", label="SHEET"), hdr=3, key_col="ST_CD",
         cols={"A": c("CR_DT", "date", "CR DT"), "B": c("ST_CD"), "C": c("ST_NM"), "D": c("ADDRESS"), "E": c("STATE"),
               "F": c("ST_STS"), "G": c("TYPE"), "H": c("AREA", "num"), "I": c("GST_REG", label="REGISTER IN GST")},
         slicers=["SITE_GROUP", "STATE", "ST_STS", "TYPE", "ST_CD"]),
    dict(key="GL", title="GL_MASTER", areas=ALL4, src=("Revenue", "GL_MASTER.xlsb"), sheets=[0], hdr=3, key_col="GL_ACCT",
         cols={"A": c("COCD", "code", "CoCd"), "B": c("GL_ACCT", "code", "G/L ACCT"), "D": c("GL_TEXT", label="G/L ACCT LONG TEXT"),
               "E": c("FUNCTION", label="REMARKS FUNCTIONWISE"), "F": c("KRA"), "G": c("CRT"),
               "H": c("BAL_CF", "num", "BAL CARRIED FWD"), "I": c("DEBIT", "num", "DEBIT"), "J": c("CREDIT", "num", "CREDIT"),
               "K": c("ACCUM_BAL", "num", "ACCUM BAL"), "L": c("REMARKS_A", label="REMARKS A"), "M": c("REMARKS_A1", label="REMARKS A1")},
         slicers=["FUNCTION", "KRA", "CRT", "GL_ACCT"]),
    dict(key="TCODE", title="T-CODE_MASTER", areas=ALL4, src=("Revenue", "T-CODE_MASTER.xlsx"), sheets=["New T.Code Master"],
         hdr=3, key_col="TCODE",
         cols={"A": c("DEP"), "B": c("USER_ID", label="USER ID"), "C": c("EMP_CODE"), "D": c("USER_NAME"),
               "E": c("SUB_DEPARTMENT"), "F": c("SUBJECT"), "G": c("TCODE", label="T-CODE"), "H": c("TCODE_DESC", label="T.CODE DESC"),
               "I": c("DESCRIPTION"), "J": c("STATUS"), "K": c("REMARKS")},
         slicers=["SUB_DEPARTMENT", "USER_ID", "USER_NAME", "SUBJECT", "STATUS", "TCODE"]),
    # ---------------- revenue
    dict(key="SIS", title="SIS_MASTER", areas=["REVENUE"], src=("Revenue", "SIS_MASTER.xlsx"), sheets=["DETAILS"], hdr=2,
         key_col="ST_CD",
         cols={"B": c("ZONE"), "C": c("REGION"), "D": c("AREA"), "E": c("ST_CD", label="ST CD"), "F": c("ST_NM", label="ST NM"),
               "H": c("CUSTOMER_CODE", "code", "NEW CODE"), "I": c("VENDOR_CODE", "code", "VENDOR CODE"),
               "J": c("COUNTER_TYPE"), "K": c("COUNTER_NAME"), "N": c("PHONE", "phone", "PHONE NUMBER"), "O": c("LOCATION"),
               "P": c("SQ_FT", "num", "SQ FT"), "Q": c("NO_OF_COUNTER", "num", "NO OF COUNTER"), "R": c("BGT_RENT", "num", "BGT RENT")},
         slicers=["ZONE", "REGION", "COUNTER_TYPE", "ST_CD"]),
    dict(key="CMS", title="CMS_MASTER", areas=["REVENUE"], src=("Revenue", "CMS_MASTER.xlsx"), sheets=["Sheet1"], hdr=2,
         key_col="ST_CD",
         cols={"A": c("ST_CD", label="ST CD"), "B": c("ST_NM", label="ST NM"), "C": c("ADDRESS"), "D": c("PIN_CODE", "code"),
               "E": c("STATE"), "F": c("ZONE"), "G": c("PROJ_OP_MTH"), "H": c("OP_DT", "date", "OP DT"), "I": c("CM_NAME"),
               "J": c("REG"), "K": c("AREA"), "L": c("REG_NM"), "M": c("CMS_AGENCY", label="CMS AGENCY NAME"),
               "N": c("CMS_CHG", "num", "CHG"), "O": c("MOU"), "P": c("CUR_LIMIT", "num", "CUR LIMIT"),
               "Q": c("POOJA_LIMIT", "num", "POOJA LIMIT"), "R": c("REMARK")},
         slicers=["STATE", "ZONE", "CMS_AGENCY", "PROJ_OP_MTH", "ST_CD"]),
    dict(key="INSURANCE", title="INSURANCE_MASTER", areas=["REVENUE"], src=("Revenue", "INSURANCE_MASTER.xlsx"),
         sheets=["INSURANCE TRACKER"], hdr=6, key_col="ST_CD",
         cols={"B": c("ST_CD", label="ST_CD"), "C": c("ST_STATUS", label="ST STATS"), "D": c("ST_NM"), "E": c("LOCATION"),
               "F": c("STATE"), "G": c("OCCUPANCY"), "H": c("AREA", "num"), "I": c("ASSETS_SI", "num", "ASSETS (SUM INSURED)"),
               "J": c("STOCKS_SI", "num", "STOCKS (SUM INSURED)"), "K": c("CASH_SI", "num", "CASH (SUM INSURED)"),
               "L": c("SIGNBOARD_SI", "num", "SIGNBOARD"), "M": c("ADDRESS"), "N": c("PIN_CODE", "code"),
               "P": c("OPENING_CLOSING", label="OPENING/CLOSING DATE"), "Q": c("LOC_STATUS"),
               "R": c("CLS_DT_REMARK", label="CLS DT & REMARK"), "U": c("RXL_ST_CD", label="RXL ST CD"),
               "W": c("INSURANCE_CO", label="INSURANCE COMPANY")},
         slicers=["STATE", "ST_STATUS", "OCCUPANCY", "INSURANCE_CO", "ST_CD"]),
    dict(key="CUSTOMER", title="CUSTOMER_MASTER", areas=["REVENUE"], src=("Revenue", "CUSTOMER_MASTER.xlsx"), sheets=["Sheet2"],
         hdr=3, key_col="CUSTOMER_CODE",
         cols={"A": c("ST_CD", label="STORE CODE"), "B": c("ST_NM", label="STORE NAME"),
               "C": c("CUSTOMER_CODE", "code", "CUSTOMER CODE"), "D": c("CUSTOMER_NAME"), "E": c("LOCATION")},
         slicers=["LOCATION", "ST_CD", "CUSTOMER_NAME"]),
    dict(key="BANK", title="BANK_MASTER", areas=["REVENUE"], src=("Revenue", "BANK_MASTER.xlsx"),
         parts=[dict(sheet="Running", hdr=2, first=4, const={"LIST": "RUNNING"},
                     cols={"B": c("COMPANY"), "C": c("BANK"), "D": c("LOCATION"), "E": c("ADDRESS"),
                           "F": c("ACCOUNT_NO", "acct", "ACCOUNT NO (MASKED)"), "G": c("IFSC"), "I": c("ACC_TYPE"),
                           "J": c("NET_BANKING"), "K": c("TYPE"), "L": c("AC_STATUS"), "M": c("REMARK"),
                           "O": c("AUTH_A1", label="AUTHORISER A-1"), "P": c("AUTH_A2", label="AUTHORISER A-2"),
                           "Q": c("AUTH_A3", label="AUTHORISER A-3"), "R": c("AUTH_B1", label="AUTHORISER B-1"),
                           "S": c("AUTH_B2", label="AUTHORISER B-2"), "T": c("AUTH_B3", label="AUTHORISER B-3"),
                           "U": c("AUTH_B4", label="AUTHORISER B-4")}),
                dict(sheet="Closed", hdr=1, const={"LIST": "CLOSED"},
                     cols={"B": c("COMPANY"), "C": c("BANK"), "D": c("ADDRESS"), "E": c("ACCOUNT_NO", "acct", "ACCOUNT NO (MASKED)"),
                           "F": c("ACC_TYPE"), "G": c("NET_BANKING"), "H": c("TYPE"), "I": c("AC_STATUS")})],
         extra=[c("LIST", label="LIST")], key_col="BANK",
         slicers=["LIST", "COMPANY", "BANK", "AC_STATUS"]),
    dict(key="EDC", title="EDC_MASTER", areas=["REVENUE"], src=("Revenue", "EDC_MASTER.xlsx"), sheets=["Sheet1"], hdr=2, first=6,
         key_col="ST_CD",
         cols={"B": c("ST_CD", label="STORE CODE"), "C": c("ST_NM", label="STORE NAME"), "D": c("ADDRESS"),
               "E": c("CASH_TOTAL", "num", "CASH COUNTER TOTAL"), "F": c("CASH_ACTIVE", "num", "CASH COUNTER ACTIVE"),
               "G": c("CASH_INACTIVE", "num", "CASH COUNTER INACTIVE"), "I": c("PAYTM_TOTAL", "num", "PAYTM TOTAL"),
               "J": c("PAYTM_ACTIVE", "num", "PAYTM ACTIVE"), "K": c("PAYTM_INACTIVE", "num", "PAYTM INACTIVE"),
               "M": c("PINE_TOTAL", "num", "PINE TOTAL"), "N": c("PINE_ACTIVE", "num", "PINE ACTIVE"),
               "O": c("PINE_INACTIVE", "num", "PINE INACTIVE")},
         slicers=["ST_CD", "ST_NM"]),
    # ---------------- expenditure (finance's index lists the same ones under Commercial)
    dict(key="VENDOR", title="VND MASTER -F", areas=EXPC, src=("EXPENDITURE", "VND MASTER -F.XLSX"), sheets=["VND-MASTER"],
         hdr=3, key_col="VND_CD",
         cols={"B": c("VND_CD", "code", "VENDOR CODE"), "C": c("VND_NM", label="VND NAME"), "D": c("CITY"), "E": c("ENTITY"),
               "F": c("GSTIN"), "G": c("PAN", "pan", "PAN NO. (MASKED)"), "H": c("SEARCH_TERM"), "J": c("COUNTRY"),
               "K": c("POSTAL_CODE", "code"), "L": c("REGION", "code", "RG"), "M": c("STREET"), "P": c("PAY_TERM", label="SAP PAY TERM"),
               "Q": c("CR_TERM", "code", "VND CR TERM"), "R": c("ONBOARD_DATE", "date", "VND ONBOARD DATE"),
               "S": c("CREATED_BY"), "T": c("VND_GROUP", label="GROUP"), "U": c("EMAIL", "email", "VND EMAIL (MASKED)"),
               "V": c("TEL1", "phone", "TELEPHONE 1 (MASKED)"), "W": c("TEL2", "phone", "TELEPHONE 2 (MASKED)"),
               "X": c("MSME_REG", label="VND MSME REG."), "AA": c("STATUS", label="STATUS VND ACTIVE/NON ACTIVE"),
               "AB": c("GST_REG", label="GST REG/NON-REG"), "AC": c("PAN_STATUS", label="VND PAN STATUS")},
         slicers=["STATUS", "ENTITY", "VND_GROUP", "CITY", "VND_CD", "VND_NM"]),
    dict(key="PETRO_CARD", title="PETRO_CARD_MASTER", areas=EXPC, src=("EXPENDITURE", "PETRO_CARD_MASTER.xlsx"),
         sheets=["HPCL CARD MASTER"], hdr=2, key_col="CARD_LAST6",
         cols={"A": c("CARD_NO", "acct", "ACCOUNT NUMBER (MASKED)"), "B": c("CARD_LAST6", "code", "CARD LAST 6 DIGIT"),
               "C": c("LOC_TYPE"), "D": c("LOCATION"), "E": c("ST_CD", label="ST CODE"), "F": c("COST_CENTER"),
               "G": c("HANA_GL", "code", "HANA GL"), "H": c("HAND_OVER_BY"), "I": c("HAND_OVER_DATE", "date"),
               "J": c("CARD_STATUS")},
         slicers=["LOC_TYPE", "CARD_STATUS", "ST_CD", "LOCATION"]),
    dict(key="RENT", title="RENT_MASTER", areas=EXPC, src=("EXPENDITURE", "RENT_MASTER.xlsx"), sheets=["Rent Master"], hdr=2,
         key_col="SITE_CD",
         cols={"B": c("LOC_TYPE"), "C": c("SITE_CD", label="SITE CODE"), "D": c("SITE_NM", label="SITE NAME"),
               "E": c("OPENING_DATE", "date"), "F": c("STATE"), "G": c("AREA", "num"), "H": c("VND_CD", "code", "VENDOR CODE"),
               "I": c("LANDLORD_NAME"), "J": c("EXP_GL", "code", "EXP GL"), "K": c("CATEGORY"), "L": c("RENT", "num"),
               "M": c("INV_VAL", "num", "INV VAL"), "N": c("GST", "num"), "O": c("TDS", "num"), "P": c("TOTAL_VALUE", "num"),
               "Q": c("STORE_CD", label="STORE CODE"), "R": c("GST_CODE"), "S": c("TDS_CODE"), "T": c("INV_DATE"),
               "U": c("ESCALATION_FROM")},
         slicers=["LOC_TYPE", "STATE", "CATEGORY", "SITE_CD", "VND_CD"]),
    dict(key="OMNI", title="OMNI_MASTER", areas=EXPC, src=("EXPENDITURE", "OMNI_MASTER.xlsx"), sheets=["MASTER", "STR CASH"],
         sheet_col=c("LIST", label="SHEET"), hdr=4, key_col="NAME",
         cols={"B": c("LOC_CD", label="LOC CODE"), "C": c("LOC_NM", label="LOC NAME"), "D": c("LOC_TYPE", label="LOC TYPE / USE FOR"),
               "E": c("NAME"), "F": c("MOBILE", "phone", "MOBILE NUMBER (MASKED)"), "G": c("STATUS"),
               "H": c("EMP_ID", label="EMPLOYEE ID"), "I": c("DEPARTMENT")},
         slicers=["LIST", "STATUS", "LOC_TYPE", "DEPARTMENT", "LOC_CD"]),
    dict(key="PREPAID", title="PREPAID_MASTER", areas=EXPC, src=("EXPENDITURE", "PREPAID_MASTER.xlsx"), sheets=["Sheet1"], hdr=1,
         key_col="EXPENSE",
         cols={"A": c("EXPENSE", label="PREPAID EXPENSE"), "B": c("GL", "code", "GL CODE"), "C": c("FROM_MTH", label="FROM"),
               "D": c("TO_MTH", label="TO"), "F": c("PROFIT_CENTRE"), "G": c("VND_CD", "code", "VENDOR CODE")},
         slicers=["EXPENSE"]),
    dict(key="TRAVELLING", title="TRAVELLING_MASTER", areas=EXPC, src=("EXPENDITURE", "TRAVELLING_MASTER.xlsx"), sheets=["Sheet1"],
         hdr=2, key_col="DEPARTMENT",
         cols={"B": c("DEPARTMENT"), "C": c("DESIGNATION"), "D": c("TRAVEL_FROM"), "E": c("FROM_STATE", label="STATE"),
               "F": c("TRAVEL_TO"), "G": c("TO_STATE", label="STATE (TO)"), "H": c("PROFIT_CENTRE"),
               "I": c("TRAVEL_ADVANCE", "num"), "J": c("HOTEL_EXP", "num"), "K": c("FOOD_EXP", "num"), "L": c("CONVEYANCE_TYPE")},
         slicers=["DEPARTMENT", "DESIGNATION"]),
    dict(key="LOAN", title="LOAN_MASTER", areas=EXPC, src=("EXPENDITURE", "LOAN_MASTER.xlsx"), sheets=["Sheet1"], hdr=1,
         key_col="GL",
         cols={"B": c("TYPE"), "C": c("GL", "code", "GL CODE"), "D": c("GL_NAME"), "E": c("AMOUNT", "num"),
               "F": c("INTEREST_RATE", "num"), "G": c("SANCTION_LETTER")},
         slicers=["TYPE"]),
    # ---------------- tax (files in the numbered folders the index links)
    dict(key="TDS", title="TDS MASTER", areas=["TAX"], src=("07-TDS MASTER", "newest:*.xls*"), sheets=["TDS MASTER"], hdr=3,
         key_col="VND_CD",
         cols={"A": c("COCD", "code", "CoCd"), "B": c("AAA", "code"), "C": c("VND_CD", "code", "V_CD"), "D": c("VND_NM", label="V_NM"),
               "E": c("VND_CITY", label="V_CITY"), "F": c("PAN", "pan", "PAN NO (MASKED)"), "H": c("GSTIN", label="GSTIN NO"),
               "I": c("WTAX_TYPE", label="WTAX TYPE"), "J": c("WTAX_TYPE_NM", label="WTAX TYPE NAME"), "K": c("WTAX", label="W/TAX"),
               "L": c("REC_TYPE", label="REC.TY"), "M": c("REC_TYPE_NM", label="REC.TY NM"), "N": c("WTAX_ID", label="W/TXID"),
               "O": c("WTX"), "P": c("TAX_PCT", "num", "TAX %"), "R": c("TAX_PCT_AC", "num", "TAX % IN AC"),
               "S": c("CHANGES_REQUIRED"), "T": c("REMARKS"), "V": c("REMARKS_2", label="REMARKS 2")},
         slicers=["WTAX_TYPE", "REC_TYPE_NM", "CHANGES_REQUIRED", "VND_CD"]),
    dict(key="GSTIN", title="GSTIN MASTER", areas=["TAX"], src=("19. GSTIN master", "newest:*.xls*"), sheets=["Sheet1"], hdr=2,
         key_col="GSTIN",
         cols={"B": c("GSTIN", label="GSTN"), "C": c("GSTIN_STATUS"), "D": c("STATE")},
         slicers=["STATE", "GSTIN_STATUS"]),
    dict(key="HSN", title="HSN MASTER", areas=["TAX"], src=("23. HSN MASTER", "newest:*.xls*"), sheets=["Sheet1"], hdr=3,
         key_col="GEN_ART",
         cols={"A": c("MC_CD", "code", "REPORT_MC_CD"), "B": c("SEG"), "C": c("DIV"), "D": c("MAJ_CAT_NM"), "E": c("MC_DES", label="MC DES"),
               "F": c("GEN_ART", "code", "GEN-ART"), "G": c("GEN_ART_4", "code", "GEN-ART 4 DIGIT"), "H": c("GEN_ART_DESC", label="GEN ART-DESC"),
               "I": c("FABRIC"), "J": c("HSN_CODE", "code", "HSN CODE"), "L": c("HSN_DESC", label="HSN DESC"),
               "M": c("HSN_4", "code", "HSN 4 DIGIT"), "N": c("CHAPTER", "code", "CHAPTER HEADING"), "O": c("HSN_CAT", label="HSN CAT"),
               "Q": c("CONDITION_AMOUNT", "num", "CONDITION AMOUNT"), "S": c("HSN_TAX_PCT", "num", "HSN TAX %"),
               "U": c("NEW_TAX_RATE", "num", "NEW TAX RATE"), "V": c("AMOUNT_RULE", label="AMOUNT"), "W": c("STATUS_1", label="STATUS-1"),
               "X": c("STATUS_2", label="STATUS-2"), "Y": c("DONE_BY", label="DONE BY"), "Z": c("REMARKS")},
         slicers=["SEG", "DIV", "MAJ_CAT_NM", "HSN_CODE", "STATUS_1", "GEN_ART"]),
    dict(key="GST_RATE", title="GST RATE MASTER", areas=["TAX"], src=("24. GST RATE MASTER", "newest:*.xls*"), sheets=["Sheet1"],
         hdr=3, key_col="GEN_ART",
         cols={"A": c("MC_CD", "code", "REPORT_MC_CD"), "B": c("SEG"), "C": c("DIV"), "D": c("MAJ_CAT_NM"), "E": c("MC_DES", label="MC DES"),
               "F": c("GEN_ART", "code", "GEN-ART"), "G": c("GEN_ART_4", "code", "GEN-ART 4 DIGIT"), "H": c("GEN_ART_DESC", label="GEN ART-DESC"),
               "I": c("FABRIC"), "J": c("CONDITION_AMOUNT", "num", "CONDITION AMOUNT"), "L": c("HSN_TAX_PCT", "num", "HSN TAX %"),
               "N": c("NEW_TAX_RATE", "num", "NEW TAX RATE"), "O": c("AMOUNT_RULE", label="AMOUNT"), "P": c("STATUS_1", label="STATUS-1"),
               "Q": c("STATUS_2", label="STATUS-2"), "R": c("DONE_BY", label="DONE BY"), "S": c("REMARKS")},
         slicers=["SEG", "DIV", "MAJ_CAT_NM", "NEW_TAX_RATE", "STATUS_1", "GEN_ART"]),
    # the compliance tracker is a month x state grid; the loader turns it into one row per return (see compliance_rows)
    dict(key="TAX_COMPLIANCE", title="TAX COMPLIANCE MASTER", areas=["TAX"], src=("22. TAX COMPLIANCE MASTER", "newest:*.xls*"),
         custom="compliance", key_col="RETURN_NAME",
         cols={"_1": c("ENTITY"), "_2": c("TAX"), "_3": c("MONTH", "date"), "_4": c("RETURN_NAME", label="RETURN"),
               "_5": c("STATE"), "_6": c("DUE_DATE", "date", "DUE DATE"), "_7": c("ACTUAL_DATE", "date", "ACTUAL DATE"),
               "_8": c("ACTUAL_TEXT", label="ACTUAL (AS TYPED)"), "_9": c("ACK_NO", "code", "ACK NO"),
               "_10": c("AMOUNT", "num", "PAYMENT AMT"), "_11": c("FILING", label="FILED")},
         slicers=["ENTITY", "TAX", "MONTH", "RETURN_NAME", "STATE", "FILING"]),
    # added 24-Dec (user): EXPENDITURE\ELECTRICITY_MASTER.xlsx, visible sheet 'Elelctricity' (the other 22 sheets are hidden
    # working sheets). INVOICE DATE / BILL DUE DATE are days of the month (3, 10, 20), so text, never added up.
    dict(key="ELECTRICITY", title="ELECTRICITY_MASTER", areas=EXPC, src=("EXPENDITURE", "ELECTRICITY_MASTER.xlsx"),
         sheets=["Elelctricity"], hdr=3, key_col="ST_CD",
         cols={"B": c("ST_CD", label="STORE CODE"), "C": c("ST_NM", label="STORE NAME"), "D": c("CATEGORY"),
               "E": c("SR_OPEN_DT", "date", "SR OPEN DT"), "F": c("AREA", "num"), "G": c("TYPE_OF_BILL", label="TYPE OF BILL"),
               "H": c("SANCTION_LOAD", label="SANCTION LOAD"), "I": c("INVOICE_DAY", "code", "INVOICE DATE (DAY OF MONTH)"),
               "J": c("BILL_DUE_DAY", "code", "BILL DUE DATE (DAY OF MONTH)")},
         slicers=["CATEGORY", "TYPE_OF_BILL", "ST_CD"]),
]


def columns(m):
    """[(COLUMN, type, label)] in table order, including the sheet / list column."""
    out = []
    if m.get("sheet_col"):
        out.append(m["sheet_col"])
    out += m.get("extra", [])
    seen = {x[0] for x in out}
    if "parts" in m:
        for p in m["parts"]:
            for v in p["cols"].values():
                if v[0] not in seen:
                    out.append(v)
                    seen.add(v[0])
    else:
        for v in m["cols"].values():
            if v[0] not in seen:
                out.append(v)
                seen.add(v[0])
    return out
