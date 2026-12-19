import re
from urllib.parse import urlparse

from playwright.async_api import Page


CHANNEL_NAME_PATTERNS = (
    r"\bcanal\s*\d+\b",
    r"\bchannel\s*\d+\b",
    r"\bsport\s*tv\s*\+?\s*\d*\b",
    r"\bdazn\b",
    r"\bespn\b",
    r"\bsky\s*sports?\b",
    r"\bbein\s*sports?\b",
    r"\btnt\s*sports?\b",
    r"\bparamount\s*\+",
    r"\beurosport\b",
    r"\beleven\s*sports?\b",
    r"\bfox\s*sports?\b",
    r"\bmovistar\s*(?:plus|\+)?\b",
    r"\bstan\s*sport\b",
    r"\bpeacock\b",
    r"\bviaplay\b",
    r"\bmax\s*sports?\b",
)
CHANNEL_NAME_RE = re.compile("|".join(CHANNEL_NAME_PATTERNS), re.IGNORECASE)

DISCOVER_VISIBLE_INTERACTIVES = r"""
({pattern, overlayId}) => {
  const selector = 'a,button,[role="button"],[role="link"]';
  const interactive = Array.from(document.querySelectorAll(selector))
    .filter(element => !element.closest(`#${overlayId}`));
  const patternRegex = new RegExp(pattern, 'i');
  const records = [];

  for (const element of interactive) {
    let opacity = 1;
    let hidden = false;
    for (let ancestor = element; ancestor; ancestor = ancestor.parentElement) {
      const style = getComputedStyle(ancestor);
      opacity *= Number.parseFloat(style.opacity || '1');
      if (ancestor.hidden || style.display === 'none' ||
          style.visibility === 'hidden' || style.visibility === 'collapse') {
        hidden = true;
        break;
      }
    }

    const rect = element.getBoundingClientRect();
    const visible = !hidden && opacity > 0.02 && rect.width > 0 && rect.height > 0;
    if (!visible) continue;

    const normalize = value => (value || '').replace(/\s+/g, ' ').trim();
    const text = normalize(element.innerText || element.value || '');
    const labelledBy = (element.getAttribute('aria-labelledby') || '')
      .split(/\s+/).filter(Boolean)
      .map(id => document.getElementById(id)?.innerText || '')
      .join(' ');
    const imageAlt = Array.from(element.querySelectorAll('img[alt]'))
      .map(image => image.getAttribute('alt')).join(' ');
    const accessibleName = normalize(
      element.getAttribute('aria-label') || labelledBy ||
      element.getAttribute('title') || element.value || imageAlt || text
    );
    const matchText = normalize([text, accessibleName, element.title].join(' '));
    if (!patternRegex.test(matchText)) continue;

    const anchor = element.matches('a') ? element : element.closest('a');
    const rawHref = element.getAttribute('href') ||
      element.getAttribute('formaction') ||
      element.getAttribute('data-href') ||
      element.getAttribute('data-url') ||
      anchor?.getAttribute('href') || null;
    let url = null;
    if (rawHref) {
      try {
        url = new URL(rawHref, document.baseURI).href;
      } catch {
        url = null;
      }
    }
    const disabled = Boolean(element.disabled) ||
      element.getAttribute('aria-disabled') === 'true';
    const enabled = !disabled && getComputedStyle(element).pointerEvents !== 'none';

    const ancestors = [];
    for (let parent = element.parentElement, depth = 0;
         parent && depth < 8; parent = parent.parentElement, depth++) {
      const contained = interactive.filter(item => parent.contains(item));
      const matchCount = contained.filter(item => {
        const label = normalize([
          item.innerText,
          item.getAttribute('aria-label'),
          item.title,
          item.value
        ].join(' '));
        return patternRegex.test(label);
      }).length;
      const unrelatedCount = contained.length - matchCount;
      if (matchCount >= 2 && unrelatedCount <= Math.max(4, matchCount * 2)) {
        ancestors.push({
          group_size: matchCount,
          unrelated_interactive_count: unrelatedCount,
          text: normalize(parent.innerText).slice(0, 500)
        });
        break;
      }
    }

    records.push({
      tag: element.tagName.toLowerCase(),
      text,
      accessible_name: accessibleName,
      href: rawHref,
      url,
      target: element.getAttribute('target') || anchor?.getAttribute('target') || null,
      visible,
      enabled,
      bounding_rect: {
        x: rect.x, y: rect.y, width: rect.width, height: rect.height
      },
      containers: ancestors
    });
  }
  return records;
}
"""

