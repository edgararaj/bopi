import { ArrowUpRight, CirclePlay, Radio, RefreshCw } from "lucide-react";
import type { FlowRun, StreamLink } from "../lib/types";
import { FlowStatus } from "./FlowStatus";

export function StreamList({
  run,
  canStart,
  onSearch,
  onPlay
}: {
  run?: FlowRun;
  canStart: boolean;
  onSearch: () => void;
  onPlay: (link: StreamLink) => void;
}) {
  const searching = run?.status === "connecting" || run?.status === "running";

  return (
    <section className="streams-card">
      <div className="streams-heading">
        <div>
          <div className="section-kicker"><span className="kicker-line" /> STREAM FINDER</div>
          <h2>Available streams</h2>
        </div>
        <button className="secondary-button search-again" type="button" onClick={onSearch} disabled={!canStart}>
          <RefreshCw size={15} /> {run?.status === "failed" || run?.status === "interrupted" || run?.status === "timed_out" ? "Try again" : "Search again"}
        </button>
      </div>

      <div className="flow-status-wrap"><FlowStatus run={run} /></div>

      {run?.links.length ? (
        <>
          <div className="stream-grid">
            {run.links.map((link) => (
              <button
                type="button"
                className="stream-button"
                key={`${link.playFlow}:${link.matchLink}:${link.videoLink}:${link.name}`}
                onClick={() => onPlay(link)}
                disabled={!canStart}
                title={!canStart ? "Wait for the current browser flow to finish" : `Play ${link.name}`}
              >
                <span className="stream-icon"><CirclePlay size={19} /></span>
                <span className="stream-name">{link.name}</span>
                <ArrowUpRight size={16} className="stream-arrow" />
              </button>
            ))}
          </div>
          {searching && <p className="stream-hint"><Radio size={14} /> More links may arrive while discovery continues.</p>}
          {!searching && run.status === "completed" && <p className="stream-hint">{run.links.length} unique stream{run.links.length === 1 ? "" : "s"} found.</p>}
        </>
      ) : searching ? (
        <div className="stream-empty"><span className="search-orbit"><Radio size={20} /></span><strong>Searching for available streams…</strong><span>Results will appear here as the browser finds them.</span></div>
      ) : run?.status === "completed" ? (
        <div className="stream-empty"><span className="empty-glyph">0</span><strong>No streaming links were found.</strong><span>Try again later or check back closer to kickoff.</span></div>
      ) : run?.status === "failed" || run?.status === "interrupted" || run?.status === "timed_out" ? (
        <div className="stream-empty"><span className="empty-glyph">!</span><strong>Stream search did not finish.</strong><span>You can retry the search when the browser is available.</span></div>
      ) : (
        <div className="stream-empty stream-idle"><span className="search-orbit"><Radio size={20} /></span><strong>Ready when you are</strong><span>Start a search to look for channels carrying this team's match.</span></div>
      )}
    </section>
  );
}
