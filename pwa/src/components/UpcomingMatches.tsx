import { Clock } from "lucide-react";
import type { MatchInformation as MatchInfo } from "../lib/types";
import { TeamCrest } from "./TeamCrest";

function kickoff(startTime?: string): string {
  if (!startTime) return "--:--";
  const date = new Date(startTime);
  if (Number.isNaN(date.getTime())) return "--:--";
  return new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(date);
}

export function UpcomingMatches({
  matches,
  onSelect
}: {
  matches: MatchInfo[];
  onSelect: (match: MatchInfo) => void;
}) {
  if (matches.length === 0) return null;

  return (
    <section className="bp-section" aria-labelledby="upcoming-title">
      <div className="bp-section-head">
        <h2 className="bp-section-title" id="upcoming-title">
          <Clock size={18} className="bp-accent" /> Coming up today
        </h2>
        <span className="bp-count">{matches.length} {matches.length === 1 ? "match" : "matches"}</span>
      </div>

      <div className="bp-upcoming">
        {matches.map((match) => (
          <button
            type="button"
            className="bp-upcoming-row"
            key={match.eventId || `${match.homeTeam}:${match.awayTeam}:${match.startTime}`}
            onClick={() => onSelect(match)}
            aria-label={`Open match: ${match.homeTeam} vs ${match.awayTeam}`}
          >
            <span className="bp-upcoming-main">
              <span className="bp-league">{match.competition || "Football"}</span>
              <span className="bp-upcoming-teams">
                <TeamCrest name={match.homeTeam} size={22} />
                <strong>{match.homeTeam}</strong>
                <span className="bp-vs">vs</span>
                <TeamCrest name={match.awayTeam} size={22} />
                <strong>{match.awayTeam}</strong>
              </span>
            </span>
            <span className="bp-kickoff">
              <strong>{kickoff(match.startTime)}</strong>
              <span>Kickoff</span>
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}