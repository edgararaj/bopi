import asyncio
from types import SimpleNamespace

from app.api import routes
from app.flows.loader import FlowParameterError


class FakeWebSocket:
    def __init__(self, request, *, fail_sends=False, headers=None):
        self.headers = headers or {}
        self.request = request
        self.fail_sends = fail_sends
        self.sent = []
        self.close_codes = []
        self.accepted = False
        self.control_messages = asyncio.Queue()
        self.request_received = False

    async def accept(self):
        self.accepted = True

    async def receive_json(self):
        if not self.request_received:
            self.request_received = True
            return self.request
        return await self.control_messages.get()

    async def send_json(self, payload):
        if self.fail_sends:
            raise RuntimeError("client disconnected")
        self.sent.append(payload)

    async def close(self, code=1000, reason=None):
        self.close_codes.append(code)


def test_websocket_streams_outputs_and_terminal_event(monkeypatch):
    class FakeManager:
        detached = []

        async def submit_replacing(self, flow, arguments, event_queue):
            event_queue.put_nowait({
                "type": "action_output",
                "execution_id": "exec-1",
                "action": "collect_stream_links",
                "output": "stream_links",
                "data": {
                    "channels": [],
                    "link": "https://a.test/match",
                    "links": [],
                    "count": 0,
                    "play_flow": "play_dzeko11",
                },
            })
            event_queue.put_nowait({
                "type": "flow_terminated",
                "execution_id": "exec-1",
                "status": "completed",
            })
            return SimpleNamespace(id="exec-1")

        def detach_event_emitter(self, execution_id):
            self.detached.append(execution_id)

    async def run():
        manager = FakeManager()
        monkeypatch.setattr(routes, "get_manager", lambda: manager)
        monkeypatch.setattr(routes, "API_AUTH_TOKEN", "")
        websocket = FakeWebSocket({
            "type": "run_flow",
            "flow": "example",
            "arguments": {"team_name": "Benfica"},
        })

        await routes.run_flow_websocket(websocket)

        assert [event["type"] for event in websocket.sent] == [
            "flow_accepted", "action_output", "flow_terminated"
        ]
        assert websocket.sent[0]["arguments"] == {"team_name": "Benfica"}
        assert websocket.sent[1]["data"] == {
            "channels": [],
            "link": "https://a.test/match",
            "links": [],
            "count": 0,
            "play_flow": "play_dzeko11",
        }
        assert websocket.close_codes == [1000]
        assert manager.detached == ["exec-1"]

    asyncio.run(run())


def test_websocket_disconnect_detaches_output_without_cancelling_flow(monkeypatch):
    class FakeManager:
        detached = []
        cancelled = False

        async def submit_replacing(self, _flow, _arguments, event_queue):
            assert event_queue is not None
            return SimpleNamespace(id="exec-2")

        def detach_event_emitter(self, execution_id):
            self.detached.append(execution_id)

    async def run():
        manager = FakeManager()
        monkeypatch.setattr(routes, "get_manager", lambda: manager)
        monkeypatch.setattr(routes, "API_AUTH_TOKEN", "")
        websocket = FakeWebSocket({
            "type": "run_flow",
            "flow": "example",
            "arguments": {},
        }, fail_sends=True)

        await routes.run_flow_websocket(websocket)

        assert manager.detached == ["exec-2"]
        assert manager.cancelled is False

    asyncio.run(run())


def test_websocket_reports_missing_arguments(monkeypatch):
    class FakeManager:
        async def submit_replacing(self, *_args, **_kwargs):
            raise FlowParameterError("missing required flow arguments: team_name, year")

    async def run():
        monkeypatch.setattr(routes, "get_manager", lambda: FakeManager())
        monkeypatch.setattr(routes, "API_AUTH_TOKEN", "")
        websocket = FakeWebSocket({
            "type": "run_flow",
            "flow": "example",
            "arguments": {},
        })

        await routes.run_flow_websocket(websocket)

        assert websocket.sent == [{
            "type": "error",
            "message": "missing required flow arguments: team_name, year",
        }]
        assert websocket.close_codes == [4400]

    asyncio.run(run())


