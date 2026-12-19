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
        viable = []
        for index in range(count):
            candidate = locator.nth(index)
            try:
                if await candidate.is_visible():
                    viable.append(candidate)
            except Exception:
                continue
        if len(viable) == 1:
            locator = viable[0]
        elif not viable:
            raise RuntimeError(f"target '{operation.target or operation.text}' has no visible match")
        else:
            raise RuntimeError(
                f"target '{operation.target or operation.text}' is ambiguous ({len(viable)} visible matches)"
            )
    return locator
