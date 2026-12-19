import { ArrowLeft, CircleDot, Radio } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { FlowStatus } from "../components/FlowStatus";
import { MatchInformation } from "../components/MatchInformation";
import { StreamList } from "../components/StreamList";
import { useAppContext } from "../context/AppContext";
import { useMatchInformation } from "../hooks/useMatchInformation";
import { useEffect, useState } from "react";

export function TeamPage({ liveMatch = false }: { liveMatch?: boolean }) {
  const { teamName = "" } = useParams();
  const { teams, getRun, startDiscovery, startPlayback, cancelActiveFlow } = useAppContext();
  const navigate = useNavigate();
  const [playbackNotice, setPlaybackNotice] = useState("");
  const { match, status: matchStatus } = useMatchInformation(teamName);
  const discoveryRun = getRun("collect", teamName);
  const playbackRun = getRun("play", teamName);
  const isSaved = teams.some((team) => team.toLocaleLowerCase() === teamName.toLocaleLowerCase());
  const discoveryRunning = discoveryRun?.status === "running" || discoveryRun?.status === "connecting";
  const playbackRunning = playbackRun?.status === "running" || playbackRun?.status === "connecting";
  const searchLabel = discoveryRun ? "Try again" : "Find streams";

  useEffect(() => {
    if (liveMatch && teamName) {
      startDiscovery(teamName);
    }
  }, [liveMatch, startDiscovery, teamName]);

  if (!teamName || (!liveMatch && !isSaved)) {
    return (
      <main className="page not-found-page">
        <div className="not-found-icon"><CircleDot size={28} /></div>
        <div className="section-kicker"><span className="kicker-line" /> TEAM NOT FOUND</div>
        <h1>This team isn't in your list.</h1>
        <p>Go back to your teams and choose a saved club.</p>
        <Link className="primary-button" to="/"><ArrowLeft size={17} /> Back to my teams</Link>
      </main>
    );
  }

  return (
    <main className="page team-page">
      <div className="topline">
        <Link className="back-link" to="/"><ArrowLeft size={16} /> All teams</Link>
        <div className="topline-status"><span className="online-dot" /> Automation server</div>
      </div>

      <section className="team-hero">
        <div className="team-hero-mark">{teamName.split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase()}</div>
        <div>
          <div className="welcome-label"><Radio size={14} /> MATCHDAY HUB</div>
          <h1>{teamName}</h1>
          <p>{liveMatch ? "Live match and streams in one place." : "Match information and streams in one place."}</p>
        </div>
        <div className="team-hero-right"><span className="hero-pip" /><span>FOLLOWING</span></div>
      </section>

      <div className="team-content-grid">
        <div className="team-primary-column">
          <MatchInformation teamName={teamName} match={match} status={matchStatus} />
          <StreamList
            run={discoveryRun}
            onSearch={() => { setPlaybackNotice(""); startDiscovery(teamName, true); }}
            onPlay={(link) => {
              setPlaybackNotice(`Launching ${link.name} through the automation browser…`);
              startPlayback(teamName, link);
            }}
          />
        </div>

        <aside className="team-side-column">
          <section className="execution-card">
            <div className="section-kicker"><span className="kicker-line" /> DISCOVERY STATUS</div>
            <div className="execution-head">
              <span className="execution-symbol"><Radio size={18} /></span>
              <div><strong>Stream search</strong><span>collect flow</span></div>
            </div>
            <FlowStatus run={discoveryRun} />
            <p className="execution-copy">
              {discoveryRun?.status === "running" || discoveryRun?.status === "connecting"
                ? "The browser is checking sources. New results appear here as they arrive."
                : discoveryRun?.status === "completed"
                  ? "Search finished. You can play a discovered stream or run another search."
                  : "Search the configured sources for channels carrying this team's match."}
            </p>
            <button className="primary-button full-button" type="button" onClick={() => startDiscovery(teamName, true)}>
              <Radio size={16} /> {searchLabel}
            </button>
            {discoveryRunning && (
              <button className="secondary-button full-button" type="button" onClick={cancelActiveFlow}>
                Cancel search
              </button>
            )}
          </section>

          <section className="playback-card">
            <div className="section-kicker"><span className="kicker-line" /> PLAYBACK</div>
            {playbackRun ? (
              <>
                <div className="playback-title"><span className="playback-pulse" /><strong>{playbackRun.status === "running" || playbackRun.status === "connecting" ? "Starting playback" : playbackRun.status === "completed" ? "Playback flow completed" : playbackRun.status === "failed" ? "Playback failed" : playbackRun.status === "cancelled" ? "Playback cancelled" : playbackRun.status === "timed_out" ? "Playback timed out" : "Playback interrupted"}</strong></div>
                <FlowStatus run={playbackRun} />
                {playbackRun.error && <p className="playback-error">{playbackRun.error}</p>}
                {playbackRunning && (
                  <button className="secondary-button full-button" type="button" onClick={cancelActiveFlow}>
                    Cancel playback
                  </button>
                )}
              </>
            ) : playbackNotice ? (
              <p className="playback-notice"><span className="playback-pulse" />{playbackNotice}</p>
            ) : (
              <p className="playback-empty">Choose a stream to launch it in the automation browser.</p>
            )}
          </section>

          <div className="local-note"><CircleDot size={15} /><span>Playback opens on the machine running your automation server, not in this page.</span></div>
        </aside>
      </div>

      <div className="team-footer"><span>Match data refreshes every 5 minutes.</span><span>Flow events stay with this team while you navigate in the app.</span></div>
      <button className="mobile-back" type="button" onClick={() => navigate("/")} aria-label="Back to teams"><ArrowLeft size={18} /></button>
    </main>
  );
}
