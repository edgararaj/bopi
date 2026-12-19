from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Operation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["open", "find", "click", "type", "fill", "select", "press", "scroll", "unmute", "mute", "fullscreen", "play_video", "collect_stream_links", "back", "forward", "reload"]
    url: str | None = None
    text: str | None = None
    method: Literal["text", "role", "label", "placeholder", "test_id", "css"] = "text"
    role: str | None = None
    target: str | None = None
    click: bool = False
    value: str | None = None
    key: str | None = None
    selector: str | None = None
    amount: int | None = None
    direction: Literal["up", "down", "top", "bottom"] | None = None
    output: str | None = None
    debug: bool = False
    play_flow: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]+$")

    @model_validator(mode="after")
    def validate_operation(self):
        if self.action == "open" and not self.url:
            raise ValueError("open operation requires url")
        if self.action == "find" and not self.text:
            raise ValueError("find operation requires text")
        if self.action in {"click", "type", "fill", "select", "press", "scroll"}:
            if self.action in {"click", "type", "fill", "select", "scroll"} and not self.target and not self.selector:
                raise ValueError(f"{self.action} operation requires target or selector")
            if self.action == "press" and not self.key:
                raise ValueError("press operation requires key")
            if self.action in {"type", "fill", "select"} and self.value is None:
                raise ValueError(f"{self.action} operation requires value")
        if self.output is not None:
            if self.action != "collect_stream_links":
                raise ValueError("output is only valid for collect_stream_links")
            if not self.output.isidentifier():
                raise ValueError("output must be a valid variable name")
        if self.debug and self.action != "collect_stream_links":
            raise ValueError("debug is only valid for collect_stream_links")
        if self.play_flow is not None and self.action != "collect_stream_links":
            raise ValueError("play_flow is only valid for collect_stream_links")
        return self


class Flow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")
    description: str = ""
    operations: list[Operation] = Field(min_length=1, max_length=200)

    @field_validator("description")
    @classmethod
    def description_limit(cls, value: str) -> str:
        return value[:1000]
