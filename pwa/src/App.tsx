import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppProvider } from "./context/AppContext";
import { HomePage } from "./pages/HomePage";
import { TeamPage } from "./pages/TeamPage";

export default function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/team/:teamName" element={<TeamPage />} />
          <Route path="/match/:teamName" element={<TeamPage liveMatch />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AppProvider>
  );
}