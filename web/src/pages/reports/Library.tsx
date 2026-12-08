import { Route, Routes } from "react-router-dom";
import LibraryBrowser from "./Browser";
import ReportViewer from "./Viewer";

export default function ReportsPage() {
  return (
    <Routes>
      <Route index element={<LibraryBrowser />} />
      <Route path="view/:code" element={<ReportViewer />} />
    </Routes>
  );
}
