import { describe, expect, it, vi } from "vitest";
import { createEspnMatchProvider } from "./match-provider";

describe("ESPN match information provider", () => {
  it("returns a real matching live fixture and its score", async () => {
    const fetcher = vi.fn(async (url: string) => ({
      ok: true,
      status: 200,
      json: async () => String(url).includes("/por.1/")
        ? {
            events: [{
              date: "2026-12-19T18:00Z",
              competitions: [{
                name: "Portuguese Primeira Liga",
                status: { displayClock: "72'", type: { state: "in" } },
                competitors: [
                  { team: { displayName: "FC Porto" }, score: "2" },
                  { team: { displayName: "Benfica" }, score: "1" }
                ]
              }]
            }]
          }
        : { events: [] }
    }));

    await expect(createEspnMatchProvider(fetcher).findMatch("Porto")).resolves.toMatchObject({
      homeTeam: "FC Porto",
      awayTeam: "Benfica",
      homeScore: 2,
      awayScore: 1,
      status: "live",
      elapsedTime: "72'"
    });
  });

  it("returns no match when the public scoreboards have no matching fixture", async () => {
    const fetcher = vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ events: [] })
    }));

    await expect(createEspnMatchProvider(fetcher).findMatch("Porto")).resolves.toBeNull();
  });

  it("returns live fixtures once each and omits scheduled matches", async () => {
    const liveGame = {
      id: "game-1",
      date: "2026-12-19T18:00Z",
      competitions: [{
        name: "Primeira Liga",
        status: { displayClock: "72'", type: { state: "in" } },
        competitors: [
          { homeAway: "home", team: { displayName: "FC Porto" }, score: "2" },
          { homeAway: "away", team: { displayName: "Benfica" }, score: "1" }
        ]
      }]
    };
    const scheduledGame = {
      id: "game-2",
      date: "2026-12-20T18:00Z",
      competitions: [{
        name: "Primeira Liga",
        status: { type: { state: "pre" } },
        competitors: [
          { homeAway: "home", team: { displayName: "Sporting CP" } },
          { homeAway: "away", team: { displayName: "Braga" } }
        ]
      }]
    };
    const fetcher = vi.fn(async (url: string) => ({
      ok: true,
      status: 200,
      json: async () => String(url).includes("/por.1/")
        ? { events: [liveGame, scheduledGame] }
        : String(url).includes("/eng.1/")
          ? { events: [liveGame] }
          : { events: [] }
    }));

    await expect(createEspnMatchProvider(fetcher).findLiveGames()).resolves.toEqual([
      expect.objectContaining({
        eventId: "game-1",
        homeTeam: "FC Porto",
        awayTeam: "Benfica",
        homeScore: 2,
        awayScore: 1,
        status: "live",
        elapsedTime: "72'"
      })
    ]);
  });
});
