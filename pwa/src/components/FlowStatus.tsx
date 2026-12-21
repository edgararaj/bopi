import { AlertCircle, CheckCircle2, Clock3, LoaderCircle, WifiOff } from "lucide-react";
import type { FlowRun } from "../lib/types";

const discoveryLabels = {
  connecting: "Connecting to the automation server",
  running: "Searching for streams",
  completed: "Search finished",
  failed: "Search failed",
  interrupted: "Lost connection to the server",
  cancelled: "Search cancelled",
  timed_out: "The server didn't respond in time"
} satisfies Record<FlowRun["status"], string>;

const playbackLabels = {
  connecting: "Connecting to the automation server",
  running: "Starting playback",
  completed: "Playback started",
  failed: "Playback failed",
  interrupted: "Lost connection to the server",
  cancelled: "Playback cancelled",
  timed_out: "The server didn't respond in time"
} satisfies Record<FlowRun["status"], string>;

export function FlowStatus({ run, kind = "discovery" }: { run?: FlowRun; kind?: "discovery" | "playback" }) {
  if (!run) return null;

  const labels = kind === "playback" ? playbackLabels : discoveryLabels;
  const busy = run.status === "connecting" || run.status === "running";
  const Icon = busy
    ? LoaderCircle
    : run.status === "completed"
      ? CheckCircle2
      : run.status === "interrupted"
        ? WifiOff
        : run.status === "timed_out" || run.status === "failed" || run.status === "cancelled"
          ? AlertCircle
          : Clock3;

  return (
    <div className={`bp-status bp-status-${run.status}`} role="status">
      <Icon size={16} className={busy ? "bp-spin" : ""} />
      <span>{labels[run.status]}</span>
      {run.error && <span className="bp-status-error">· {run.error}</span>}
    </div>
  );
}