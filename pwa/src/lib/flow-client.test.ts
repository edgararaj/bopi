import { describe, expect, it, vi } from "vitest";
import { FlowClient, type FlowSocket } from "./flow-client";
import { getWebSocketUrl } from "./config";

class MockSocket implements FlowSocket {
  readyState = 0;
  onopen: FlowSocket["onopen"] = null;
  onmessage: FlowSocket["onmessage"] = null;
  onerror: FlowSocket["onerror"] = null;
  onclose: FlowSocket["onclose"] = null;
  sent: string[] = [];
  closed = false;

  send(data: string) { this.sent.push(data); }
  close() {
    this.closed = true;
    this.readyState = 3;
    this.onclose?.(new CloseEvent("close"));
  }
  open() {
    this.readyState = 1;
    this.onopen?.(new Event("open"));
  }
  message(event: Record<string, unknown>) {
    this.onmessage?.(new MessageEvent("message", { data: JSON.stringify(event) }));
  }
}

function handlers() {
  return {
    onAccepted: vi.fn(),
    onActionOutput: vi.fn(),
    onTerminated: vi.fn(),
    onError: vi.fn(),
    onDisconnected: vi.fn(),
    onTimeout: vi.fn()
  };
}

describe("flow WebSocket client", () => {
  it("uses the PWA hostname for the backend when no URL override is configured", () => {
    expect(getWebSocketUrl()).toBe("ws://raspi.local:8000/ws");
  });

  it("submits the CLI-compatible request and only forwards matching execution events", () => {
    const socket = new MockSocket();
    const callbacks = handlers();
    const client = new FlowClient(() => socket, 30);

    client.start("collect", { team_name: "Benfica" }, callbacks);
    socket.open();
    expect(JSON.parse(socket.sent[0])).toMatchObject({
      type: "run_flow",
      flow: "collect",
      arguments: { team_name: "Benfica" }
    });

    socket.message({ type: "flow_accepted", execution_id: "exec-1" });
    socket.message({ type: "action_output", execution_id: "other", action: "collect_stream_links" });
    socket.message({ type: "action_output", execution_id: "exec-1", action: "collect_stream_links", output: "stream_links", data: { channels: [], link: "https://event.example/match" } });
    socket.message({ type: "flow_terminated", execution_id: "exec-1", status: "completed" });

    expect(callbacks.onAccepted).toHaveBeenCalledWith("exec-1");
    expect(callbacks.onActionOutput).toHaveBeenCalledTimes(1);
    expect(callbacks.onTerminated).toHaveBeenCalledWith("completed", undefined);
    expect(callbacks.onDisconnected).not.toHaveBeenCalled();
  });

  it("submits a dynamic play flow with match, channel, and video arguments", () => {
    const socket = new MockSocket();
    const callbacks = handlers();
    new FlowClient(() => socket, 30).start(
      "play_pirlotv",
      {
        match_link: "https://event.example/match?id=123",
        channel_name: "Sport TV 2",
        video_link: "https://video.example/watch?id=456"
      },
      callbacks
    );
    socket.open();

    expect(JSON.parse(socket.sent[0])).toEqual({
      type: "run_flow",
      flow: "play_pirlotv",
      arguments: {
        match_link: "https://event.example/match?id=123",
        channel_name: "Sport TV 2",
        video_link: "https://video.example/watch?id=456"
      }
    });
  });

  it("sends a cancellation message for a running flow", () => {
    const socket = new MockSocket();
    const callbacks = handlers();
    const connection = new FlowClient(() => socket, 30).start(
      "collect",
      { team_name: "Porto" },
      callbacks
    );
    socket.open();
    connection.cancel();

    expect(socket.sent.map((message) => JSON.parse(message))).toEqual([
      {
        type: "run_flow",
        flow: "collect",
        arguments: { team_name: "Porto" }
      },
      { type: "cancel_flow" }
    ]);
    expect(socket.closed).toBe(false);
  });

  it("sends cancellation after the run request when cancelled before connecting", () => {
    const socket = new MockSocket();
    const callbacks = handlers();
    const connection = new FlowClient(() => socket, 30).start(
      "collect",
      { team_name: "Porto" },
      callbacks
    );
    connection.cancel();
    socket.open();

    expect(socket.sent.map((message) => JSON.parse(message).type)).toEqual([
      "run_flow",
      "cancel_flow"
    ]);
  });

  it("reports an inactivity timeout and a lost connection distinctly", () => {
    vi.useFakeTimers();
    const timeoutSocket = new MockSocket();
    const timeoutHandlers = handlers();
    new FlowClient(() => timeoutSocket, 2).start("play", { link: "https://example.test" }, timeoutHandlers);
    vi.advanceTimersByTime(2000);
    expect(timeoutHandlers.onTimeout).toHaveBeenCalledOnce();
    expect(timeoutSocket.closed).toBe(true);

    const lostSocket = new MockSocket();
    const lostHandlers = handlers();
    new FlowClient(() => lostSocket, 30).start("collect", { team_name: "Porto" }, lostHandlers);
    lostSocket.onclose?.(new CloseEvent("close"));
    expect(lostHandlers.onDisconnected).toHaveBeenCalledOnce();
    vi.useRealTimers();
  });

  it("surfaces server-rejected flow requests", () => {
    const socket = new MockSocket();
    const callbacks = handlers();
    new FlowClient(() => socket, 30).start("play", { link: "https://example.test" }, callbacks);
    socket.message({ type: "error", message: "flow not found" });

    expect(callbacks.onError).toHaveBeenCalledWith("flow not found");
  });
});