DRAW_DEBUG_OVERLAY = r"""
({overlayId, links}) => {
  document.getElementById(overlayId)?.remove();
  const overlay = document.createElement('div');
  overlay.id = overlayId;
  overlay.setAttribute('aria-hidden', 'true');
  Object.assign(overlay.style, {
    position: 'fixed', inset: '0', zIndex: '2147483647',
    pointerEvents: 'none'
  });
  links.forEach((link, index) => {
    const marker = document.createElement('div');
    const label = document.createElement('span');
    Object.assign(marker.style, {
      position: 'fixed',
      left: `${link.bounding_rect.x}px`,
      top: `${link.bounding_rect.y}px`,
      width: `${link.bounding_rect.width}px`,
      height: `${link.bounding_rect.height}px`,
      outline: '2px solid #e11d48',
      boxSizing: 'border-box'
    });
    marker.title = `${link.name}\n${link.url}`;
    label.textContent = `${index + 1}: ${link.name}`;
    Object.assign(label.style, {
      position: 'absolute', top: '0', left: '0',
      color: '#fff', background: '#be123c',
      font: '12px sans-serif', maxWidth: '320px',
      overflow: 'hidden', whiteSpace: 'nowrap'
    });
    marker.appendChild(label);
    overlay.appendChild(marker);
  });
  document.documentElement.appendChild(overlay);
}
"""


def _playwright_pattern() -> str:
    return "|".join(f"(?:{pattern})" for pattern in CHANNEL_NAME_PATTERNS)


def _normalize_link(record: dict) -> dict | None:
    url = record.get("url")
    if not isinstance(url, str):
        return None

    original_href = (record.get("href") or "").strip()
    if not original_href or original_href.startswith("#"):
        return None
    if original_href.lower().startswith(("javascript:", "data:", "mailto:", "tel:")):
        return None
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return None

    text = " ".join((record.get("text") or "").split())
    accessible_name = " ".join((record.get("accessible_name") or "").split())
    name = (
        text if CHANNEL_NAME_RE.search(text)
        else accessible_name if CHANNEL_NAME_RE.search(accessible_name)
        else text or accessible_name
    ).strip()
    if not name:
        name = accessible_name
    if not name:
        return None

    return {
        "name": name,
        "url": url,
        "href": original_href,
        "text": text,
        "bounding_rect": record.get("bounding_rect"),
        "containers": record.get("containers", []),
    }


class StreamingLinkDetector:
    async def detect(self, page: Page, *, debug: bool = False) -> dict:
        overlay_id = "stream-link-detector-debug"
        records = await page.evaluate(
            DISCOVER_VISIBLE_INTERACTIVES,
            {"pattern": _playwright_pattern(), "overlayId": overlay_id},
        )

        links = []
        seen_urls = set()
        for record in records:
            if not record.get("visible") or not record.get("enabled"):
                continue
            link = _normalize_link(record)
            if link is None or link["url"] in seen_urls:
                continue
            seen_urls.add(link["url"])
            links.append(link)

        if debug:
            await page.evaluate(
                DRAW_DEBUG_OVERLAY,
                {
                    "overlayId": overlay_id,
                    "links": links,
                },
            )
        else:
            await page.evaluate(
                "overlayId => document.getElementById(overlayId)?.remove()",
                overlay_id,
            )

        public_links = [
            {
                "name": item["name"],
                "url": item["url"],
                "href": item["href"],
                "text": item["text"],
            }
            for item in links
        ]
        return {
            "links": public_links,
            "count": len(public_links),
            **({
                "debug": [
                    {
                        **item,
                        "container": item["containers"][0] if item["containers"] else None,
                    }
                    for item in links
                ],
            } if debug else {}),
        }