def test_websocket_accepts_browser_token_in_first_message(monkeypatch):
    class FakeManager:
        async def submit_replacing(self, flow, arguments, event_queue):
            event_queue.put_nowait({
                "type": "flow_terminated",
                "execution_id": "browser-exec",
                "status": "completed",
            })
            return SimpleNamespace(id="browser-exec")

        def detach_event_emitter(self, _execution_id):
            pass

    async def run():
        monkeypatch.setattr(routes, "get_manager", lambda: FakeManager())
        monkeypatch.setattr(routes, "API_AUTH_TOKEN", "test-token")
        monkeypatch.setattr(routes, "FRONTEND_ORIGINS", {"http://localhost:5173"})
        websocket = FakeWebSocket(
            {
                "type": "run_flow",
                "flow": "example",
                "arguments": {},
                "token": "test-token",
            },
            headers={"origin": "http://localhost:5173"},
        )

        await routes.run_flow_websocket(websocket)

        assert websocket.accepted
        assert websocket.sent[0]["type"] == "flow_accepted"
        assert websocket.close_codes == [1000]

    asyncio.run(run())


def test_websocket_rejects_bad_browser_token_before_submitting(monkeypatch):
    class FakeManager:
        async def submit_replacing(self, *_args, **_kwargs):
            raise AssertionError("unauthorized requests must not submit flows")

    async def run():
        monkeypatch.setattr(routes, "get_manager", lambda: FakeManager())
        monkeypatch.setattr(routes, "API_AUTH_TOKEN", "test-token")
        monkeypatch.setattr(routes, "FRONTEND_ORIGINS", {"http://localhost:5173"})
        websocket = FakeWebSocket(
            {
                "type": "run_flow",
                "flow": "example",
                "arguments": {},
                "token": "wrong-token",
            },
            headers={"origin": "http://localhost:5173"},
        )

        await routes.run_flow_websocket(websocket)

        assert websocket.sent == [{"type": "error", "message": "unauthorized"}]
        assert websocket.close_codes == [4401]

    asyncio.run(run())


def test_websocket_cancel_message_cancels_active_execution(monkeypatch):
    class FakeManager:
        cancelled = []
        detached = []

        async def submit_replacing(self, _flow, _arguments, event_queue):
            self.event_queue = event_queue
            return SimpleNamespace(id="exec-cancel")

        async def cancel(self, execution_id):
            self.cancelled.append(execution_id)
            self.event_queue.put_nowait({
                "type": "flow_terminated",
                "execution_id": execution_id,
                "status": "cancelled",
            })
            return True

        def detach_event_emitter(self, execution_id):
            self.detached.append(execution_id)

    async def run():
        manager = FakeManager()
        monkeypatch.setattr(routes, "get_manager", lambda: manager)
        monkeypatch.setattr(routes, "API_AUTH_TOKEN", "")
        websocket = FakeWebSocket({
            "type": "run_flow",
            "flow": "example",
            "arguments": {},
        })
        websocket.control_messages.put_nowait({"type": "cancel_flow"})

        await routes.run_flow_websocket(websocket)

        assert manager.cancelled == ["exec-cancel"]
        assert websocket.sent[-1] == {
            "type": "flow_terminated",
            "execution_id": "exec-cancel",
            "status": "cancelled",
        }
        assert manager.detached == ["exec-cancel"]

    asyncio.run(run())


def test_websocket_rejects_unconfigured_origin(monkeypatch):
    async def run():
        monkeypatch.setattr(routes, "API_AUTH_TOKEN", "")
        monkeypatch.setattr(routes, "FRONTEND_ORIGINS", {"http://localhost:5173"})
        websocket = FakeWebSocket(
            {"type": "run_flow", "flow": "example", "arguments": {}},
            headers={"origin": "http://untrusted.example"},
        )

        await routes.run_flow_websocket(websocket)

        assert not websocket.accepted
        assert websocket.close_codes == [4403]

    asyncio.run(run())
