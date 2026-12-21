import { Link } from "react-router-dom";

export function AppHeader() {
  return (
    <header className="bp-header">
      <Link to="/" className="bp-brand" aria-label="BOPI home">
        <span className="bp-brand-mark" aria-hidden="true">
          <svg width="22" height="22" viewBox="72 112 368 288" fill="none" stroke="currentColor" strokeWidth="18" strokeLinecap="round" strokeLinejoin="round">
            <rect x="96" y="136" width="320" height="240" rx="36" />
            <line x1="256" y1="136" x2="256" y2="376" />
            <circle cx="256" cy="256" r="46" />
            <rect x="96" y="206" width="50" height="100" rx="6" />
            <rect x="366" y="206" width="50" height="100" rx="6" />
          </svg>
        </span>
        <span className="bp-brand-name">BOPI</span>
      </Link>
    </header>
  );
}