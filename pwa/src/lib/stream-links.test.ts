import { describe, expect, it } from "vitest";
import { appendStreamLinks } from "./stream-links";

describe("stream link accumulation", () => {
  it("keeps earlier event results, deduplicates URLs, and ignores invalid links", () => {
    const first = appendStreamLinks([], [
      { name: "Sport TV 1", url: "https://streams.example/one" }
    ]);
    const second = appendStreamLinks(first, [
      { name: "Canal 1", url: "https://streams.example/two" },
      { name: "Duplicate label", url: "https://streams.example/one" },
      { name: "Unsafe", url: "javascript:alert(1)" },
      { name: "Missing URL" }
    ]);

    expect(second).toEqual([
      { name: "Sport TV 1", url: "https://streams.example/one" },
      { name: "Canal 1", url: "https://streams.example/two" }
    ]);
    expect(appendStreamLinks(second, [])).toEqual(second);
  });
});
