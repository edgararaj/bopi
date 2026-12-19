import type { MatchInformation } from "./types";

export interface MatchInformationProvider {
  findMatch(teamName: string, signal?: AbortSignal): Promise<MatchInformation | null>;
  findLiveGames(signal?: AbortSignal): Promise<MatchInformation[]>;
}

interface EspnTeam {
  displayName?: string;
  name?: string;
  shortDisplayName?: string;
  score?: string;
}

interface EspnCompetition {
  name?: string;
  status?: {
    displayClock?: string;
    type?: { state?: string };
  };
  competitors?: Array<{ team?: EspnTeam; score?: string; homeAway?: "home" | "away" }>;
}

interface EspnEvent {
  id?: string;
  date?: string;
  competitions?: EspnCompetition[];
}

interface EspnScoreboard {
  events?: EspnEvent[];
}

type ScoreboardResponse = Pick<Response, "ok" | "status"> & { json: () => Promise<unknown> };
type ScoreboardFetch = (input: string, init?: RequestInit) => Promise<ScoreboardResponse>;

const LEAGUES = ["por.1", "eng.1", "esp.1", "ita.1", "ger.1", "fra.1", "uefa.champions"];
const ESPN_BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer";

function normalizeName(value: string): string {
  return value.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLocaleLowerCase().trim();
}

function teamNameMatches(candidate: string | undefined, requested: string): boolean {
  if (!candidate) return false;
  const normalizeClub = (name: string) => normalizeName(name)
    .replace(/[.]/g, "")
    .split(/\s+/)
    .filter((part) => !["ac", "afc", "as", "cf", "cp", "fc", "sc", "sl"].includes(part))
    .join(" ");
  return normalizeClub(candidate) === normalizeClub(requested);
}

function parseScore(score: string | undefined): number | undefined {
  if (score === undefined || score === "") return undefined;
  const value = Number(score);
  return Number.isFinite(value) ? value : undefined;
}

function matchFromEvent(event: EspnEvent, teamName?: string): MatchInformation | null {
  const competition = event.competitions?.[0];
  const competitors = competition?.competitors;
  if (!competition || !competitors || competitors.length < 2) return null;

  if (
    teamName &&
    !competitors.some(({ team }) =>
      [team?.displayName, team?.name, team?.shortDisplayName]
        .some((name) => teamNameMatches(name, teamName))
    )
  ) {
    return null;
  }

  const state = competition.status?.type?.state;
  const home = competitors.find((competitor) => competitor.homeAway === "home") || competitors[0];
  const away = competitors.find((competitor) => competitor.homeAway === "away") || competitors[1];
  return {
    eventId: event.id,
    homeTeam: home.team?.displayName || "Home",
    awayTeam: away.team?.displayName || "Away",
    homeScore: parseScore(home.score ?? home.team?.score),
    awayScore: parseScore(away.score ?? away.team?.score),
    status: state === "in" ? "live" : state === "pre" ? "scheduled" : state === "post" ? "finished" : "unknown",
    elapsedTime: competition.status?.displayClock,
    startTime: event.date,
    competition: competition.name
  };
}

async function scoreboardEvents(
  fetcher: ScoreboardFetch,
  signal?: AbortSignal
): Promise<EspnEvent[]> {
  const responses = await Promise.allSettled(
    LEAGUES.map(async (league) => {
      const response = await fetcher(`${ESPN_BASE}/${league}/scoreboard`, { signal });
      if (!response.ok) {
        throw new Error(`Match provider returned HTTP ${response.status}.`);
      }
      return await response.json() as EspnScoreboard;
    })
  );
  const failedCount = responses.filter((response) => response.status === "rejected").length;
  if (failedCount === responses.length) {
    throw new Error("Match information is temporarily unavailable.");
  }
  return responses.flatMap((response) =>
    response.status === "fulfilled" ? response.value.events || [] : []
  );
}

export function createEspnMatchProvider(fetcher: ScoreboardFetch = fetch): MatchInformationProvider {
  return {
    async findMatch(teamName, signal) {
      const events = await scoreboardEvents(fetcher, signal);
      const matches = events
        .map((event) => matchFromEvent(event, teamName))
        .filter((match): match is MatchInformation => match !== null);
      matches.sort((a, b) => {
        if (a.status === "live" && b.status !== "live") return -1;
        if (b.status === "live" && a.status !== "live") return 1;
        if (a.status === "scheduled" && b.status === "finished") return -1;
        if (b.status === "scheduled" && a.status === "finished") return 1;
        return new Date(a.startTime || 0).getTime() - new Date(b.startTime || 0).getTime();
      });
      return matches[0] || null;
    },
    async findLiveGames(signal) {
      const events = await scoreboardEvents(fetcher, signal);
      const games = new Map<string, MatchInformation>();
      for (const event of events) {
        const match = matchFromEvent(event);
        if (!match || match.status !== "live") continue;
        const key = match.eventId || [
          match.homeTeam,
          match.awayTeam,
          match.startTime || ""
        ].join("|");
        games.set(key, match);
      }
      return [...games.values()].sort((a, b) =>
        new Date(a.startTime || 0).getTime() - new Date(b.startTime || 0).getTime()
      );
    }
  };
}

export const matchInformationProvider = createEspnMatchProvider();
