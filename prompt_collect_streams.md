# Implementation Task: `collect_stream_links` Flow Action

## Objective

Implement a new flow action named `collect_stream_links` in the existing browser automation project.

The action runs on a webpage that is already displaying an individual sporting event or match.

Its only responsibility is to identify and extract the streaming links available on that page, returning a structured dictionary containing the channel/provider names and their destination URLs.

**Do not implement event discovery, match identification, event navigation, or automatic interaction with other pages.**

The implementation should be generic and work across different websites without depending on specific HTML structures, CSS classes, or frontend frameworks.

## 1. Flow action interface

Expose the functionality through the existing YAML flow execution system:

```yaml
- action: collect_stream_links
  output: stream_links
```

The action should inspect the current browser page and return the discovered streaming links.

Integrate it with the existing action registration and output/variable mechanisms.

Do not create a separate execution system.

## 2. Detection strategy

Use a simple DOM-based detection approach.

### Step 1: Find candidate streaming link buttons

Inspect visible interactive elements, particularly:

- `<a>`
- `<button>`
- `[role="button"]`
- `[role="link"]`

Prioritize elements with visible text matching common channel, TV broadcaster, or streaming channel naming patterns.

Examples of relevant names include:

- Canal 1
- Canal 2 HD
- Canal 6 (HD)
- Channel 1
- Channel 2
- Sport TV
- Sport TV2 PT
- Sport TV+ PT
- DAZN
- ESPN
- Sky Sports
- beIN Sports
- TNT Sports
- Paramount+
- Eurosport
- Eleven Sports
- Fox Sports

Support Portuguese, Spanish, and English naming conventions.

The detection should be case-insensitive and tolerate variations in whitespace, punctuation, and HD/SD suffixes.

Use a configurable or centralized list of common channel/provider keywords and simple regular expressions where appropriate.

Avoid sophisticated semantic classification, LLM-based classification, team-name recognition, or match detection.

### Step 2: Find the surrounding container

For every candidate streaming link, locate its nearest meaningful surrounding DOM container.

The objective is to identify a container that groups related streaming links.

For example, consider this structure:

```html
<div id="tabContent">
    <div class="card">
        <div class="card__header">
            <h4>Links de Streaming</h4>
        </div>

        <div class="card__content">
            <div class="flex flex-wrap gap-2">
                <a href="https://example.com/stream1">
                    <span>Sport TV2 PT</span>
                </a>

                <a href="https://example.com/stream2">
                    <span>Sport TV+ PT</span>
                </a>
            </div>
        </div>
    </div>
</div>
```

The detector should identify the two streaming anchors and collect their names and URLs.

It should not need to know about `card`, `card__content`, `tabContent`, or any other specific class or ID.

Implement a generic container discovery strategy:

1. Starting from a candidate element, inspect its parent.
2. Check whether the parent or one of its ancestors contains other matching streaming links.
3. Prefer the nearest ancestor that groups multiple candidate links together.
4. Avoid selecting an excessively large container containing unrelated navigation links or page content.
5. If only one candidate exists, still allow it to be returned.

The container discovery should be based on DOM relationships and the number of matching links, not hardcoded selectors.

### Step 3: Extract links from the container

Once a suitable container is identified, collect all matching visible links within it.

For each link, extract:

- `name`: visible label or accessible name.
- `url`: resolved absolute destination URL.
- `href`: original href attribute, if useful.
- `text`: normalized visible text.

Use the visible text of nested elements when the anchor itself does not directly contain text.

Resolve relative URLs against the current page URL.

Exclude:
- Empty URLs.
- `#` placeholders.
- `javascript:` URLs.
- Non-interactive elements.
- Hidden elements.
- Duplicate URLs.

Do not navigate to the extracted links.

Do not click the streaming buttons.

## 3. Generic behavior across websites

The implementation must not depend on specific HTML structures.

It should support examples such as:

### Example A: Channel list

```html
<ul>
    <li><a href="/channel1">Canal 1</a></li>
    <li><a href="/channel2">Canal 2 (HD)</a></li>
    <li><a href="/channel3">Canal 3 (HD)</a></li>
</ul>
```

Expected result: three channel links.

### Example B: Streaming buttons inside a card

```html
<div>
    <div>
        <h4>Links de Streaming</h4>
    </div>
    <div>
        <a href="https://example.com/1">Sport TV2 PT</a>
        <a href="https://example.com/2">Sport TV+ PT</a>
    </div>
</div>
```

Expected result: two streaming links.

### Example C: Individual streaming buttons without a common list structure

```html
<div>
    <a href="https://example.com/1">DAZN</a>
</div>

<div>
    <a href="https://example.com/2">ESPN</a>
</div>
```

Expected result: two streaming links.

The detector must not require that all links share the same parent.

### Example D: Unrelated page links

```html
<nav>
    <a href="/">Home</a>
    <a href="/matches">Matches</a>
    <a href="/contact">Contact</a>
</nav>
```

Expected result: no streaming links.

## 4. Result format

Return a normalized structure:

```json
{
    "links": [
        {
            "name": "Sport TV2 PT",
            "url": "https://example.com/stream1"
        },
        {
            "name": "Sport TV+ PT",
            "url": "https://example.com/stream2"
        }
    ],
    "count": 2
}
```

The result must be accessible to subsequent YAML flow actions through the existing output mechanism.

If no links are detected, return an empty list and a count of zero rather than raising an exception.

## 5. Optional visual debugging mode

Implement an optional debugging mode to help validate the detector.

When enabled:

- Highlight matching visible streaming links on the webpage.
- Add a small numbered marker to each matching element.
- Allow the developer to visually distinguish detected links from unrelated buttons.
- Display the extracted name and destination URL in the debugging output.

The overlay must not interfere with the webpage or its interactive elements.

It must not be required for normal execution.

## 6. Implementation architecture

Inspect the existing repository before choosing where to place the implementation.

Keep the implementation small and modular.

A possible structure is:

```text
src/
├── actions/
│   └── collect_stream_links.py
└── detection/
    └── streaming_link_detector.py
```

The detector should be reusable independently of the flow action.

The flow action should simply:
1. Obtain the current page from the existing BrowserManager.
2. Invoke the streaming link detector.
3. Store the result in the configured flow output variable.
4. Return the result.

Do not introduce a new browser manager or separate Playwright instance.

## 7. Testing

Create local HTML fixtures and tests covering:

1. A list of links named Canal 1, Canal 2, etc.
2. Streaming buttons named Sport TV2 PT and Sport TV+ PT.
3. Links grouped inside a common container.
4. Links distributed across separate containers.
5. Unrelated navigation links.
6. Hidden streaming links.
7. Nested spans and icons inside anchors.
8. Relative and absolute URLs.
9. Duplicate URLs.
10. Pages containing no streaming links.

Validate the implementation using the supplied HTML examples.

## 8. Constraints

- Use the existing Python asynchronous Playwright architecture.
- Integrate with the existing FlowExecutor.
- Do not use Selenium.
- Do not navigate to or click extracted links.
- Do not search for matches or event titles.
- Do not interact with the page to reveal additional content.
- Do not implement popup or navigation observation.
- Do not introduce website-specific selectors.
- Do not introduce LLM-based classification.
- Keep the implementation simple, deterministic, and maintainable.

## 9. Expected deliverables

Provide:

1. The `collect_stream_links` flow action.
2. The reusable streaming-link detector.
3. Flow action registration and output integration.
4. A YAML usage example.
5. Local HTML fixtures and automated tests.
6. A short explanation of the detection strategy and its limitations.

Prioritize simplicity and predictable behavior over complex heuristics.