CommandantGrid({ filterButton: true,
  id: "rstcode", api: "/api/v1/rs-tcode-master", title: "RETAIL SUPPORT", file: "RETAIL_SUPPORT", unit: "subjects", sheet: "T-CODE MASTER", tabs: [],
  search: "Search subject, function or report", denied: "You do not have access to this report.",
  cols: [["sn", "S.NO", "", "n"], ["rpt_no", "DEPT SR NO.", "", "c"], ["dept", "DEPT", "", "c"], ["sub", "SUB DEPARTMENT", "", "c"], ["func", "FUNCTION", "", "c"],
    ["proc_no", "PROCESS S.NO", "", "c"], ["subject", "SUBJECT", "", "name"], ["links", "HL", "", "r"]]
});
