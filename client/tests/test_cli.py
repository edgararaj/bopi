import json
import sys
import time
from pathlib import Path

import pytest
from websockets.exceptions import ConnectionClosedError

sys.path.insert(0, str(Path(__file__).parents[1]))
import cli


def test_cli_parses_dynamic_and_legacy_template_arguments():
    flow, arguments, timeout, _ = cli.parse_arguments([
        "run", "example2",
        "--team-name", "Benfica",
        "--year=2026",
        "--param", "league=Primeira Liga",
    ])

    assert flow == "example2"
    assert arguments == {
        "team_name": "Benfica",
        "year": "2026",
        "league": "Primeira Liga",
    }
    assert timeout > 0


def test_websocket_url_preserves_scheme_and_host():
    assert cli.websocket_url("http://server.local:8000") == "ws://server.local:8000/ws"
    assert cli.websocket_url("https://server.local:8443/path") == "wss://server.local:8443/ws"


def test_client_timeout_resets_after_valid_messages(capsys):
    class DelayedConnection:
        def __init__(self):
            self.events = [
                (0.04, {"type": "heartbeat"}),
                (0.04, {"type": "flow_terminated", "status": "completed"}),
            ]

        def recv(self, timeout):
            delay, event = self.events.pop(0)
            if delay > timeout:
                time.sleep(timeout)
                raise TimeoutError()
            time.sleep(delay)
            return json.dumps(event)

    assert cli.consume_events(DelayedConnection(), 0.06) == 0
    assert "Flow completed successfully." in capsys.readouterr().out


def test_client_times_out_when_no_server_response(capsys):
    class SilentConnection:
        def recv(self, timeout):
            raise TimeoutError()

    assert cli.consume_events(SilentConnection(), 0.1) == 1
    assert "timing out" in capsys.readouterr().err


def test_client_reports_unexpected_disconnect(capsys):
    class DisconnectedConnection:
        def recv(self, timeout):
            raise ConnectionClosedError(None, None)

    assert cli.consume_events(DisconnectedConnection(), 1) == 1
    assert "closed before flow termination" in capsys.readouterr().err


def test_client_presents_channel_names_and_the_current_page_link(capsys):
    class OutputConnection:
        def __init__(self):
            self.events = [
                {
                    "type": "action_output",
                    "action": "collect_stream_links",
                    "output": "stream_links",
                    "data": {
                        "channels": ["Canal 1", "Sport TV2 PT"],
                        "link": "https://event.test/match",
                        "links": [
                            {"name": "Canal 1", "url": "https://video.test/canal-1"},
                            {"name": "Sport TV2 PT", "url": "https://video.test/sport-tv-2"},
                        ],
                        "play_flow": "play_dzeko11",
                        "count": 2,
                    },
                },
                {
                    "type": "action_output",
                    "action": "collect_stream_links",
                    "output": "stream_links",
                    "data": {
                        "channels": [],
                        "link": "https://event.test/other-match",
                        "links": [],
                        "play_flow": "play_pirlotv",
                        "count": 0,
                    },
                },
                {"type": "flow_terminated", "status": "completed"},
            ]

        def recv(self, timeout):
            return json.dumps(self.events.pop(0))

    assert cli.consume_events(OutputConnection(), 1) == 0
    output = capsys.readouterr().out
    assert output.count("[collect_stream_links] Output: stream_links") == 2
    assert "Canal 1" in output
    assert "Sport TV2 PT" in output
    assert output.count("Match page: https://event.test/") == 2
    assert "Play flow: play_dzeko11" in output
    assert "Channel button links:" in output
    assert "https://video.test/canal-1" in output
    assert "No streaming channels found." in output


def test_client_sends_flow_and_arguments(monkeypatch, capsys):
    sent = []

    class FakeConnection:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def send(self, payload):
            sent.append(json.loads(payload))

        def recv(self, timeout):
            return json.dumps({"type": "flow_terminated", "status": "completed"})

    def fake_connect(uri, **kwargs):
        assert uri == "ws://automation.test:8000/ws"
        assert kwargs["additional_headers"] == {"Authorization": "Bearer token"}
        return FakeConnection()

    monkeypatch.setattr(cli, "connect", fake_connect)
    monkeypatch.setenv("AUTOMATION_SERVER_URL", "http://automation.test:8000")
    monkeypatch.setenv("AUTOMATION_API_TOKEN", "token")

    assert cli.main(["example2", "--team-name", "Benfica"]) == 0
    assert sent == [{
        "type": "run_flow",
        "flow": "example2",
        "arguments": {"team_name": "Benfica"},
    }]
    assert "Flow completed successfully." in capsys.readouterr().out


def test_client_reports_failed_termination(capsys):
    class FailedConnection:
        def recv(self, timeout):
            return json.dumps({
                "type": "flow_terminated",
                "status": "failed",
                "error": "navigation failed",
            })

    assert cli.consume_events(FailedConnection(), 1) == 1
    assert "navigation failed" in capsys.readouterr().err


def test_cli_rejects_duplicate_or_missing_argument_values():
    with pytest.raises(SystemExit):
        cli.parse_arguments(["example", "--team-name"])
    with pytest.raises(SystemExit):
        cli.parse_arguments(["example", "--team-name", "A", "--team-name", "B"])
