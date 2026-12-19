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


def test_stream_collection_example_flow_loads():
    flow = load_flow(
        "collect_stream_links",
        Path(__file__).parents[2] / "flow_definitions",
    )
    resolved = substitute_flow(flow, {})

    assert len(resolved.operations) == 1
    assert resolved.operations[0].action == "collect_stream_links"
    assert resolved.operations[0].output == "stream_links"
