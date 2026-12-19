import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowUpRight, CircleDot, Plus, Radio, ShieldCheck } from "lucide-react";
import { AddTeamDialog } from "../components/AddTeamDialog";
import { LiveGames } from "../components/LiveGames";
import { TeamCard } from "../components/TeamCard";
import { useAppContext } from "../context/AppContext";
import { useLiveGames } from "../hooks/useLiveGames";
import type { MatchInformation } from "../lib/types";

export function teamPath(teamName: string): string {
  return `/team/${encodeURIComponent(teamName)}`;
}

export function liveMatchPath(teamName: string): string {
  return `/match/${encodeURIComponent(teamName)}`;
}

export function HomePage() {
  const navigate = useNavigate();
  const { teams, teamError, addTeam, removeTeam, clearTeamError, startDiscovery, anyFlowRunning } = useAppContext();
  const { games, status: liveGamesStatus } = useLiveGames();
  const [dialogOpen, setDialogOpen] = useState(false);

  function addNewTeam(name: string): boolean {
    const added = addTeam(name);
    if (added) clearTeamError();
    return added;
  }

  function openLiveGame(game: MatchInformation) {
    navigate(liveMatchPath(game.homeTeam));
  }

  return (
    <main className="page home-page">
      <div className="topline">
        <div className="breadcrumb"><span>HOME</span><i>/</i><strong>MY TEAMS</strong></div>
        <div className="topline-status"><span className="online-dot" /> Backend configured</div>
      </div>

      <section className="welcome-panel">
        <div className="welcome-copy">
          <div className="welcome-label"><Radio size={14} /> YOUR MATCHDAY, YOUR WAY</div>
          <h1>Every team.<br /><span>One tap away.</span></h1>
          <p>Pick a club to find the match and discover streams, all in one place.</p>
          <div className="welcome-trust"><ShieldCheck size={15} /> Your teams stay saved on this device</div>
        </div>
        <div className="welcome-score">
          <span className="score-ball"><CircleDot size={37} /></span>
          <span className="score-period"><i /><i /><i /><i /><i /><i /></span>
          <span className="score-caption">YOUR NEXT<br />KICK-OFF</span>
        </div>
        <div className="welcome-watermark">90</div>
      </section>

      <LiveGames
        games={games}
        status={liveGamesStatus}
        onSelect={openLiveGame}
      />

      <div className="section-title-row">
        <div>
          <div className="section-kicker"><span className="kicker-line" /> YOUR CLUBS</div>
          <h2>Saved teams <span className="count-badge">{teams.length}</span></h2>
        </div>
        <button className="primary-button add-team-button" type="button" onClick={() => { clearTeamError(); setDialogOpen(true); }}>
          <Plus size={17} /> Add team
        </button>
      </div>

      {teamError && <p className="inline-notice" role="alert">{teamError}</p>}

      {teams.length ? (
        <div className="team-grid">
          {teams.map((team, index) => (
            <TeamCard
              key={team}
              team={team}
              index={index}
              onSelect={() => {
                startDiscovery(team);
                navigate(teamPath(team));
              }}
              onRemove={() => removeTeam(team)}
            />
          ))}
          <button className="add-card" type="button" onClick={() => setDialogOpen(true)}>
            <span className="add-card-icon"><Plus size={20} /></span>
            <strong>Add another team</strong>
            <span>Keep your matchday close</span>
          </button>
        </div>
      ) : (
        <div className="empty-teams">
          <span className="empty-teams-icon"><CircleDot size={28} /></span>
          <h3>Your watchlist is clear</h3>
          <p>Add the teams you follow and we'll bring their matchday together.</p>
          <button className="primary-button" type="button" onClick={() => setDialogOpen(true)}><Plus size={17} /> Add your first team</button>
        </div>
      )}

      <div className="home-footnote"><span><Radio size={14} /> Stream discovery runs on your automation server.</span><span>{anyFlowRunning ? "A browser flow is currently active" : "Ready for the next match"}</span><ArrowUpRight size={14} /></div>
      <AddTeamDialog open={dialogOpen} onClose={() => setDialogOpen(false)} onAdd={addNewTeam} />
    </main>
  );
}
