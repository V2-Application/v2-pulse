"""MDM > SEMI FINAL ARTICLE: the four 1_LINERs (REF ART / BM / SF / FINAL) in the user's format, 22-Dec-2026.

Every article falls in ONE group, worked out here from the columns the daily sync already loads (no Snowflake object):
  VENDOR HISTORICAL    TYPE H / HH
  PD HISTORICAL        TYPE PD_HIST, or H / HH whose vendor design number is a V2 design (V2MS / V2KD / V2LD)
  VENDOR NEW PPT       TYPE PPT_NEW
  PD SAMPLE APPROVED   TYPE PD_OK, or a BROADER MENU article without a TYPE
  PD SAMPLE PENDING    TYPE PD_NEW
  PD INSP PIC          no article carries it yet (the buying portal shows 0)
  NOT MAPPED           SF / FINAL article without a TYPE (not in the BROADER MENU)
The group is an extra HIDDEN column of the report masters (a REF gets one Y / N column per group: does it hold such an
article), added in code only: the dashboard counts and the report a click opens read the same rule, so they always agree.
REF ART description (22-Dec-2026, user): the REF level's parts joined by "-"; blank grid parts used to leave "--" or more,
now two or more "-" in a row show as one. Text only: REF numbers, levels and counts stay as they are.
Front end: pulse/theme/overrides.js, "FOCUSED MENU 1_LINERs".
"""
GROUPS = ("VENDOR HISTORICAL", "VENDOR NEW PPT", "PD HISTORICAL", "PD INSP PIC", "PD SAMPLE APPROVED", "PD SAMPLE PENDING")
NOT_MAPPED = "NOT MAPPED"
STAGES = {"ref": "mdm-focus-ref", "bm": "mdm-focus-bm", "sf": "mdm-focus-sf", "final": "mdm-focus-final"}
CODES = frozenset(STAGES.values())
GROUP_COL = "SOURCE_GROUP"
REF_COLS = {g: "HAS_" + g.replace(" ", "_") for g in GROUPS}
SPLIT = {"ref": "REF_LEVEL", "final": "MONTH"}   # the dashboard's tabs / month rows
BM_TABLE = "V2RETAIL.PULSE.FOCUS_MENU_BM"
VERSION = "v2"   # part of the cache key: raise it when src() returns other values for the same data


def _one_dash(col: str) -> str:
    return "v.* replace (regexp_replace(v.%s, '-{2,}', '-') as %s)" % (col, col)


def _group_sql(blank: str) -> str:
    """blank: the group of an article without a TYPE."""
    return ("case when TYPE = 'PD_HIST' then 'PD HISTORICAL'"
            " when TYPE in ('H', 'HH') then iff(upper(left(VDR_DZN, 4)) in ('V2MS', 'V2KD', 'V2LD'),"
            " 'PD HISTORICAL', 'VENDOR HISTORICAL')"
            " when TYPE = 'PPT_NEW' then 'VENDOR NEW PPT' when TYPE = 'PD_OK' then 'PD SAMPLE APPROVED'"
            " when TYPE = 'PD_NEW' then 'PD SAMPLE PENDING'"
            " when coalesce(TYPE, '') = '' then '%s' else '%s' end" % (blank, NOT_MAPPED))


def extra_cols(code: str) -> list[dict]:
    """The hidden columns the four masters get on top of the ones saved in mst.master."""
    def col(name, label):
        return {"name": name, "label": label, "type": "text", "key": False, "searchable": False, "filterable": True, "hidden": True}
    if code == STAGES["ref"]:
        return [col(c, g) for g, c in REF_COLS.items()]
    return [col(GROUP_COL, "SOURCE GROUP")] if code in CODES else []


def src(code: str, view: str) -> str:
    """What the master's queries read FROM: its view plus the extra columns."""
    if code != STAGES["ref"]:
        blank = "PD SAMPLE APPROVED" if code == STAGES["bm"] else NOT_MAPPED
        return "(select %s, %s as %s from %s v)" % (_one_dash('"REF_ART_DESC"'), _group_sql(blank), GROUP_COL, view)
    flags = ", ".join("iff(count_if(G = '%s') > 0, 'Y', 'N') as %s" % (g, c) for g, c in REF_COLS.items())
    links = " union all ".join("select REF_NO_0%d as R, G from b" % n for n in range(1, 7))
    return ("(select %s, %s from %s v left join (with b as (select %s, %s as G from %s) select R, %s from (%s) group by R) x"
            " on x.R = v.ART_NO)" % (_one_dash('"DESC"'), ", ".join("coalesce(x.%s, 'N') as %s" % (c, c) for c in REF_COLS.values()), view,
                                     ", ".join("REF_NO_0%d" % n for n in range(1, 7)), _group_sql("PD SAMPLE APPROVED"),
                                     BM_TABLE, flags, links))


def counts_sql(stage: str, frm: str) -> str:
    """One row per (REF level / delivery month,) DIV, SUB-DIV, MAJ_CAT with the count of every group."""
    keys = ([SPLIT[stage]] if stage in SPLIT else []) + ["iff(DIV = 'MEN', 'MENS', DIV)", "SUB_DIV", "MAJ_CAT"]
    test = (lambda g: "%s = 'Y'" % REF_COLS[g]) if stage == "ref" else (lambda g: "%s = '%s'" % (GROUP_COL, g))
    meas = ["count_if(%s) as G%d" % (test(g), i) for i, g in enumerate(GROUPS)]
    meas.append("0 as GX" if stage == "ref" else "count_if(%s = '%s') as GX" % (GROUP_COL, NOT_MAPPED))
    split = "%s as SPLIT" % keys[0] if stage in SPLIT else "null as SPLIT"
    k = keys[-3:]
    return ("select %s, %s as DIV, %s as SUB_DIV, %s as MAJ_CAT, %s, count(*) as TTL, max(LOADED_AT) as LOADED_AT from %s group by %s"
            % (split, k[0], k[1], k[2], ", ".join(meas), frm, ", ".join(keys)))
