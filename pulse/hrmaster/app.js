CommandantGrid({ filterButton: true,
  id: "hrmaster", api: "/api/v1/hr-master", title: "SUBJECT WISE", file: "HR_MASTER", unit: "subjects", sheet: "HR MASTER", tabs: [],
  search: "Search subject, owner or report", denied: "You do not have access to this report.",
  cols: [["sn", "S.NO", "", "n"], ["rpt_no", "RPT NO", "", "c"], ["dept", "DEPT", "", "c"], ["sub", "SUB DEPARTMENT", "", "c"], ["func", "FUNCTION", "", "c"],
    ["owner", "OWNER", "", "c"], ["co_owner", "SECONDARY OWNER", "", "c"], ["super_owner", "SUPER OWNER", "", "c"], ["subject", "SUBJECT", "", "name"], ["links", "MASTER", "", "r"]]
});
