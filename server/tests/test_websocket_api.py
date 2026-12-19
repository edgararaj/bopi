import asyncio
from types import SimpleNamespace

from app.api import routes
from app.flows.loader import FlowParameterError


class FakeWebSocket:
    def __init__(self, request, *, fail_sends=False):
        self.headers = {}
        self.request = request
        self.fail_sends = fail_sends
        self.sent = []
        self.close_codes = []

    async def accept(self):
        pass

    async def receive_json(self):
        return self.request

    async def send_json(self, payload):
        if self.fail_sends:
            raise RuntimeError("client disconnected")
        self.sent.append(payload)

    async def close(self, code=1000, reason=None):
        self.close_codes.append(code)


def test_websocket_streams_outputs_and_terminal_event(monkeypatch):
    class FakeManager:
        detached = []

        def submit(self, flow, arguments, event_queue):
            event_queue.put_nowait({
                "type": "action_output",
                "execution_id": "exec-1",
                "action": "collect_stream_links",
                "output": "stream_links",
                "data": {"links": [], "count": 0},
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
        assert websocket.sent[1]["data"] == {"links": [], "count": 0}
        assert websocket.close_codes == [1000]
        assert manager.detached == ["exec-1"]

    asyncio.run(run())


def test_websocket_disconnect_detaches_output_without_cancelling_flow(monkeypatch):
    class FakeManager:
        detached = []
        cancelled = False

        def submit(self, _flow, _arguments, event_queue):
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
        def submit(self, *_args, **_kwargs):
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
