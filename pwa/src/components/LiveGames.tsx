import { CircleDot, Radio } from "lucide-react";
import type { MatchInformation as MatchInfo } from "../lib/types";
import { TeamCrest } from "./TeamCrest";

export function LiveGames({
  games,
  status,
  onSelect
}: {
  games: MatchInfo[];
  status: "loading" | "available" | "none" | "unavailable";
  onSelect: (game: MatchInfo) => void;
}) {
  return (
    <section className="bp-section" aria-labelledby="live-games-title">
      <div className="bp-section-head">
        <h2 className="bp-section-title" id="live-games-title">
          <Radio size={18} className="bp-accent" /> Live now
        </h2>
        {status === "available" && (
          <span className="bp-count">{games.length} {games.length === 1 ? "match" : "matches"}</span>
        )}
      </div>

      {status === "loading" ? (
        <p className="bp-message"><span className="bp-pulse" /> Checking live games…</p>
      ) : status === "unavailable" ? (
        <p className="bp-message"><CircleDot size={16} /> Live games are temporarily unavailable.</p>
      ) : status === "none" || games.length === 0 ? (
        <p className="bp-message"><Radio size={16} /> No games are live right now.</p>
      ) : (
        <div className="bp-stack">
          {games.map((game) => (
            <button
              className="bp-live-card"
              type="button"
              key={game.eventId || `${game.homeTeam}:${game.awayTeam}:${game.startTime}`}
              onClick={() => onSelect(game)}
              aria-label={`Open live match: ${game.homeTeam} vs ${game.awayTeam}`}
            >
              <span className="bp-league">{game.competition || "Football"}</span>
              <span className="bp-live-row">
                <span className="bp-team bp-team-stacked">
                  <TeamCrest name={game.homeTeam} size={34} />
                  <strong>{game.homeTeam}</strong>
                </span>
                <span className="bp-live-center">
                  <span className="bp-score">
                    {game.homeScore ?? "–"}<i>-</i>{game.awayScore ?? "–"}
                  </span>
                  <span className="bp-minute"><span className="bp-dot" />{game.elapsedTime || "LIVE"}</span>
                </span>
                <span className="bp-team bp-team-stacked">
                  <TeamCrest name={game.awayTeam} size={34} />
                  <strong>{game.awayTeam}</strong>
                </span>
              </span>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}