import { AlertCircle, CheckCircle2, Clock3, LoaderCircle, WifiOff } from "lucide-react";
import type { FlowRun } from "../lib/types";

const labels = {
  connecting: "Connecting to automation",
  running: "Searching for streams",
  completed: "Stream discovery completed",
  failed: "Flow failed",
  interrupted: "Connection to the server was lost",
  cancelled: "Flow cancelled",
  timed_out: "No response before timeout"
} satisfies Record<FlowRun["status"], string>;

export function FlowStatus({ run }: { run?: FlowRun }) {
  if (!run) {
    return <p className="status-line status-idle"><Clock3 size={16} /> Search has not started</p>;
  }

  const Icon = run.status === "connecting" || run.status === "running"
    ? LoaderCircle
    : run.status === "completed"
      ? CheckCircle2
      : run.status === "interrupted"
        ? WifiOff
        : run.status === "timed_out" || run.status === "failed" || run.status === "cancelled"
          ? AlertCircle
          : Clock3;

  return (
    <div className={`status-line status-${run.status}`}>
      <Icon size={16} className={run.status === "running" || run.status === "connecting" ? "spin" : ""} />
      <span>{labels[run.status]}</span>
      {run.error && <span className="status-error">· {run.error}</span>}
    </div>
  );
}
