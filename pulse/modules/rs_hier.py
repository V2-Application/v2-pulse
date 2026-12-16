"""RETAIL SUPPORT reports on the Retail Operations store hierarchy (14-Dec-2026, V64150: "use hierarchy in retail support as Retail
Operations, like the retail app" - decided: fully like Retail Ops, codes and head names from the app; stores not in that hierarchy
kept under NOT IN HIERARCHY).

HIER is one row per store, read live (no Snowflake object of its own):
  codes      PULSE.V_STORE_HIERARCHY - the Retail Ops / login-scope hierarchy: the retail app's (GOLD.DIM_ORG_STORE_HIERARCHY)
             where the app has the store, else RETAIL_HUB.STORE_HIERARCHY + PULSE.STORE_ZONE_OVERRIDE. Codes as the app writes
             them: territory T1, zone T1-Z6, cluster T1-Z6-C04 (region is blank while the app has regions off)
  names      the app's TERRITORY / ZONE / REGION / CLUSTER _EMP_NAME, else the head's E-CODE looked up in PULSE.V_HR_EMPLOYEE_MASTER
  ST_NM / STATE  the app's store name and state (upper case), else the report's own (the app has no state for most stores)

over(src, cols, key) wraps a report's source: every hierarchy column it names is replaced per store by HIER's. Since 16-Dec-2026
a store HIER does not have (or has with no territory) is dropped from every Retail Support report; only keep_own rows (HO / DC,
not stores at all) stay with their own labels."""

NOT_IN = "NOT IN HIERARCHY"

HIER = """(
SELECT h.STORE_CODE AS ST_CD,
       COALESCE(g.STORE_NAME, h.STORE_NAME) AS ST_NM,
       UPPER(TRIM(COALESCE(NULLIF(g.STORE_STATE, ''), h.STATE))) AS STATE,
       COALESCE(h.TERRITORY_CODE, IFF(REGEXP_LIKE(h.ZONE_CODE, '^T[0-9]+-.*'), SPLIT_PART(h.ZONE_CODE, '-', 1), 'NO TERRITORY')) AS TERRITORY,   -- the app has 13 stores on old codes (Z5 / R14-04) with no territory
       COALESCE(NULLIF(g.TERRITORY_EMP_NAME, ''), et.NAME) AS TERRITORY_NM,
       h.ZONE_CODE AS ZONE,
       COALESCE(NULLIF(g.ZONE_EMP_NAME, ''), ez.NAME) AS ZM_NM,
       h.REGION_CODE AS REGION,
       COALESCE(NULLIF(g.REGION_EMP_NAME, ''), er.NAME) AS RM_NM,
       h.CLUSTER_CODE AS CLUSTER,
       COALESCE(NULLIF(g.CLUSTER_EMP_NAME, ''), h.CLUSTER_HEAD_NAME, ec.NAME) AS CM_NM
FROM V2RETAIL.PULSE.V_STORE_HIERARCHY h
LEFT JOIN V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY g ON UPPER(TRIM(g.STORE_CODE)) = h.STORE_CODE
LEFT JOIN V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER et ON UPPER(TRIM(et.E_CODE)) = h.TERRITORY_HEAD_ECODE
LEFT JOIN V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER ez ON UPPER(TRIM(ez.E_CODE)) = h.ZONE_HEAD_ECODE
LEFT JOIN V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER er ON UPPER(TRIM(er.E_CODE)) = h.REGION_HEAD_ECODE
LEFT JOIN V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER ec ON UPPER(TRIM(ec.E_CODE)) = h.CLUSTER_HEAD_ECODE
WHERE h.ZONE_CODE IS NOT NULL   -- a store listed with no zone yet counts as NOT IN HIERARCHY
QUALIFY ROW_NUMBER() OVER (PARTITION BY h.STORE_CODE ORDER BY g.STORE_CODE NULLS LAST) = 1
)"""

# HIER field -> what a store HIER does not have shows (None = keep the report's own value)
_MISSING = {"TERRITORY": NOT_IN, "ZONE": NOT_IN, "CLUSTER": NOT_IN, "REGION": None,
            "TERRITORY_NM": None, "ZM_NM": None, "RM_NM": None, "CM_NM": None, "ST_NM": None, "STATE": None}


def over(src, cols, key="ST_CD", keep_own=None):
    """src: a table name or "(subquery) alias". cols: {report column: HIER field}, e.g. {"ZONAL_NAME": "ZM_NM"}.
    Returns "(SELECT ...) rsh" with those columns from HIER (a NOT IN HIERARCHY store keeps its own names / state).
    keep_own: an SQL condition on the report's row (alias x) for rows that are not stores at all (HO, DC: e.g.
    "x.LOC_TYPE <> 'STORE'") - those keep the report's own territory / zone / cluster labels instead of NOT IN HIERARCHY."""
    sel = []
    for c, f in cols.items():
        miss = _MISSING[f]
        if f == "STATE":   # the app has no state for most stores: HIER's, else the report's own - upper case either way
            sel.append(f"UPPER(TRIM(COALESCE(h.{f}, x.{c}))) AS {c}")
        elif f == "REGION":   # the app has regions off: blank for every store it has, as Retail Ops
            sel.append(f"IFF(h.ST_CD IS NOT NULL, h.{f}, x.{c}) AS {c}")
        elif miss is None:   # names: HIER's (the app's, else the head's HRMS name), else the report's own
            sel.append(f"COALESCE(h.{f}, x.{c}) AS {c}")
        elif keep_own:
            sel.append(f"IFF(h.ST_CD IS NOT NULL, h.{f}, IFF({keep_own}, x.{c}, '{miss}')) AS {c}")
        else:
            sel.append(f"IFF(h.ST_CD IS NOT NULL, h.{f}, '{miss}') AS {c}")
    # 16-Dec-2026 (V64150: "apply to all retail support reports - if any store is not in the hierarchy then don't keep them, use only
    # the stores having the proper hierarchy"): a store HIER does not have, or has with no territory (old codes), is left out
    ok = "(h.ST_CD IS NOT NULL AND h.TERRITORY <> 'NO TERRITORY')"
    if keep_own:
        ok = f"({ok} OR ({keep_own}))"
    return (f"(SELECT x.* EXCLUDE ({', '.join(cols)}), {', '.join(sel)} FROM (SELECT * FROM {src}) x "
            f"LEFT JOIN {HIER} h ON h.ST_CD = UPPER(TRIM(x.{key})) WHERE {ok}) rsh")
