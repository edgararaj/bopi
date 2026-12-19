import { normalizeTeamName } from "./teams";
import type { StreamLink } from "./types";

export const STREAM_CACHE_KEY = "bopi2.stream-cache.v1";

export interface CachedTeamStreams {
  teamName: string;
  links: StreamLink[];
}

type StreamCache = Record<string, CachedTeamStreams>;

function isStreamLink(value: unknown): value is StreamLink {
  if (!value || typeof value !== "object") return false;
  const link = value as Record<string, unknown>;
  return typeof link.name === "string" &&
    typeof link.matchLink === "string" &&
    typeof link.videoLink === "string" &&
    typeof link.playFlow === "string";
}

export function readStreamCache(storage: Storage): StreamCache {
  try {
    const raw = storage.getItem(STREAM_CACHE_KEY);
    if (!raw) return {};
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return {};

    return Object.fromEntries(
      Object.entries(parsed).flatMap(([key, value]) => {
        if (
          !value ||
          typeof value !== "object" ||
          typeof (value as CachedTeamStreams).teamName !== "string" ||
          !Array.isArray((value as CachedTeamStreams).links) ||
          !(value as CachedTeamStreams).links.every(isStreamLink)
        ) {
          return [];
        }
        return [[key, value as CachedTeamStreams]];
      })
    );
  } catch {
    return {};
  }
}

export function cacheTeamStreams(
  storage: Storage,
  cache: StreamCache,
  teamName: string,
  links: StreamLink[]
): StreamCache {
  const next = {
    ...cache,
    [normalizeTeamName(teamName)]: { teamName, links }
  };
  storage.setItem(STREAM_CACHE_KEY, JSON.stringify(next));
  return next;
}
