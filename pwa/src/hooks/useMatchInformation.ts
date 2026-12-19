import { useEffect, useState } from "react";
import { matchInformationProvider } from "../lib/match-provider";
import type { MatchInformation } from "../lib/types";

const REFRESH_INTERVAL_MS = 5 * 60 * 1000;

export function useMatchInformation(teamName: string) {
  const [match, setMatch] = useState<MatchInformation | null>(null);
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
        const result = await matchInformationProvider.findMatch(teamName, currentController.signal);
        if (!active || currentRequestId !== requestId) return;
        setMatch(result);
        setStatus(result ? "available" : "none");
      } catch {
        if (!active || currentController.signal.aborted || currentRequestId !== requestId) return;
        setMatch(null);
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
  }, [teamName]);

  return { match, status };
}
