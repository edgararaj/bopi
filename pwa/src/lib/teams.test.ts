import { describe, expect, it } from "vitest";
import { addTeam, DEFAULT_TEAMS, readTeams, TEAM_STORAGE_KEY } from "./teams";

describe("team persistence helpers", () => {
  it("loads saved teams and removes case-insensitive duplicates", () => {
    localStorage.setItem(TEAM_STORAGE_KEY, JSON.stringify(["Porto", "porto", "Benfica"]));

    expect(readTeams(localStorage)).toEqual({ teams: ["Porto", "Benfica"] });
  });

  it("uses example teams and reports malformed saved data", () => {
    localStorage.setItem(TEAM_STORAGE_KEY, "{not-json");

    expect(readTeams(localStorage)).toEqual({
      teams: DEFAULT_TEAMS,
      error: "Saved teams could not be read. The example teams are shown instead."
    });
  });

  it("trims new names and rejects duplicates without changing the list", () => {
    expect(addTeam(["Porto"], "  Benfica  ")).toEqual({ teams: ["Porto", "Benfica"] });
    expect(addTeam(["Porto"], " porto ")).toEqual({
      teams: ["Porto"],
      error: "That team is already saved."
    });
    expect(addTeam(["Porto"], "  ")).toEqual({
      teams: ["Porto"],
      error: "Enter a team name."
    });
  });
});
