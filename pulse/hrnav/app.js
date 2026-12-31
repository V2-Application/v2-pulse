CommandantGrid({ filterButton: true,
  id: "hrnav", api: "/api/v1/hr-navigation", title: "COMMANDANT NAVIGATION REPORT", file: "COMMANDANT_NAVIGATION_REPORT", unit: "commandments",
  search: "Search commandment, owner or report", denied: "You do not have access to this report.", sheet: "HR", tabs: [],
  cols: [["sn", "S.NO.", "", "n"], ["dept", "DEPT.", "", "c"], ["name", "COMMANDMENTS", "", "name"], ["folder", "HL", "", "f"],
    ["report_one", "ONE LINER", "REPORT", "r"], ["report_detail", "DETAIL", "REPORT", "r"], ["gap_one", "ONE LINER", "GAP REPORT", "r"], ["gap_detail", "DETAIL", "GAP REPORT", "r"],
    ["owner", "OWNER", " ", "t"], ["co_owner", "CO-OWNER", " ", "t"], ["super_owner", "SUPER OWNER", " ", "t"]]
});
