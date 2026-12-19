import { describe, expect, it } from "vitest";
import { cacheTeamStreams, readStreamCache, STREAM_CACHE_KEY } from "./stream-cache";
import type { StreamLink } from "./types";

describe("team stream cache", () => {
  it("persists streams by normalized team name, including an empty result", () => {
    const storage = window.localStorage;
    const stream: StreamLink = {
      name: "Sport TV",
      matchLink: "https://match.example",
      videoLink: "https://video.example",
      playFlow: "play_sport"
    };

    let cache = cacheTeamStreams(storage, {}, "Porto", [stream]);
    cache = cacheTeamStreams(storage, cache, "Benfica", []);

    expect(readStreamCache(storage)).toEqual({
      porto: { teamName: "Porto", links: [stream] },
      benfica: { teamName: "Benfica", links: [] }
    });
    expect(storage.getItem(STREAM_CACHE_KEY)).toContain("Porto");
  });
});
