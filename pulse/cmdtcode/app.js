(function () {
  var sheet = /^T1$/i.test(new URLSearchParams(location.search).get("sheet") || "") ? "T1" : "T2";
  document.getElementById("back").href = "/commandant-nav?sheet=" + sheet;
  CommandantGrid({
    id: "cmdtcode", api: "/api/v1/commandant-tcode", title: "T-CODE FUNCTION WISE", file: "T-CODE_FUNCTION_WISE", unit: "functions", sheet: sheet,
    search: "Search function, owner or report", denied: "You do not have access to this report.", optional: ["func"],   // T1's sheet has no FUNCTION NAME
    cols: [["sn", "S.NO.", "", "n"], ["dept", "DEPT.", "", "c"], ["attribute", "ATTRIBUTE", "", "c"], ["sub", "SUB DEPT.", "", "c"], ["func", "FUNCTION NAME", "", "t"],
      ["micro", "MICRO FUNCTION", "", "name"], ["links", "HL", "", "r"], ["owner", "OWNER", "", "t"], ["co_owner", "CO-OWNER", "", "t"], ["super_owner", "SUPER OWNER", "", "t"],
      ["frq", "FRQ", "", "c"], ["status", "REPORT STATUS", "", "c"], ["before", "BEFORE", "T-CODE", "c"], ["after", "AFTER", "T-CODE", "c"],
      ["auto_date", "AUTOMATION DATE", " ", "d"], ["remarks", "REMARKS", " ", "w"]]
  });
})();
