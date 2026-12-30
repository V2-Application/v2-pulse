CommandantGrid({
  id: "cmdnav", api: "/api/v1/commandant-nav", title: "COMMANDANT NAVIGATION REPORT", file: "COMMANDANT_NAVIGATION_REPORT", unit: "commandments",
  search: "Search commandment, owner or report", denied: "You do not have access to the Retail Operations reports.", line: "sub",
  sheet: /^T2$/i.test(new URLSearchParams(location.search).get("sheet") || "") ? "T2" : "T1",
  cols: [["sn", "S.NO.", "", "n"], ["dept", "DEPT.", "", "c"], ["sub", "SUB-DEPT", "", "c"], ["name", "COMMANDMENTS", "", "name"], ["folder", "HL", "", "f"],
    ["report_one", "ONE LINER", "REPORT", "r"], ["report_detail", "DETAIL", "REPORT", "r"], ["gap_one", "ONE LINER", "GAP REPORT", "r"], ["gap_detail", "DETAIL", "GAP REPORT", "r"],
    ["owner", "OWNER", " ", "t"], ["co_owner", "CO-OWNER", " ", "t"], ["super_owner", "SUPER OWNER", " ", "t"]]
});
