CommandantGrid({
  id: "finnav", api: "/api/v1/fin-navigation", title: "FINANCE COMMANDANT NAVIGATION REPORT", file: "FINANCE_COMMANDANT_NAVIGATION_REPORT", unit: "functions",
  search: "Search function, owner or report", denied: "You do not have access to the Finance reports.", line: "sub", sheet: "F&A", tabs: [],
  cols: [["sn", "S.NO.", "", "n"], ["dept", "DEPT.", "", "c"], ["sub", "SUB-DEPT", "", "c"], ["name", "MICRO FUNCTION", "", "name"], ["folder", "HL", "", "f"],
    ["report_one", "ONE LINER", "REPORT", "r"], ["report_detail", "DETAIL", "REPORT", "r"], ["gap_one", "ONE LINER", "GAP REPORT", "r"], ["gap_detail", "DETAIL", "GAP REPORT", "r"],
    ["owner", "OWNER", " ", "t"], ["co_owner", "CO-OWNER", " ", "t"], ["super_owner", "SUPER OWNER", " ", "t"]]
});
