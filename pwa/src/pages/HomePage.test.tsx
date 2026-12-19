import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppProvider } from "../context/AppContext";
import { TeamPage } from "./TeamPage";
import { matchInformationProvider } from "../lib/match-provider";
import type { FlowSocket } from "../lib/flow-client";
import type { MatchInformation } from "../lib/types";
import { TEAM_STORAGE_KEY } from "../lib/teams";
import { HomePage } from "./HomePage";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  localStorage.clear();
});

describe("saved teams page", () => {
  it("adds, persists, and removes a team", async () => {
    vi.spyOn(matchInformationProvider, "findLiveGames").mockResolvedValue([]);
    render(
      <AppProvider>
        <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <HomePage />
        </MemoryRouter>
      </AppProvider>
    );

    fireEvent.click(screen.getByRole("button", { name: "Add team" }));
    fireEvent.change(screen.getByLabelText("Team name"), { target: { value: "  Ajax  " } });
    fireEvent.click(screen.getByRole("button", { name: "Add to my teams" }));

    expect(screen.getByRole("button", { name: "Open Ajax" })).toBeInTheDocument();
    await waitFor(() => {
      expect(JSON.parse(localStorage.getItem(TEAM_STORAGE_KEY) || "[]")).toContain("Ajax");
    });

    fireEvent.click(screen.getByRole("button", { name: "Remove Ajax" }));
    expect(screen.queryByRole("button", { name: "Open Ajax" })).not.toBeInTheDocument();
    await waitFor(() => {
      expect(JSON.parse(localStorage.getItem(TEAM_STORAGE_KEY) || "[]")).not.toContain("Ajax");
    });
  });

  it("opens a live match page and searches streams with the home team name", async () => {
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
    vi.spyOn(matchInformationProvider, "findLiveGames").mockResolvedValue([game]);
    vi.spyOn(matchInformationProvider, "findMatch").mockResolvedValue(game);

    class MockSocket implements FlowSocket {
      readyState = 0;
      onopen: FlowSocket["onopen"] = null;
      onmessage: FlowSocket["onmessage"] = null;
      onerror: FlowSocket["onerror"] = null;
      onclose: FlowSocket["onclose"] = null;
      sent: string[] = [];
      send(data: string) { this.sent.push(data); }
      close() { this.readyState = 3; }
      open() { this.readyState = 1; this.onopen?.(new Event("open")); }
    }

    const sockets: MockSocket[] = [];
    vi.stubGlobal("WebSocket", class extends MockSocket {
      constructor(_url: string) {
        super();
        sockets.push(this);
      }
    });

    render(
      <AppProvider>
        <MemoryRouter
          initialEntries={["/"]}
          future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
        >
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/match/:teamName" element={<TeamPage liveMatch />} />
          </Routes>
        </MemoryRouter>
      </AppProvider>
    );

    fireEvent.click(await screen.findByRole("button", {
      name: "Open live match: FC Porto vs Benfica"
    }));
    expect(await screen.findByRole("heading", { name: "FC Porto" })).toBeInTheDocument();
    expect(sockets).toHaveLength(1);

    act(() => sockets[0].open());
    expect(JSON.parse(sockets[0].sent[0])).toEqual({
      type: "run_flow",
      flow: "collect",
      arguments: { team_name: "FC Porto" }
    });
  });
});
