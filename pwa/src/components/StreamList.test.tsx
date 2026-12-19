import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { StreamList } from "./StreamList";
import type { FlowRun, StreamLink } from "../lib/types";

describe("stream list while discovering", () => {
  it("keeps cached streams enabled and starts playback when selected", () => {
    const stream: StreamLink = {
      name: "Sport TV",
      matchLink: "https://match.example",
      videoLink: "https://video.example",
      playFlow: "play_sport"
    };
    const run: FlowRun = {
      localId: "run-1",
      flow: "collect",
      teamName: "Porto",
      status: "running",
      links: [stream],
      outputEvents: 1,
      updatedAt: Date.now()
    };
    const onSearch = vi.fn();
    const onPlay = vi.fn();

    render(
      <StreamList
        run={run}
        onSearch={onSearch}
        onPlay={onPlay}
      />
    );

    const tryAgainButton = screen.getByRole("button", { name: "Try again" });
    expect(tryAgainButton).toBeEnabled();
    fireEvent.click(tryAgainButton);
    expect(onSearch).toHaveBeenCalledOnce();

    const streamButton = screen.getByRole("button", { name: /Sport TV/i });
    expect(streamButton).toBeEnabled();
    fireEvent.click(streamButton);
    expect(onPlay).toHaveBeenCalledWith(stream);
  });
});
