import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { LiveGames } from "./LiveGames";
import type { MatchInformation } from "../lib/types";

describe("live games list", () => {
  it("selects a live fixture from its clickable row", () => {
    const game: MatchInformation = {
      eventId: "game-1",
      homeTeam: "FC Porto",
      awayTeam: "Benfica",
      homeScore: 2,
      awayScore: 1,
      status: "live",
      elapsedTime: "72'",
      competition: "Primeira Liga"
    };
    const onSelect = vi.fn();

    render(<LiveGames games={[game]} status="available" onSelect={onSelect} />);

    fireEvent.click(screen.getByRole("button", {
      name: "Open live match: FC Porto vs Benfica"
    }));
    expect(onSelect).toHaveBeenCalledWith(game);
  });
});
