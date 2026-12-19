import type { StreamLink } from "./types";

function isHttpUrl(value: unknown): value is string {
  if (typeof value !== "string") {
    return false;
  }
  try {
    const parsed = new URL(value);
    return ["http:", "https:"].includes(parsed.protocol);
  } catch {
    return false;
  }
}

function normalizeName(value: string): string {
  return value.trim().replace(/\s+/g, " ");
}

export function appendStreamOptions(
  existing: StreamLink[],
  channels: unknown,
  matchLink: unknown,
  channelLinks: unknown,
  playFlow: unknown
): StreamLink[] {
  if (
    !Array.isArray(channels) ||
    !isHttpUrl(matchLink) ||
    !Array.isArray(channelLinks) ||
    typeof playFlow !== "string" ||
    !/^[A-Za-z0-9_-]+$/.test(playFlow)
  ) {
    return existing;
  }

  const channelNames = new Map<string, string>();
  for (const channel of channels) {
    if (typeof channel !== "string") {
      continue;
    }
    const name = normalizeName(channel);
    if (name) {
      channelNames.set(name.toLowerCase(), name);
    }
  }

  const next = [...existing];
  for (const item of channelLinks) {
    if (!item || typeof item !== "object") {
      continue;
    }
    const candidate = item as Record<string, unknown>;
    if (typeof candidate.name !== "string" || !isHttpUrl(candidate.url)) {
      continue;
    }
    const rawName = normalizeName(candidate.name);
    const name = channelNames.get(rawName.toLowerCase());
    if (!name) {
      continue;
    }
    const duplicate = next.some((link) =>
      link.name.toLowerCase() === name.toLowerCase() &&
      link.matchLink === matchLink &&
      link.videoLink === candidate.url &&
      link.playFlow === playFlow
    );
    if (!duplicate) {
      next.push({
        name,
        matchLink,
        videoLink: candidate.url,
        playFlow
      });
    }
  }
  return next;
}
