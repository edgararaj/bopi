import { apiToken, getInactivityTimeoutSeconds, getWebSocketUrl } from "./config";
import type { FlowName } from "./types";

export interface FlowEvent {
  type: string;
  execution_id?: string;
  action?: string;
  output?: string;
  data?: unknown;
  status?: string;
  error?: string;
  message?: string;
}

export interface FlowHandlers {
  onAccepted: (executionId: string) => void;
  onActionOutput: (event: FlowEvent) => void;
  onTerminated: (status: "completed" | "failed" | "interrupted" | "cancelled", error?: string) => void;
  onError: (message: string) => void;
  onDisconnected: () => void;
  onTimeout: () => void;
}

export interface FlowSocket {
  readyState: number;
  onopen: ((event: Event) => void) | null;
  onmessage: ((event: MessageEvent) => void) | null;
  onerror: ((event: Event) => void) | null;
  onclose: ((event: CloseEvent) => void) | null;
  send(data: string): void;
  close(): void;
}

export type FlowSocketFactory = (url: string) => FlowSocket;

export interface FlowConnection {
  close: () => void;
  cancel: () => void;
}

const createSocket: FlowSocketFactory = (url) => new WebSocket(url);

export class FlowClient {
  constructor(
    private readonly socketFactory: FlowSocketFactory = createSocket,
    private readonly inactivityTimeoutSeconds = getInactivityTimeoutSeconds()
  ) {}

  start(flow: FlowName, arguments_: Record<string, string>, handlers: FlowHandlers): FlowConnection {
    let socket: FlowSocket;
    try {
      socket = this.socketFactory(getWebSocketUrl());
    } catch (error) {
      handlers.onError(error instanceof Error ? error.message : "Unable to connect to the backend.");
      return { close: () => undefined, cancel: () => undefined };
    }

    let executionId: string | undefined;
    let terminal = false;
    let cancelRequested = false;
    let timeout: ReturnType<typeof setTimeout>;

    const clearInactivityTimer = () => clearTimeout(timeout);
    const resetInactivityTimer = () => {
      clearInactivityTimer();
      timeout = setTimeout(() => {
        if (terminal) return;
        terminal = true;
        handlers.onTimeout();
        socket.close();
      }, this.inactivityTimeoutSeconds * 1000);
    };
    const fail = (message: string) => {
      if (terminal) return;
      terminal = true;
      clearInactivityTimer();
      handlers.onError(message);
      socket.close();
    };

    resetInactivityTimer();
    socket.onopen = () => {
      try {
        socket.send(JSON.stringify({
          type: "run_flow",
          flow,
          arguments: arguments_,
          ...(apiToken ? { token: apiToken } : {})
        }));
        if (cancelRequested) {
          socket.send(JSON.stringify({ type: "cancel_flow" }));
        }
      } catch {
        fail("The flow request could not be sent to the backend.");
      }
    };
    socket.onmessage = (message) => {
      let event: FlowEvent;
      try {
        const parsed: unknown = JSON.parse(String(message.data));
        if (!parsed || typeof parsed !== "object" || typeof (parsed as FlowEvent).type !== "string") {
          return;
        }
        event = parsed as FlowEvent;
      } catch {
        return;
      }

      resetInactivityTimer();
      if (event.type === "flow_accepted") {
        if (typeof event.execution_id === "string") {
          executionId = event.execution_id;
          handlers.onAccepted(executionId);
        }
        return;
      }
      if (event.type === "error") {
        fail(event.message || "The backend rejected the flow request.");
        return;
      }
      if (!executionId || event.execution_id !== executionId) {
        return;
      }
      if (event.type === "action_output") {
        handlers.onActionOutput(event);
      } else if (event.type === "flow_terminated") {
        terminal = true;
        clearInactivityTimer();
        const status = event.status === "completed"
          ? "completed"
          : event.status === "failed"
            ? "failed"
            : event.status === "cancelled"
              ? "cancelled"
              : "interrupted";
        handlers.onTerminated(status, event.error);
        socket.close();
      }
    };
    socket.onerror = () => {
      if (!terminal) {
        terminal = true;
        clearInactivityTimer();
        handlers.onDisconnected();
      }
    };
    socket.onclose = () => {
      clearInactivityTimer();
      if (!terminal) {
        terminal = true;
        handlers.onDisconnected();
      }
    };

    return {
      close: () => {
        terminal = true;
        clearInactivityTimer();
        socket.close();
      },
      cancel: () => {
        if (terminal || cancelRequested) return;
        cancelRequested = true;
        if (socket.readyState === 1) {
          try {
            socket.send(JSON.stringify({ type: "cancel_flow" }));
          } catch {
            fail("The flow cancellation request could not be sent.");
          }
        }
      }
    };
  }
}
