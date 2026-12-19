from playwright.async_api import Locator, Page

from app.models.flow import Operation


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


async def resolve_locator(page: Page, operation: Operation) -> Locator:
    locator = _same_page_locator(page, operation)
    await locator.first.wait_for(state="attached")
    count = await locator.count()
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
            raise RuntimeError(f"target '{operation.target or operation.text}' has no visible match")
        locator = max(candidates, key=lambda match: match[0])[1]
    return locator
