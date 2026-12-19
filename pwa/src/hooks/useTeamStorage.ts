import { useEffect, useState } from "react";
import { addTeam as addTeamToList, readTeams, TEAM_STORAGE_KEY } from "../lib/teams";

export function useTeamStorage() {
  const [stored, setStored] = useState(() => readTeams(window.localStorage));
  const teams = stored.teams;
  const [error, setError] = useState(stored.error || "");

  useEffect(() => {
    try {
      window.localStorage.setItem(TEAM_STORAGE_KEY, JSON.stringify(teams));
    } catch {
      setError("Teams could not be saved in this browser.");
    }
  }, [teams]);

  function addTeam(name: string): boolean {
    const result = addTeamToList(teams, name);
    if (result.error) {
      setError(result.error);
      return false;
    }
    setError("");
    setStored({ teams: result.teams });
    return true;
  }

  function removeTeam(name: string) {
    setStored((current) => ({
      teams: current.teams.filter((team) => team !== name)
    }));
    setError("");
  }

  return { teams, error, addTeam, removeTeam, clearError: () => setError("") };
}
