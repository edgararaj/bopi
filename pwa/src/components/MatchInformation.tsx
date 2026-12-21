import { CalendarDays, CircleDot } from "lucide-react";
import type { MatchInformation as MatchInfo } from "../lib/types";
import { TeamCrest } from "./TeamCrest";

export function MatchInformation({
  teamName,
  match,
  status
}: {
  teamName: string;
  match: MatchInfo | null;
  status: "loading" | "available" | "none" | "unavailable";
}) {
  if (status !== "available" || !match) {
    return (
      <section className="bp-hero bp-hero-empty">
        <TeamCrest name={teamName} size={52} />
        <strong>{teamName}</strong>
        {status === "loading" && <p className="bp-message-inline"><span className="bp-pulse" /> Checking today's fixtures…</p>}
        {status === "unavailable" && <p className="bp-message-inline"><CircleDot size={16} /> Match information is temporarily unavailable.</p>}
        {status === "none" && <p className="bp-message-inline"><CalendarDays size={16} /> No current fixture found for {teamName}.</p>}
      </section>
    );
  }

  const live = match.status === "live";
  const scheduled = match.status === "scheduled";
  const startLabel = scheduled && match.startTime && !Number.isNaN(new Date(match.startTime).getTime())
    ? new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(new Date(match.startTime))
    : "Upcoming";

  return (
    <section className="bp-hero">
      <span className="bp-chip"><span className="bp-dot" />{match.competition || "Football"}</span>
      <div className="bp-hero-row">
        <div className="bp-team bp-team-stacked">
          <TeamCrest name={match.homeTeam} size={56} />
          <strong>{match.homeTeam}</strong>
        </div>
        <div className="bp-hero-score" aria-label={scheduled ? "Not started" : `${match.homeScore ?? 0} to ${match.awayScore ?? 0}`}>
          {scheduled ? (
            <span className="bp-hero-vs">vs</span>
          ) : (
            <>
              <span>{match.homeScore ?? "–"}</span>
              <i>-</i>
              <span>{match.awayScore ?? "–"}</span>
            </>
          )}
        </div>
        <div className="bp-team bp-team-stacked">
          <TeamCrest name={match.awayTeam} size={56} />
          <strong>{match.awayTeam}</strong>
        </div>
      </div>
      <span className={`bp-badge ${live ? "bp-badge-live" : ""}`}>
        {live && <span className="bp-dot" />}
        {live
          ? `${match.elapsedTime ? `${match.elapsedTime} ` : ""}LIVE`
          : scheduled ? `Kickoff ${startLabel}` : match.status === "finished" ? "Full time" : "Match"}
      </span>
    </section>
  );
}