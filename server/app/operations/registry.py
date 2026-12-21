import re
import unicodedata
from difflib import SequenceMatcher

from playwright.async_api import Locator, Page

from app.models.flow import Operation


class LocatorNotFound(RuntimeError):
    pass


_CLUB_PREFIXES = {"ac", "afc", "as", "cf", "fc", "sc", "sl"}


def _words(value: str) -> list[str]:
    normalized = unicodedata.normalize("NFD", value.casefold())
    without_diacritics = "".join(
        character for character in normalized
        if unicodedata.category(character) != "Mn"
    )
    return re.findall(r"[^\W_]+", without_diacritics)


def _same_page_locator(page: Page, operation: Operation) -> Locator:
    if operation.selector:
        return page.locator(operation.selector)
    target = operation.target or operation.text or ""
    if operation.method == "role" or operation.role:
        role = operation.role or "button"
        return page.get_by_role(role, name=target)
    if operation.method == "label":
        return page.get_by_label(target)
    if operation.method == "placeholder":
        return page.get_by_placeholder(target)
    if operation.method == "test_id":
        return page.get_by_test_id(target)
    if operation.method == "css":
        return page.locator(target)
    return page.get_by_text(target, exact=False)


async def _best_word_match(page: Page, operation: Operation) -> Locator | None:
    target = operation.target or operation.text or ""
    target_words = [word for word in _words(target) if word not in _CLUB_PREFIXES]
    if not target_words:
        return None

    target_set = set(target_words)
    target_text = " ".join(target_words)
    best: tuple[tuple[float, ...], Locator] | None = None

    for word in dict.fromkeys(target_words):
        matches = page.get_by_text(word, exact=False)
        for index in range(await matches.count()):
            candidate = matches.nth(index)
            if not await candidate.is_visible():
                continue
            text = " ".join((await candidate.inner_text(timeout=1000)).split())
            candidate_words = [part for part in _words(text) if part not in _CLUB_PREFIXES]
            candidate_set = set(candidate_words)
            overlap = target_set & candidate_set
            if not overlap:
                continue

            similarity = SequenceMatcher(
                None,
                target_text,
                " ".join(candidate_words),
            ).ratio()
            score = (
                float(len(overlap)),
                len(overlap) / len(target_set),
                similarity,
                -float(len(candidate_words)),
            )
            if best is None or score > best[0]:
                best = (score, candidate)

    return best[1] if best else None


async def _fallback_find(page: Page, operation: Operation) -> Locator | None:
    if (
        operation.method != "text"
        or operation.selector
        or operation.role
    ):
        return None
    return await _best_word_match(page, operation)


async def resolve_locator(page: Page, operation: Operation) -> Locator:
    locator = _same_page_locator(page, operation)
    if operation.action != "find":
        await locator.first.wait_for(state="attached")
    count = await locator.count()
    if count == 0 and operation.action == "find":
        fallback = await _fallback_find(page, operation)
        if fallback is not None:
            return fallback
        raise LocatorNotFound(f"find target '{operation.target or operation.text}' was not found")
    if count == 1 and operation.action == "find" and not await locator.first.is_visible():
        fallback = await _fallback_find(page, operation)
        if fallback is not None:
            return fallback
        raise LocatorNotFound(
            f"find target '{operation.target or operation.text}' has no visible match"
        )
    if count > 1:
        target = " ".join((operation.target or operation.text or "").split()).casefold()
        needs_enabled = operation.action in {"click", "type", "fill", "select"} or operation.click
        viewport = page.viewport_size
        candidates: list[tuple[tuple[float, ...], Locator]] = []

        for index in range(count):
            candidate = locator.nth(index)
            if not await candidate.is_visible():
                continue

            enabled = await candidate.is_enabled() if needs_enabled else True
            text = " ".join((await candidate.inner_text(timeout=1000)).split()).casefold() if target else ""
            box = await candidate.bounding_box()

            visible_ratio = 0.0
            center_distance = float("inf")
            area = float("inf")
            if box:
                area = box["width"] * box["height"]
                if viewport:
                    left = max(0.0, box["x"])
                    top = max(0.0, box["y"])
                    right = min(float(viewport["width"]), box["x"] + box["width"])
                    bottom = min(float(viewport["height"]), box["y"] + box["height"])
                    visible_area = max(0.0, right - left) * max(0.0, bottom - top)
                    visible_ratio = visible_area / area if area > 0 else 0.0
                    center_x = box["x"] + box["width"] / 2
                    center_y = box["y"] + box["height"] / 2
                    center_distance = (
                        (center_x - viewport["width"] / 2) ** 2
                        + (center_y - viewport["height"] / 2) ** 2
                    ) ** 0.5

            score = (
                float(enabled),
                float(bool(target) and text == target),
                float(visible_ratio > 0),
                visible_ratio,
                -center_distance,
                -area,
                -float(index),
            )
            candidates.append((score, candidate))

        if not candidates:
            if operation.action == "find":
                fallback = await _fallback_find(page, operation)
                if fallback is not None:
                    return fallback
                raise LocatorNotFound(
                    f"find target '{operation.target or operation.text}' has no visible match"
                )
            raise RuntimeError(f"target '{operation.target or operation.text}' has no visible match")
        locator = max(candidates, key=lambda match: match[0])[1]
    return locator
