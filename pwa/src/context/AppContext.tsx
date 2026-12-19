import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { FlowClient, type FlowConnection, type FlowEvent } from "../lib/flow-client";
import { appendStreamOptions } from "../lib/stream-links";
import { normalizeTeamName } from "../lib/teams";
import type { FlowName, FlowRun, StreamLink } from "../lib/types";
import { useTeamStorage } from "../hooks/useTeamStorage";

interface AppContextValue {
  teams: string[];
  teamError: string;
  addTeam: (name: string) => boolean;
  removeTeam: (name: string) => void;
  clearTeamError: () => void;
  runs: Record<string, FlowRun>;
  startDiscovery: (teamName: string) => void;
  startPlayback: (teamName: string, stream: StreamLink) => void;
  getRun: (flow: FlowName, teamName: string) => FlowRun | undefined;
  anyFlowRunning: boolean;
}

const AppContext = createContext<AppContextValue | null>(null);
const makeRunKey = (flow: FlowName, teamName: string) => `${flow}:${normalizeTeamName(teamName)}`;

function newLocalId(): string {
  return globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export function AppProvider({ children }: { children: ReactNode }) {
  const storedTeams = useTeamStorage();
  const [runs, setRuns] = useState<Record<string, FlowRun>>({});
  const connections = useRef(new Map<string, FlowConnection>());
  const activeKeys = useRef(new Set<string>());
  const flowClient = useRef(new FlowClient());

  const updateRuns = useCallback((update: (current: Record<string, FlowRun>) => Record<string, FlowRun>) => {
    setRuns((current) => {
      return update(current);
    });
  }, []);

  const startFlow = useCallback((
    flowName: FlowName,
    teamName: string,
    args: Record<string, string>,
    runKeyFlow: FlowName = flowName
  ) => {
    const key = makeRunKey(runKeyFlow, teamName);
    if (activeKeys.current.has(key)) return;

    const localId = newLocalId();
    const initial: FlowRun = {
      localId,
      flow: flowName,
      teamName,
      status: "connecting",
      links: [],
      outputEvents: 0,
      updatedAt: Date.now()
    };

    if (activeKeys.current.size > 0) {
      updateRuns((current) => ({
        ...current,
        [key]: {
          ...initial,
          status: "failed",
          error: "Another flow is using the automation browser. Wait for it to finish, then try again."
        }
      }));
      return;
    }

    activeKeys.current.add(key);
    updateRuns((current) => ({ ...current, [key]: initial }));

    const updateCurrent = (change: (run: FlowRun) => FlowRun) => {
      updateRuns((current) => {
        const existing = current[key];
        return existing?.localId === localId ? { ...current, [key]: change(existing) } : current;
      });
    };

    const onTerminal = (status: FlowRun["status"], error?: string) => {
      activeKeys.current.delete(key);
      connections.current.delete(localId);
      updateCurrent((run) => ({ ...run, status, error, updatedAt: Date.now() }));
    };

    const connection = flowClient.current.start(flowName, args, {
      onAccepted: (executionId) => updateCurrent((run) => ({
        ...run,
        executionId,
        status: "running",
        updatedAt: Date.now()
      })),
      onActionOutput: (event: FlowEvent) => {
        if (flowName !== "collect" || event.action !== "collect_stream_links" || event.output !== "stream_links") {
          return;
        }
        const data = event.data && typeof event.data === "object"
          ? event.data as Record<string, unknown>
          : {};
        updateCurrent((run) => ({
          ...run,
          links: appendStreamOptions(
            run.links,
            data.channels,
            data.link,
            data.links,
            data.play_flow
          ),
          outputEvents: run.outputEvents + 1,
          updatedAt: Date.now()
        }));
      },
      onTerminated: (status, error) => onTerminal(status, error),
      onError: (error) => onTerminal("failed", error),
      onDisconnected: () => onTerminal("interrupted"),
      onTimeout: () => onTerminal("timed_out")
    });
    if (activeKeys.current.has(key)) {
      connections.current.set(localId, connection);
    }
  }, [updateRuns]);

  useEffect(() => () => {
    connections.current.forEach((connection) => connection.close());
    connections.current.clear();
    activeKeys.current.clear();
  }, []);

  const startDiscovery = useCallback((teamName: string) => {
    startFlow("collect", teamName, { team_name: teamName });
  }, [startFlow]);

  const startPlayback = useCallback((teamName: string, stream: StreamLink) => {
    const flowName = stream.playFlow;
    startFlow(flowName, teamName, {
      match_link: stream.matchLink,
      channel_name: stream.name,
      video_link: stream.videoLink
    }, "play");
  }, [startFlow]);

  const getRun = useCallback((flow: FlowName, teamName: string) =>
    runs[makeRunKey(flow, teamName)], [runs]);

  const value: AppContextValue = {
    teams: storedTeams.teams,
    teamError: storedTeams.error,
    addTeam: storedTeams.addTeam,
    removeTeam: storedTeams.removeTeam,
    clearTeamError: storedTeams.clearError,
    runs,
    startDiscovery,
    startPlayback,
    getRun,
    anyFlowRunning: Object.values(runs).some((run) => run.status === "connecting" || run.status === "running")
  };

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useAppContext(): AppContextValue {
  const value = useContext(AppContext);
  if (!value) throw new Error("useAppContext must be used inside AppProvider.");
  return value;
}
