CommandantGrid({ filterButton: true,
  id: "rsmakerchecker", api: "/api/v1/rs-maker-checker", title: "RETAIL SUPPORT", file: "RETAIL_SUPPORT", unit: "subjects", sheet: "MAKER CHECKER", tabs: [],
  search: "Search subject, name, emp code or report", denied: "You do not have access to this report.",
  cols: [["sn", "S.NO", "", "n"], ["dept", "DEPT", "", "c"], ["sub", "SUB DEPARTMENT", "", "c"], ["func", "MICRO FUNCTION", "", "c"], ["subject", "SUBJECT", "", "name"],
    ["proc_no", "PROCESS S.NO", "", "c"], ["proc", "PROCESS NAME", "", "t"], ["app", "APPLICATION NAME", "", "c"], ["links", "HL", "", "r"], ["released", "RELEASED", "", "d"],
    ["maker_cd", "EMP CD", "MAKER-1", "c"], ["maker", "EMP NAME", "MAKER-1", "c"], ["co_cd", "EMP CD", "CO-OWNER", "c"], ["co_owner", "EMP NAME", "CO-OWNER", "c"],
    ["super_cd", "EMP CD", "SUPER-OWNER", "c"], ["super_owner", "EMP NAME", "SUPER-OWNER", "c"]]
});
