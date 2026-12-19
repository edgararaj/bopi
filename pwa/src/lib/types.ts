export type FlowName = string;

export type FlowStatus =
  | "connecting"
  | "running"
  | "completed"
  | "failed"
  | "interrupted"
  | "cancelled"
  | "timed_out";

export interface StreamLink {
  name: string;
  matchLink: string;
  videoLink: string;
  playFlow: string;
}

export interface FlowRun {
  localId: string;
  flow: FlowName;
  teamName: string;
  status: FlowStatus;
  executionId?: string;
  links: StreamLink[];
  outputEvents: number;
  error?: string;
  updatedAt: number;
}

export interface MatchInformation {
  eventId?: string;
  homeTeam: string;
  awayTeam: string;
  homeScore?: number;
  awayScore?: number;
  status: "live" | "scheduled" | "finished" | "unknown";
  elapsedTime?: string;
  startTime?: string;
  competition?: string;
}
