import { useNavigate } from "react-router-dom";
import { AppHeader } from "../components/AppHeader";
import { LiveGames } from "../components/LiveGames";
import { UpcomingMatches } from "../components/UpcomingMatches";
import { useLiveGames } from "../hooks/useLiveGames";
import type { MatchInformation } from "../lib/types";

export function teamPath(teamName: string): string {
  return `/team/${encodeURIComponent(teamName)}`;
}

export function liveMatchPath(teamName: string): string {
  return `/match/${encodeURIComponent(teamName)}`;
}

export function HomePage() {
  const navigate = useNavigate();
  const { games, status } = useLiveGames();
  console.log(games.map((g) => `${g.homeTeam} v ${g.awayTeam}: ${g.status} @ ${g.startTime}`));

  const upcoming = games.filter((game) => game.status === "scheduled");
  const live = games.filter((game) => game.status !== "scheduled" && game.status !== "finished");

  function openMatch(game: MatchInformation) {
    navigate(liveMatchPath(game.homeTeam));
  }

  return (
    <>
      <AppHeader />
      <main className="bp-page">
        <LiveGames games={live} status={status} onSelect={openMatch} />
        <UpcomingMatches matches={upcoming} onSelect={openMatch} />
      </main>
    </>
  );
}