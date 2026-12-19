from pathlib import Path

from app.flows.loader import load_flow, substitute_flow
from app.models.flow import Flow
import pytest
from app.flows.loader import FlowParameterError


def test_example_flow_loads(tmp_path: Path):
    (tmp_path / "example1.yaml").write_text(
        "name: ignored\n"
        "description: Test flow\n"
        "operations:\n"
        "  - action: open\n"
        "    url: https://example.com\n",
        encoding="utf-8",
    )
    flow = load_flow("example1", tmp_path)
    assert flow.name == "example1"
    assert len(flow.operations) == 1


def test_playback_flows_load_from_the_repository_directory():
    assert load_flow("play_dzeko11").name == "play_dzeko11"
    assert load_flow("play_pirlotv").name == "play_pirlotv"


def test_parameters_are_substituted():
    flow = Flow.model_validate({
        "name": "test",
        "operations": [{
            "action": "fill",
            "target": "Search",
            "method": "placeholder",
            "value": "{{ video_title }}",
        }],
    })
    resolved = substitute_flow(flow, {"video_title": "Rice video"})
    assert resolved.operations[0].value == "Rice video"


def test_flow_output_placeholders_are_deferred_until_execution():
    flow = Flow.model_validate({
        "name": "collect",
        "operations": [
            {"action": "collect_stream_links", "output": "stream_links"},
            {"action": "find", "text": "{{ stream_links }}"},
        ],
    })

    resolved = substitute_flow(flow, {})

    assert resolved.operations[1].text == "{{ stream_links }}"


def test_multiple_template_arguments_are_substituted_without_mutating_flow():
    flow = Flow.model_validate({
        "name": "parameterized",
        "operations": [
            {"action": "open", "url": "https://{host}/match"},
            {"action": "find", "text": "{team_name}"},
            {"action": "fill", "target": "Search", "value": "{{ query }}"},
        ],
    })
    original = flow.model_dump()

    resolved = substitute_flow(
        flow,
        {"host": "example.test", "team_name": "Benfica", "query": "sport tv"},
    )

    assert resolved.operations[0].url == "https://example.test/match"
    assert resolved.operations[1].text == "Benfica"
    assert resolved.operations[2].value == "sport tv"
    assert flow.model_dump() == original


def test_all_missing_template_arguments_are_reported():
    flow = Flow.model_validate({
        "name": "parameterized",
        "operations": [
            {"action": "open", "url": "https://{host}/{path}"},
            {"action": "find", "text": "{team_name}"},
        ],
    })

    with pytest.raises(FlowParameterError, match="host, path, team_name"):
        substitute_flow(flow, {})


def test_configured_play_flows_accept_the_shared_playback_arguments():
    flow_directory = Path(__file__).parents[2] / "flow_definitions"
    arguments = {
        "match_link": "https://event.example/match",
        "channel_name": "Canal 1",
        "video_link": "https://video.example/canal-1",
    }

    dzeko_flow = substitute_flow(load_flow("play_dzeko11", flow_directory), arguments)
    assert dzeko_flow.operations[0].url == arguments["match_link"]
    assert dzeko_flow.operations[2].text == arguments["channel_name"]
    assert dzeko_flow.operations[2].click is True
    assert dzeko_flow.operations[3].action == "play_video"

    pirlotv_flow = substitute_flow(load_flow("play_pirlotv", flow_directory), arguments)
    assert pirlotv_flow.operations[0].url == arguments["video_link"]
    assert pirlotv_flow.operations[1].action == "play_video"


def test_stream_collection_example_flow_loads():
    flow = load_flow(
        "collect",
        Path(__file__).parents[2] / "flow_definitions",
    )
    resolved = substitute_flow(flow, {"team_name": "Benfica"})
    collect_operations = [
        operation for operation in resolved.operations
        if operation.action == "collect_stream_links"
    ]

    assert len(collect_operations) == 2
    assert [operation.output for operation in collect_operations] == [
        "stream_links",
        "stream_links",
    ]
    assert [operation.play_flow for operation in collect_operations] == [
        "play_dzeko11",
        "play_pirlotv",
    ]
