import { describe, expect, it } from "vitest";
import { appendStreamOptions } from "./stream-links";

describe("stream option accumulation", () => {
  it("associates button URLs with channel names and each event's play flow", () => {
    const matchLink = "https://event.example/match";
    const first = appendStreamOptions(
      [],
      ["Sport TV 1", "Canal 1"],
      matchLink,
      [
        { name: "Sport TV 1", url: "https://video.example/sport-tv" },
        { name: "Canal 1", url: "https://video.example/canal-1" }
      ],
      "play_dzeko11"
    );
    const second = appendStreamOptions(
      first,
      ["Canal 1", "ESPN"],
      "https://event.example/other-match",
      [
        { name: "Canal 1", url: "https://video.example/canal-1" },
        { name: "ESPN", url: "https://video.example/espn" }
      ],
      "play_pirlotv"
    );

    expect(second).toEqual([
      {
        name: "Sport TV 1",
        matchLink,
        videoLink: "https://video.example/sport-tv",
        playFlow: "play_dzeko11"
      },
      {
        name: "Canal 1",
        matchLink,
        videoLink: "https://video.example/canal-1",
        playFlow: "play_dzeko11"
      },
      {
        name: "Canal 1",
        matchLink: "https://event.example/other-match",
        videoLink: "https://video.example/canal-1",
        playFlow: "play_pirlotv"
      },
      {
        name: "ESPN",
        matchLink: "https://event.example/other-match",
        videoLink: "https://video.example/espn",
        playFlow: "play_pirlotv"
      }
    ]);
    expect(appendStreamOptions(
      second,
      ["Canal 1"],
      "https://event.example/other-match",
      [{ name: "Canal 1", url: "https://video.example/canal-1" }],
      "play_pirlotv"
    )).toEqual(second);
  });

  it("ignores invalid URLs, flows, and channels without a corresponding button URL", () => {
    const existing = [{
      name: "Canal 1",
      matchLink: "https://event.example/match",
      videoLink: "https://video.example/canal-1",
      playFlow: "play"
    }];
    expect(appendStreamOptions(
      existing,
      ["ESPN"],
      "javascript:alert(1)",
      [{ name: "ESPN", url: "https://video.example/espn" }],
      "play"
    )).toEqual(existing);
    expect(appendStreamOptions(
      existing,
      ["ESPN"],
      "https://event.example/match",
      [{ name: "ESPN", url: "javascript:alert(1)" }],
      "play"
    )).toEqual(existing);
    expect(appendStreamOptions(
      existing,
      ["Canal 2"],
      "https://event.example/match",
      [{ name: "Canal 1", url: "https://video.example/canal-1" }],
      "play"
    )).toEqual(existing);
  });
});
