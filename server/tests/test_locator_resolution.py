import asyncio

import pytest

from app.models.flow import Operation
from app.operations.registry import LocatorNotFound, resolve_locator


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
        assert target.casefold() == "continue"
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


def test_find_returns_immediately_when_there_is_no_match():
    page = FakePage([])

    with pytest.raises(LocatorNotFound, match="find target 'Continue' was not found"):
        asyncio.run(resolve_locator(page, Operation(action="find", text="Continue")))


def test_find_returns_immediately_when_matching_elements_are_hidden():
    page = FakePage([FakeCandidate(visible=False, text="Continue")])

    with pytest.raises(LocatorNotFound, match="has no visible match"):
        asyncio.run(resolve_locator(page, Operation(action="find", text="Continue")))


class WordMatchLocator:
    def __init__(self, candidates):
        self.candidates = candidates

    @property
    def first(self):
        return self.candidates[0]

    async def count(self):
        return len(self.candidates)

    def nth(self, index):
        return self.candidates[index]


class WordMatchPage:
    viewport_size = {"width": 1000, "height": 700}

    def __init__(self, candidates_by_word):
        self.candidates_by_word = candidates_by_word
        self.queries = []

    def get_by_text(self, target, exact=False):
        self.queries.append(target)
        candidates = self.candidates_by_word.get(target, [])
        return WordMatchLocator(candidates)


def test_find_matches_team_name_against_a_whole_shared_word():
    porto_candidate = FakeCandidate(text="FC Porto")
    page = WordMatchPage({"porto": [porto_candidate]})

    selected = asyncio.run(
        resolve_locator(page, Operation(action="find", text="ABC Porto"))
    )

    assert selected is porto_candidate
    assert "ABC Porto" in page.queries
    assert "porto" in page.queries


def test_find_ignores_club_prefix_when_matching_team_name():
    coimbra_candidate = FakeCandidate(text="Coimbra")
    page = WordMatchPage({"coimbra": [coimbra_candidate]})

    selected = asyncio.run(
        resolve_locator(page, Operation(action="find", text="FC Coimbra"))
    )

    assert selected is coimbra_candidate


def test_find_uses_visible_word_match_when_full_phrase_match_is_hidden():
    porto_candidate = FakeCandidate(text="FC Porto")
    hidden_full_match = FakeCandidate(visible=False, text="ABC Porto")
    page = WordMatchPage({
        "ABC Porto": [hidden_full_match],
        "porto": [porto_candidate],
    })

    selected = asyncio.run(
        resolve_locator(page, Operation(action="find", text="ABC Porto"))
    )

    assert selected is porto_candidate
