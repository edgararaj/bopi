import type { StreamLink } from "./types";

export function appendStreamLinks(existing: StreamLink[], value: unknown): StreamLink[] {
  if (!Array.isArray(value)) {
    return existing;
  }

  const next = [...existing];
  for (const item of value) {
    if (!item || typeof item !== "object") {
      continue;
    }
    const candidate = item as Record<string, unknown>;
    if (typeof candidate.url !== "string" || typeof candidate.name !== "string") {
      continue;
    }
    try {
      const parsed = new URL(candidate.url);
      if (!["http:", "https:"].includes(parsed.protocol)) {
        continue;
      }
    } catch {
      continue;
    }
    if (!next.some((link) => link.url === candidate.url)) {
      next.push({ name: candidate.name.trim() || "Streaming link", url: candidate.url });
    }
  }
  return next;
}
