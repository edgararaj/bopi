import { ArrowUpRight, CircleDot, Radio } from "lucide-react";
import type { MatchInformation as MatchInfo } from "../lib/types";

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
    <section className="live-games-section" aria-labelledby="live-games-title">
      <div className="live-games-heading">
        <div>
          <div className="section-kicker"><span className="kicker-line" /> LIVE MATCHDAY</div>
          <h2 id="live-games-title">Currently playing</h2>
        </div>
        {status === "available" && <span className="live-games-count">{games.length} LIVE</span>}
      </div>

      {status === "loading" ? (
        <p className="live-games-message"><span className="pulse-dot" /> Checking live games…</p>
      ) : status === "unavailable" ? (
        <p className="live-games-message"><CircleDot size={16} /> Live games are temporarily unavailable.</p>
      ) : status === "none" ? (
        <p className="live-games-message"><Radio size={16} /> No games are live right now. Check back during matchday.</p>
      ) : (
        <div className="live-games-grid">
          {games.map((game) => (
            <button
              className="live-game-card"
              type="button"
              key={game.eventId || `${game.homeTeam}:${game.awayTeam}:${game.startTime}`}
              onClick={() => onSelect(game)}
              aria-label={`Open live match: ${game.homeTeam} vs ${game.awayTeam}`}
            >
              <span className="live-game-meta">
                <span>{game.competition || "Football"}</span>
                <span className="live-tag"><Radio size={11} /> LIVE{game.elapsedTime ? ` · ${game.elapsedTime}` : ""}</span>
              </span>
              <span className="live-game-teams">
                <strong>{game.homeTeam}</strong>
                <span className="live-game-score">
                  {game.homeScore ?? "–"} <i>:</i> {game.awayScore ?? "–"}
                </span>
                <strong>{game.awayTeam}</strong>
              </span>
              <span className="live-game-action">Find streams for {game.homeTeam}<ArrowUpRight size={14} /></span>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
