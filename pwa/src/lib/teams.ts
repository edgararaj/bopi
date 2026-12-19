export const TEAM_STORAGE_KEY = "matchday.saved-teams";

export const DEFAULT_TEAMS = ["Porto", "Benfica", "Braga", "Sporting", "Real Madrid"];

export function normalizeTeamName(name: string): string {
  return name.trim().toLocaleLowerCase();
}

export function readTeams(storage: Storage): { teams: string[]; error?: string } {
  try {
    const saved = storage.getItem(TEAM_STORAGE_KEY);
    if (saved === null) {
      return { teams: DEFAULT_TEAMS };
    }

    const parsed: unknown = JSON.parse(saved);
    if (!Array.isArray(parsed) || parsed.some((team) => typeof team !== "string")) {
      throw new Error("Saved teams have an invalid format.");
    }

    const teams: string[] = [];
    for (const team of parsed) {
      const trimmed = team.trim();
      if (trimmed && !teams.some((existing) => normalizeTeamName(existing) === normalizeTeamName(trimmed))) {
        teams.push(trimmed);
      }
    }
    return { teams };
  } catch {
    return {
      teams: DEFAULT_TEAMS,
      error: "Saved teams could not be read. The example teams are shown instead."
    };
  }
}

export function addTeam(teams: string[], name: string): { teams: string[]; error?: string } {
  const trimmed = name.trim();
  if (!trimmed) {
    return { teams, error: "Enter a team name." };
  }
  if (teams.some((team) => normalizeTeamName(team) === normalizeTeamName(trimmed))) {
    return { teams, error: "That team is already saved." };
  }
  return { teams: [...teams, trimmed] };
}
