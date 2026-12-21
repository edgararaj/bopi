import { useEffect, useState } from "react";
import { matchInformationProvider } from "../lib/match-provider";
import type { MatchInformation } from "../lib/types";

const REFRESH_INTERVAL_MS = 60 * 1000;

export function useLiveGames() {
  const [games, setGames] = useState<MatchInformation[]>([]);
  const [status, setStatus] = useState<"loading" | "available" | "none" | "unavailable">("loading");

  useEffect(() => {
    let active = true;
    let requestId = 0;
    let controller: AbortController | undefined;

    const refresh = async () => {
      controller?.abort();
      const currentController = new AbortController();
      controller = currentController;
      const currentRequestId = ++requestId;
      try {
        const result = await matchInformationProvider.findTodayGames(currentController.signal);
        if (!active || currentRequestId !== requestId) return;
        setGames(result);
        setStatus(result.length ? "available" : "none");
      } catch {
        if (!active || currentController.signal.aborted || currentRequestId !== requestId) return;
        setStatus("unavailable");
      }
    };

    void refresh();
    const interval = window.setInterval(() => void refresh(), REFRESH_INTERVAL_MS);
    return () => {
      active = false;
      controller?.abort();
      window.clearInterval(interval);
    };
  }, []);

  return { games, status };
}