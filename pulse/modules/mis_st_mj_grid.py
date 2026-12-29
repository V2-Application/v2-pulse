"""ST-MJ-GRID-REPORT (29-Dec-2026, Nikhil: "add new grid store * majcat * grid"): ST-GRID-REPORT (mis_st_grid) one level finer - one row per
store x SEG x MAJ_CAT x GRID x GRID VALUE, with the same columns.

/mis/sf-explorer?t=reporting.st_mj_grid_report. The rows of the T_ST_MJ_<grid> tables are by maj-cat already, so it reads the same stack. A
report of its own ("separate report, do not disturb existing report"), with its own fast copy and switch in /mis/fast-copy.
CONTB% = the row's share of its store x maj-cat x GRID; on a total 100% for each SEG in it, as in ST-GRID-REPORT.
"""
from . import mis_st_grid as stgrid

NAME = "V2RETAIL.REPORTING.ST_MJ_GRID_REPORT"   # the page's key, not a table
GRAIN = ["ST_CD", "SEG", "MAJ_CAT", "GRID", "GRID_VALUE"]


def build(read, connect, safe, prefix, cfg_table):
    return stgrid.build(read, connect, safe, prefix, cfg_table, NAME, GRAIN)
