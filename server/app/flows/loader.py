import re
from pathlib import Path
from pydantic import ValidationError
import yaml

from app.config import FLOW_DIRECTORY
from app.models.flow import Flow


class FlowLoadError(Exception):
    pass


class FlowParameterError(FlowLoadError):
    pass


PLACEHOLDER_PATTERN = re.compile(
    r"\{\{\s*([A-Za-z_][A-Za-z0-9_-]*)\s*\}\}|(?<!\{)\{([A-Za-z_][A-Za-z0-9_-]*)\}(?!\})"
)


def _substitute_string(
    value: str,
    parameters: dict[str, str],
    flow_outputs: set[str],
    missing: set[str],
) -> str:

    def replace(match: re.Match[str]) -> str:
        key = match.group(1) or match.group(2)
        if key in parameters:
            return parameters[key]
        if key in flow_outputs:
            return match.group(0)
        missing.add(key)
        return match.group(0)

    return PLACEHOLDER_PATTERN.sub(replace, value)


def substitute_flow(flow: Flow, parameters: dict[str, str]) -> Flow:
    raw = flow.model_dump()
    flow_outputs = {
        operation["output"]
        for operation in raw["operations"]
        if operation["action"] == "collect_stream_links" and operation.get("output")
    }
    missing: set[str] = set()

    def substitute(value):
        if isinstance(value, str):
            return _substitute_string(value, parameters, flow_outputs, missing)
        if isinstance(value, list):
            return [substitute(item) for item in value]
        if isinstance(value, dict):
            return {key: substitute(item) for key, item in value.items()}
        return value

    substituted = substitute(raw)
    if missing:
        names = ", ".join(sorted(missing))
        raise FlowParameterError(f"missing required flow arguments: {names}")
    return Flow.model_validate(substituted)


def list_flows(directory: Path = FLOW_DIRECTORY) -> list[dict]:
    flows = []
    for path in sorted(directory.glob("*.yaml")):
        try:
            flows.append({"name": path.stem, **flow_summary(load_flow(path.stem, directory))})
        except Exception:
            continue
    return flows


def flow_summary(flow: Flow) -> dict:
    return {
        "description": flow.description,
        "operation_count": len(flow.operations),
    }


def load_flow(name: str, directory: Path = FLOW_DIRECTORY) -> Flow:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise FlowLoadError("invalid flow name")
    path = directory / f"{name}.yaml"
    if not path.is_file():
        raise FlowLoadError(f"flow {name} not found")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise FlowLoadError("flow document must be a mapping")
        raw["name"] = name
        return Flow.model_validate(raw)
    except ValidationError as exc:
        raise FlowLoadError(f"invalid flow: {exc}") from exc
    except yaml.YAMLError as exc:
        raise FlowLoadError(f"invalid YAML: {exc}") from exc
