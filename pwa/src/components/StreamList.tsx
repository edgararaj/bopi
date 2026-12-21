import { ChevronRight, LoaderCircle, Monitor, Play, Radio, RefreshCw, Volume2 } from "lucide-react";
import type { FlowRun, StreamLink } from "../lib/types";

export function streamKey(link: StreamLink): string {
  return `${link.playFlow}:${link.matchLink}:${link.videoLink}:${link.name}`;
}

type RowState = "idle" | "starting" | "playing";

export function StreamList({
  run,
  onSearch,
  onPlay,
  activeKey,
  playbackStatus
}: {
  run?: FlowRun;
  onSearch: () => void;
  onPlay: (link: StreamLink) => void;
  /** Key (see streamKey) of the stream the user last clicked. */
  activeKey?: string;
  /** Status of the current playback run for this team, if any. */
  playbackStatus?: FlowRun["status"];
}) {
  const searching = run?.status === "connecting" || run?.status === "running";

  // "starting" until the server answers, "playing" once the playback flow reports completed.
  // Change the mapping here if your server signals "playing" earlier (e.g. on "running").
  const activeState: RowState =
    playbackStatus === "connecting" || playbackStatus === "running"
      ? "starting"
      : playbackStatus === "completed"
        ? "playing"
        : "idle";
  const anyStarting = activeKey !== undefined && activeState === "starting";

  return (
    <section className="bp-streams" aria-labelledby="streams-title">
      <div className="bp-section-head">
        <h2 className="bp-section-title" id="streams-title">
          <Monitor size={18} className="bp-accent" /> Available streams
        </h2>
        <button
          className="bp-icon-button"
          type="button"
          onClick={onSearch}
          aria-label={run ? "Search again" : "Find streams"}
          title={run ? "Search again" : "Find streams"}
        >
          <RefreshCw size={15} className={searching ? "bp-spin" : ""} />
        </button>
      </div>

      {run?.links.length ? (
        <>
          <div className="bp-stack bp-stack-tight">
            {run.links.map((link) => {
              const key = streamKey(link);
              const state: RowState = key === activeKey ? activeState : "idle";
              const subtitle = state === "starting" ? "Starting…" : state === "playing" ? "Playing" : "Tap to play";
              return (
                <button
                  type="button"
                  className="bp-stream"
                  data-state={state}
                  key={key}
                  onClick={() => onPlay(link)}
                  disabled={state === "playing" || (anyStarting && state !== "starting")}
                  aria-busy={state === "starting"}
                  title={`Play ${link.name}`}
                >
                  <span className="bp-stream-tile">
                    {state === "starting" ? <LoaderCircle size={19} className="bp-spin" />
                      : state === "playing" ? <Volume2 size={19} />
                        : <Play size={19} fill="currentColor" />}
                  </span>
                  <span className="bp-stream-copy">
                    <strong>{link.name}</strong>
                    <span aria-live="polite">{subtitle}</span>
                  </span>
                  {state === "idle" ? <ChevronRight size={17} className="bp-stream-chevron" /> : null}
                  {state === "playing" ? <span className="bp-dot" /> : null}
                </button>
              );
            })}
          </div>
          {searching && <p className="bp-hint"><Radio size={14} /> More streams may appear while the search continues.</p>}
        </>
      ) : searching ? (
        <div className="bp-empty"><span className="bp-empty-icon"><Radio size={20} className="bp-pulse-icon" /></span><strong>Searching for streams…</strong><span>Results appear here as they're found.</span></div>
      ) : run?.status === "completed" ? (
        <div className="bp-empty"><span className="bp-empty-icon">0</span><strong>No streams found</strong><span>Try again closer to kickoff.</span></div>
      ) : run?.status === "failed" || run?.status === "interrupted" || run?.status === "timed_out" ? (
        <div className="bp-empty"><span className="bp-empty-icon">!</span><strong>The search didn't finish</strong><span>Use the refresh button to try again.</span></div>
      ) : (
        <div className="bp-empty"><span className="bp-empty-icon"><Radio size={20} /></span><strong>Ready to search</strong><span>Tap refresh to look for streams of this match.</span></div>
      )}
    </section>
  );
}