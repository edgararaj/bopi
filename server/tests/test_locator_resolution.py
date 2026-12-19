import asyncio

import pytest

from app.models.flow import Operation
from app.operations.registry import resolve_locator


class FakeCandidate:
    def __init__(self, *, visible=True, enabled=True, text="", box=None):
        self.visible = visible
        self.enabled = enabled
        self.text = text
        self.box = box

    async def wait_for(self, state):
        assert state == "attached"

    async def is_visible(self):
        return self.visible

    async def is_enabled(self):
        return self.enabled

    async def inner_text(self, timeout=None):
        assert timeout == 1000
        return self.text

    async def bounding_box(self):
        return self.box


class FakeLocator:
    def __init__(self, candidates):
        self.candidates = candidates

    @property
    def first(self):
        return self.candidates[0]

    async def count(self):
        return len(self.candidates)

    def nth(self, index):
        return self.candidates[index]


class FakePage:
    viewport_size = {"width": 1000, "height": 700}

    def __init__(self, candidates):
        self.locator = FakeLocator(candidates)

    def get_by_text(self, target, exact=False):
        assert target == "Continue"
        assert exact is False
        return self.locator


def test_ambiguous_locators_choose_visible_enabled_exact_match_in_viewport():
    hidden = FakeCandidate(
        visible=False,
        text="Continue",
        box={"x": 400, "y": 300, "width": 100, "height": 40},
    )
    partial_match = FakeCandidate(
        text="Continue later",
        box={"x": 450, "y": 320, "width": 100, "height": 40},
    )
    disabled_exact_match = FakeCandidate(
        enabled=False,
        text="Continue",
        box={"x": 450, "y": 320, "width": 100, "height": 40},
    )
    offscreen_exact_match = FakeCandidate(
        text="Continue",
        box={"x": 1200, "y": 320, "width": 100, "height": 40},
    )
    best_match = FakeCandidate(
        text="  Continue ",
        box={"x": 450, "y": 320, "width": 100, "height": 40},
    )
    page = FakePage([
        hidden,
        partial_match,
        disabled_exact_match,
        offscreen_exact_match,
        best_match,
    ])

    selected = asyncio.run(resolve_locator(page, Operation(action="click", target="Continue")))

    assert selected is best_match


def test_ambiguous_locators_use_nearest_viewport_candidate_as_tiebreaker():
    farther = FakeCandidate(
        text="Continue",
        box={"x": 700, "y": 500, "width": 100, "height": 40},
    )
    nearer = FakeCandidate(
        text="Continue",
        box={"x": 450, "y": 320, "width": 100, "height": 40},
    )
    page = FakePage([farther, nearer])

    selected = asyncio.run(resolve_locator(page, Operation(action="click", target="Continue")))

    assert selected is nearer


def test_resolution_still_errors_when_all_matches_are_hidden():
    page = FakePage([FakeCandidate(visible=False), FakeCandidate(visible=False)])

    with pytest.raises(RuntimeError, match="has no visible match"):
        asyncio.run(resolve_locator(page, Operation(action="click", target="Continue")))
