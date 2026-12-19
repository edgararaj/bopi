import { CalendarDays, CircleDot, Radio } from "lucide-react";
import type { MatchInformation as MatchInfo } from "../lib/types";

export function MatchInformation({
  teamName,
  match,
  status
}: {
  teamName: string;
  match: MatchInfo | null;
  status: "loading" | "available" | "none" | "unavailable";
}) {
  return (
    <section className="match-card">
      <div className="section-kicker"><span className="kicker-line" /> MATCH CENTER</div>
      {status === "loading" && (
        <div className="match-placeholder"><span className="pulse-dot" /> Checking today's fixtures for {teamName}…</div>
      )}
      {status === "unavailable" && (
        <div className="match-placeholder">
          <CircleDot size={18} /> Match information is temporarily unavailable.
        </div>
      )}
      {status === "none" && (
        <div className="match-placeholder">
          <CalendarDays size={18} /> No current fixture found for {teamName}.
        </div>
      )}
      {status === "available" && match && (
        <>
          <div className="match-meta">
            <span>{match.competition || "Football"}</span>
            {match.status === "live"
              ? <span className="live-tag"><Radio size={12} /> LIVE{match.elapsedTime ? ` · ${match.elapsedTime}` : ""}</span>
              : <span className={`match-state state-${match.status}`}>
                  {match.status === "scheduled" && match.startTime
                    ? new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" }).format(new Date(match.startTime))
                    : match.status === "finished" ? "Full time" : "Match"}
                </span>}
          </div>
          <div className="scoreboard">
            <strong>{match.homeTeam}</strong>
            <div className="score">
              <span>{match.homeScore ?? "–"}</span>
              <i>:</i>
              <span>{match.awayScore ?? "–"}</span>
            </div>
            <strong>{match.awayTeam}</strong>
          </div>
        </>
      )}
      <p className="provider-note">Live and scheduled fixtures · ESPN public scoreboard</p>
    </section>
  );
}
