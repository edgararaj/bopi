import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { CircleDot, House, Radio } from "lucide-react";
import { AppProvider, useAppContext } from "./context/AppContext";
import { HomePage } from "./pages/HomePage";
import { TeamPage } from "./pages/TeamPage";

function AppFrame() {
  const location = useLocation();
  const { teams, anyFlowRunning } = useAppContext();
  const isHome = location.pathname === "/";

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Link className="brand" to="/" aria-label="Matchday home">
          <span className="brand-icon"><CircleDot size={21} /></span>
          <span>matchday<span className="brand-period">.</span></span>
        </Link>
        <div className="sidebar-label">YOUR SPACE</div>
        <nav className="sidebar-nav" aria-label="Main navigation">
          <Link className={isHome ? "nav-link selected" : "nav-link"} to="/"><House size={17} /> My teams <span className="nav-count">{teams.length}</span></Link>
          <div className="nav-link nav-static"><Radio size={17} /> Match center</div>
        </nav>
        <div className="sidebar-bottom">
          <span className={`server-icon ${anyFlowRunning ? "server-busy" : ""}`}><span /></span>
          <div><strong>{anyFlowRunning ? "Browser in use" : "Automation server"}</strong><span>{anyFlowRunning ? "Flow running" : "Connects when a flow starts"}</span></div>
        </div>
      </aside>

      <div className="main-shell">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/team/:teamName" element={<TeamPage />} />
          <Route path="/match/:teamName" element={<TeamPage liveMatch />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </div>

      <nav className="mobile-nav" aria-label="Mobile navigation">
        <Link className={isHome ? "mobile-nav-link selected" : "mobile-nav-link"} to="/"><House size={19} /><span>Teams</span></Link>
        <Link className={!isHome ? "mobile-nav-link selected" : "mobile-nav-link"} to="/"><Radio size={19} /><span>Matchday</span></Link>
      </nav>
    </div>
  );
}

export default function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <AppFrame />
      </BrowserRouter>
    </AppProvider>
  );
}
