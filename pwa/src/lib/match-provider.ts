import type { MatchInformation } from "./types";

export interface MatchInformationProvider {
  findMatch(teamName: string, signal?: AbortSignal): Promise<MatchInformation | null>;
  findLiveGames(signal?: AbortSignal): Promise<MatchInformation[]>;
  /** Live matches plus matches still to be played today (local time), sorted by kickoff. */
  findTodayGames(signal?: AbortSignal): Promise<MatchInformation[]>;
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

function isSameLocalDay(startTime: string | undefined, now: Date): boolean {
  if (!startTime) return false;
  const date = new Date(startTime);
  return !Number.isNaN(date.getTime()) && date.toDateString() === now.toDateString();
}

function byKickoff(a: MatchInformation, b: MatchInformation): number {
  return new Date(a.startTime || 0).getTime() - new Date(b.startTime || 0).getTime();
}

function uniqueGames(events: EspnEvent[], keep: (match: MatchInformation) => boolean): MatchInformation[] {
  const games = new Map<string, MatchInformation>();
  for (const event of events) {
    const match = matchFromEvent(event);
    if (!match || !keep(match)) continue;
    const key = match.eventId || [
      match.homeTeam,
      match.awayTeam,
      match.startTime || ""
    ].join("|");
    games.set(key, match);
  }
  return [...games.values()].sort(byKickoff);
}

function espnDate(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}${month}${day}`;
}

/**
 * ESPN's default scoreboard follows US dates, so around local midnight it can still hold
 * "yesterday". Its date filter only accepts one day per request (ranges return HTTP 400),
 * so this lists the single days to ask for: yesterday and today, plus tomorrow west of UTC.
 */
function scoreboardDays(now: Date): string[] {
  const day = (offset: number) => espnDate(new Date(now.getFullYear(), now.getMonth(), now.getDate() + offset));
  return now.getTimezoneOffset() > 0 ? [day(-1), day(0), day(1)] : [day(-1), day(0)];
}

async function scoreboardEvents(
  fetcher: ScoreboardFetch,
  signal?: AbortSignal,
  days?: string[]
): Promise<EspnEvent[]> {
  const urls = LEAGUES.flatMap((league) =>
    (days ?? [undefined]).map((day) =>
      `${ESPN_BASE}/${league}/scoreboard${day ? `?dates=${day}` : ""}`
    )
  );
  const responses = await Promise.allSettled(
    urls.map(async (url) => {
      const response = await fetcher(url, { signal });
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
      return uniqueGames(events, (match) => match.status === "live");
    },
    async findTodayGames(signal) {
      const now = new Date();
      const events = await scoreboardEvents(fetcher, signal, scoreboardDays(now));
      return uniqueGames(events, (match) =>
        match.status === "live" ||
        (match.status === "scheduled" && isSameLocalDay(match.startTime, now))
      );
    }
  };
}

export const matchInformationProvider = createEspnMatchProvider();