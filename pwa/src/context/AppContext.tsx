import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { FlowClient, type FlowConnection, type FlowEvent } from "../lib/flow-client";
import { appendStreamOptions } from "../lib/stream-links";
import { normalizeTeamName } from "../lib/teams";
import { cacheTeamStreams, readStreamCache } from "../lib/stream-cache";
import type { FlowName, FlowRun, StreamLink } from "../lib/types";
import { useTeamStorage } from "../hooks/useTeamStorage";

interface AppContextValue {
  teams: string[];
  teamError: string;
  addTeam: (name: string) => boolean;
  removeTeam: (name: string) => void;
  clearTeamError: () => void;
  runs: Record<string, FlowRun>;
  startDiscovery: (teamName: string, retry?: boolean) => void;
  startPlayback: (teamName: string, stream: StreamLink) => void;
  cancelActiveFlow: () => void;
  getRun: (flow: FlowName, teamName: string) => FlowRun | undefined;
  anyFlowRunning: boolean;
}

const AppContext = createContext<AppContextValue | null>(null);
const makeRunKey = (flow: FlowName, teamName: string) => `${flow}:${normalizeTeamName(teamName)}`;
const runKeyForTeam = (teamName: string) => makeRunKey("collect", teamName);

function newLocalId(): string {
  return globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export function AppProvider({ children }: { children: ReactNode }) {
  const storedTeams = useTeamStorage();
  const [runs, setRuns] = useState<Record<string, FlowRun>>(() => {
    const cache = readStreamCache(window.localStorage);
    return Object.fromEntries(Object.entries(cache).map(([key, cached]) => [
      makeRunKey("collect", cached.teamName),
      {
        localId: `cached-${key}`,
        flow: "collect",
        teamName: cached.teamName,
        status: "completed",
        links: cached.links,
        outputEvents: 0,
        updatedAt: 0
      }
    ]));
  });
  const connections = useRef(new Map<string, FlowConnection>());
  const streamCache = useRef(readStreamCache(window.localStorage));
  const activeFlow = useRef<{ key: string; localId: string; connection?: FlowConnection } | undefined>(undefined);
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
    runKeyFlow: FlowName = flowName,
    force = false
  ) => {
    const key = makeRunKey(runKeyFlow, teamName);
    if (activeFlow.current?.key === key && !force) return;

    const previous = activeFlow.current;
    if (previous) {
      previous.connection?.cancel();
      connections.current.delete(previous.localId);
      updateRuns((current) => {
        const run = current[previous.key];
        return run?.localId === previous.localId
          ? {
            ...current,
            [previous.key]: { ...run, status: "cancelled", updatedAt: Date.now() }
          }
          : current;
      });
      activeFlow.current = undefined;
    }

    const localId = newLocalId();
    const cachedLinks = runKeyFlow === "collect"
      ? streamCache.current[normalizeTeamName(teamName)]?.links ?? []
      : [];
    let collectedLinks = runKeyFlow === "collect" && !force ? cachedLinks : [];
    const initial: FlowRun = {
      localId,
      flow: flowName,
      teamName,
      status: "connecting",
      links: cachedLinks,
      outputEvents: 0,
      updatedAt: Date.now()
    };

    activeFlow.current = { key, localId };
    updateRuns((current) => ({ ...current, [key]: initial }));

    const updateCurrent = (change: (run: FlowRun) => FlowRun) => {
      updateRuns((current) => {
        const existing = current[key];
        return existing?.localId === localId ? { ...current, [key]: change(existing) } : current;
      });
    };

    const onTerminal = (status: FlowRun["status"], error?: string) => {
      connections.current.delete(localId);
      if (activeFlow.current?.localId === localId) {
        activeFlow.current = undefined;
      }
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
        collectedLinks = appendStreamOptions(
          collectedLinks,
          data.channels,
          data.link,
          data.links,
          data.play_flow
        );
        const nextCache = {
          ...streamCache.current,
          [normalizeTeamName(teamName)]: { teamName, links: collectedLinks }
        };
        streamCache.current = nextCache;
        try {
          cacheTeamStreams(
            window.localStorage,
            nextCache,
            teamName,
            collectedLinks
          );
        } catch (error) {
          console.error("Could not save discovered streams to browser storage.", error);
        }
        updateCurrent((run) => ({
          ...run,
          links: collectedLinks,
          outputEvents: run.outputEvents + 1,
          updatedAt: Date.now()
        }));
      },
      onTerminated: (status, error) => onTerminal(status, error),
      onError: (error) => onTerminal("failed", error),
      onDisconnected: () => onTerminal("interrupted"),
      onTimeout: () => onTerminal("timed_out")
    });
    if (activeFlow.current?.localId === localId) {
      activeFlow.current.connection = connection;
      connections.current.set(localId, connection);
    }
  }, [updateRuns]);

  useEffect(() => () => {
    connections.current.forEach((connection) => connection.cancel());
    connections.current.clear();
    activeFlow.current = undefined;
  }, []);

  const startDiscovery = useCallback((teamName: string, retry = false) => {
    const key = runKeyForTeam(teamName);
    const cached = streamCache.current[normalizeTeamName(teamName)];
    if (!retry && cached) {
      if (activeFlow.current && activeFlow.current.key !== key) {
        const previous = activeFlow.current;
        previous.connection?.cancel();
        connections.current.delete(previous.localId);
        activeFlow.current = undefined;
        updateRuns((current) => {
          const run = current[previous.key];
          return run?.localId === previous.localId
            ? {
              ...current,
              [previous.key]: { ...run, status: "cancelled", updatedAt: Date.now() }
            }
            : current;
        });
      }
      return;
    }
    startFlow("collect", teamName, { team_name: teamName }, "collect", retry);
  }, [startFlow, updateRuns]);

  const startPlayback = useCallback((teamName: string, stream: StreamLink) => {
    const flowName = stream.playFlow;
    startFlow(flowName, teamName, {
      match_link: stream.matchLink,
      channel_name: stream.name,
      video_link: stream.videoLink
    }, "play");
  }, [startFlow]);

  const cancelActiveFlow = useCallback(() => {
    const active = activeFlow.current;
    if (!active) return;
    active.connection?.cancel();
    connections.current.delete(active.localId);
    activeFlow.current = undefined;
    updateRuns((current) => {
      const run = current[active.key];
      return run?.localId === active.localId
        ? {
          ...current,
          [active.key]: { ...run, status: "cancelled", updatedAt: Date.now() }
        }
        : current;
    });
  }, [updateRuns]);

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
    cancelActiveFlow,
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
