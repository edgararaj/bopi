import { ArrowLeft, CircleDot } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { useEffect, useState } from "react";
import { AppHeader } from "../components/AppHeader";
import { FlowStatus } from "../components/FlowStatus";
import { MatchInformation } from "../components/MatchInformation";
import { StreamList, streamKey } from "../components/StreamList";
import { useAppContext } from "../context/AppContext";
import { useMatchInformation } from "../hooks/useMatchInformation";
import type { StreamLink } from "../lib/types";

export function TeamPage({ liveMatch = false }: { liveMatch?: boolean }) {
  const { teamName = "" } = useParams();
  const { teams, getRun, startDiscovery, startPlayback, cancelActiveFlow } = useAppContext();
  const [activeKey, setActiveKey] = useState<string | undefined>(undefined);
  const { match, status: matchStatus } = useMatchInformation(teamName);
  const discoveryRun = getRun("collect", teamName);
  const playbackRun = getRun("play", teamName);
  const isSaved = teams.some((team) => team.toLocaleLowerCase() === teamName.toLocaleLowerCase());
  const discoveryRunning = discoveryRun?.status === "running" || discoveryRun?.status === "connecting";
  const playbackRunning = playbackRun?.status === "running" || playbackRun?.status === "connecting";

  useEffect(() => {
    if (liveMatch && teamName) {
      startDiscovery(teamName);
    }
  }, [liveMatch, startDiscovery, teamName]);

  function handlePlay(link: StreamLink) {
    setActiveKey(streamKey(link));
    startPlayback(teamName, link);
  }

  if (!teamName || (!liveMatch && !isSaved)) {
    return (
      <>
        <AppHeader />
        <main className="bp-page bp-notfound">
          <span className="bp-empty-icon"><CircleDot size={22} /></span>
          <h1>Match not found</h1>
          <p>Go back to the matches list and pick one from there.</p>
          <Link className="bp-back" to="/"><ArrowLeft size={16} /> Back to matches</Link>
        </main>
      </>
    );
  }

  // Playback problems are shown in the status area; "completed" is shown on the stream row itself.
  const showPlaybackStatus = playbackRun && playbackRun.status !== "completed";

  return (
    <>
      <AppHeader />
      <main className="bp-page">
        <Link className="bp-back" to="/"><ArrowLeft size={16} /> Back to matches</Link>

        <MatchInformation teamName={teamName} match={match} status={matchStatus} />

        <StreamList
          run={discoveryRun}
          onSearch={() => { startDiscovery(teamName, true); }}
          onPlay={handlePlay}
          activeKey={activeKey}
          playbackStatus={playbackRun?.status}
        />

        {(discoveryRun || showPlaybackStatus) && (
          <div className="bp-status-area">
            {showPlaybackStatus && <FlowStatus run={playbackRun} kind="playback" />}
            <FlowStatus run={discoveryRun} kind="discovery" />
            {(discoveryRunning || playbackRunning) && (
              <button className="bp-cancel" type="button" onClick={cancelActiveFlow}>
                {playbackRunning ? "Cancel playback" : "Cancel search"}
              </button>
            )}
          </div>
        )}

        <p className="bp-footnote">
          Streams open on the machine running your automation server. Match data refreshes every 5 minutes.
        </p>
      </main>
    </>
  );
}