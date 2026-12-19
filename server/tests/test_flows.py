from pathlib import Path

from app.flows.loader import load_flow, substitute_flow
from app.models.flow import Flow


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
