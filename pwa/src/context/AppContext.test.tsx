import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useNavigate } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppProvider, useAppContext } from "./AppContext";
import type { FlowSocket } from "../lib/flow-client";

class MockSocket implements FlowSocket {
  readyState = 0;
  onopen: FlowSocket["onopen"] = null;
  onmessage: FlowSocket["onmessage"] = null;
  onerror: FlowSocket["onerror"] = null;
  onclose: FlowSocket["onclose"] = null;
  sent: string[] = [];
  send(data: string) { this.sent.push(data); }
  close() { this.readyState = 3; this.onclose?.(new CloseEvent("close")); }
  open() { this.readyState = 1; this.onopen?.(new Event("open")); }
  message(event: Record<string, unknown>) {
    this.onmessage?.(new MessageEvent("message", { data: JSON.stringify(event) }));
  }
}

function Landing() {
  const { startDiscovery } = useAppContext();
  const navigate = useNavigate();
  return (
    <>
      <button onClick={() => { startDiscovery("Porto"); navigate("/team/Porto"); }}>Open Porto</button>
      <button onClick={() => navigate("/team/Porto")}>Return</button>
    </>
  );
}

function Team() {
  const { getRun, startPlayback } = useAppContext();
  const navigate = useNavigate();
  const run = getRun("collect", "Porto");
  const selectedStream = run?.links[1];
  return (
    <>
      <span data-testid="flow-status">{run?.status || "idle"}</span>
      <span data-testid="flow-links">{run?.links.map((link) => link.name).join(",") || "none"}</span>
      <span data-testid="playback-status">{getRun("play", "Porto")?.status || "idle"}</span>
      <button onClick={() => navigate("/")}>Back</button>
      <button onClick={() => navigate("/team/Porto")}>Return</button>
      <button onClick={() => selectedStream && startPlayback("Porto", selectedStream)}>Play selected stream</button>
    </>
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe("application flow state", () => {
  it("keeps discovery results across navigation and does not resubmit on return", () => {
    const sockets: MockSocket[] = [];
    vi.stubGlobal("WebSocket", class extends MockSocket {
      constructor(_url: string) {
        super();
        sockets.push(this);
      }
    });
    const view = render(
      <AppProvider>
        <MemoryRouter
          initialEntries={["/"]}
          future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
        >
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/team/:teamName" element={<Team />} />
          </Routes>
        </MemoryRouter>
      </AppProvider>
    );

    fireEvent.click(screen.getByRole("button", { name: "Open Porto" }));
    expect(sockets).toHaveLength(1);
    act(() => {
      sockets[0].open();
      sockets[0].message({ type: "flow_accepted", execution_id: "exec-1" });
      sockets[0].message({
        type: "action_output",
        execution_id: "exec-1",
        action: "collect_stream_links",
        output: "stream_links",
        data: {
          channels: ["Canal 1"],
          link: "https://event.test/match",
          links: [{ name: "Canal 1", url: "https://video.test/canal-1" }],
          play_flow: "play_dzeko11"
        }
      });
      sockets[0].message({
        type: "action_output",
        execution_id: "exec-1",
        action: "collect_stream_links",
        output: "stream_links",
        data: {
          channels: ["Canal 2"],
          link: "https://event.test/other-match",
          links: [{ name: "Canal 2", url: "https://video.test/canal-2" }],
          play_flow: "play_pirlotv"
        }
      });
    });
    expect(screen.getByTestId("flow-status")).toHaveTextContent("running");
    expect(screen.getByTestId("flow-links")).toHaveTextContent("Canal 1,Canal 2");

    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    fireEvent.click(screen.getByRole("button", { name: "Return" }));
    expect(sockets).toHaveLength(1);
    expect(screen.getByTestId("flow-links")).toHaveTextContent("Canal 1,Canal 2");

    fireEvent.click(screen.getByRole("button", { name: "Play selected stream" }));
    expect(sockets).toHaveLength(2);
    expect(JSON.parse(sockets[0].sent[1])).toEqual({ type: "cancel_flow" });
    act(() => sockets[0].message({
      type: "flow_terminated",
      execution_id: "exec-1",
      status: "cancelled"
    }));
    expect(screen.getByTestId("flow-status")).toHaveTextContent("cancelled");
    act(() => sockets[1].open());
    expect(JSON.parse(sockets[1].sent[0])).toEqual({
      type: "run_flow",
      flow: "play_pirlotv",
      arguments: {
        match_link: "https://event.test/other-match",
        channel_name: "Canal 2",
        video_link: "https://video.test/canal-2"
      }
    });
    expect(screen.getByTestId("playback-status")).toHaveTextContent("connecting");
    expect(screen.getByTestId("flow-links")).toHaveTextContent("Canal 1,Canal 2");

    view.unmount();
    render(
      <AppProvider>
        <MemoryRouter
          initialEntries={["/team/Porto"]}
          future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
        >
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/team/:teamName" element={<Team />} />
          </Routes>
        </MemoryRouter>
      </AppProvider>
    );
    expect(screen.getByTestId("flow-links")).toHaveTextContent("Canal 1,Canal 2");
    expect(sockets).toHaveLength(2);
  });
});
