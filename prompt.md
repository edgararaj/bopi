# Project Specification: Playwright-Based Web Automation Server

## 1. Objective

Develop a fully functional, locally hosted web automation system for a Raspberry Pi 4 Model B (4 GB RAM), running a 64-bit Linux operating system.

The system must allow a client to submit predefined automation flows to a server. The server executes these flows using Playwright, interacting directly with web pages through their DOM, accessibility information and browser APIs.

The user defines workflows through simple YAML files containing ordered operations, such as:

- Opening a website.
- Finding text on a page.
- Clicking links and buttons.
- Filling input fields.
- Navigating between pages.
- Controlling video playback.
- Enabling audio.
- Entering fullscreen.

The server must intelligently manage browser navigation, page loading, element discovery, action completion, retries and unexpected browser events.

**This project must not use any GenAI, LLM, vision model, OCR, screenshot interpretation, mouse simulation or keyboard simulation.**

All browser interaction must be performed exclusively through Playwright.

The final result must be a complete, deployable and usable application, not merely a prototype.

## 2. Target environment and constraints

Target hardware:

- Raspberry Pi 4 Model B.
- 4 GB RAM.
- ARM64 architecture.
- 64-bit Raspberry Pi OS.
- Docker and Docker Compose.

The application must be designed specifically around these constraints.

Use a lightweight browser automation architecture and avoid unnecessary dependencies.

The system should be able to run continuously as a local service.

## 3. Architecture and technology decisions

Use the following technologies. Do not spend time exploring alternative architectures unless an actual implementation obstacle makes one of these choices impractical.

### 3.1. Backend server

Implement the server in:

- Python 3.11.
- FastAPI.
- Uvicorn.
- Playwright Python.
- Pydantic for request and flow validation.
- PyYAML for YAML flow definitions.

Use Playwright's **asynchronous Python API** (`playwright.async_api`) throughout the application.

The server is responsible for:

- Receiving automation requests.
- Loading and validating YAML flows.
- Managing browser sessions.
- Executing flow operations.
- Handling page navigation and browser events.
- Managing execution state.
- Providing execution status and logs.
- Preventing conflicting executions.
- Enforcing global safety limits.

### 3.2. Browser

Use **Playwright Chromium** as the only browser engine.

Run Chromium in headless mode by default.

The browser must run inside the same Docker container as the automation server. Do not create a separate desktop interaction service or browser bridge.

Use Playwright's persistent browser context to maintain browser state between executions where appropriate.

Persist the browser profile outside the container's ephemeral filesystem so that cookies, local storage and other browser state survive server restarts.

Implement browser context configuration with:

- A configurable viewport.
- A consistent user agent.
- Persistent cookies and storage.
- Download handling.
- Popup and new-tab event handling.
- Navigation event monitoring.

Do not expose a remote debugging port to the network.

The browser must be controlled exclusively through Playwright APIs.

### 3.3. Docker deployment

The complete application must run through Docker Compose.

Use an ARM64-compatible Debian 12-based Python image and install the compatible Playwright Chromium browser and its system dependencies.

Do not assume that an x86-only Docker image will work on the Raspberry Pi.

Provide:

- `Dockerfile`.
- `compose.yaml`.
- `.env.example`.
- Installation script.
- Startup script.
- Persistent browser profile storage.
- Persistent execution logs.

The server should be accessible through a configurable HTTP port on the local network.

The Docker container must not require privileged execution.

No host desktop access, Wayland integration, USB input-device permissions or X11 forwarding should be necessary.

## 4. YAML flow definition

### 4.1. Flow format

Users define automation workflows through YAML files.

Each flow contains:

- `name`: Unique flow identifier.
- `description`: Short explanation of the flow.
- `operations`: Ordered list of intended browser operations.

Example:

```yaml
name: example1

description: Open a website and start video playback.

operations:
  - action: open
    url: "https://example.com"

  - action: find
    text: "rice"
    method: text
    click: true

  - action: find
    text: "burghous"
    method: text
    click: true

  - action: click
    target: "play"

  - action: play_video
```

This must be the primary interface for defining automation workflows.

Users should only need to describe what they want the browser to do.

They must not need to specify:

- Mouse coordinates.
- Keyboard events.
- CSS selectors for ordinary text-based interactions.
- Fixed waiting periods.
- Operation-specific timeouts.
- Retry counts.
- Popup-handling procedures.
- Navigation recovery procedures.
- Browser implementation details.

The system must translate each operation into the appropriate Playwright interaction.

### 4.2. Supported operations

Implement the following operations initially:

| Operation | Description |
|---|---|
| `open` | Navigate to a specified URL. |
| `find` | Locate text or an element on the page. |
| `click` | Click a specified element. |
| `type` | Enter text into an input field. |
| `fill` | Fill an input field, replacing its existing value. |
| `select` | Select an option from a dropdown. |
| `press` | Press a key or keyboard shortcut through Playwright. |
| `scroll` | Scroll the page or a specified element through browser APIs. |
| `unmute` | Ensure that video or audio playback is not muted. |
| `mute` | Ensure that video or audio playback is muted. |
| `fullscreen` | Enter fullscreen for the relevant content. |
| `play_video` | Find a visible HTML video and attempt playback, unmute, and native fullscreen. |
| `back` | Navigate to the previous browser history entry. |
| `forward` | Navigate to the next browser history entry. |
| `reload` | Reload the current page. |

All operations must be implemented using Playwright.

The `press` operation is a browser-level keyboard API, not simulated physical keyboard input.

The `scroll` operation must use Playwright's locator or page scrolling APIs, not mouse-wheel simulation.

Keep the initial operation set small and extensible.

### 4.3. Element discovery

The `find` operation must locate elements directly through Playwright.

Support the following methods:

| Method | Implementation |
|---|---|
| `text` | Find elements using `get_by_text()`. |
| `role` | Find elements using `get_by_role()`. |
| `label` | Find form controls using `get_by_label()`. |
| `placeholder` | Find inputs using `get_by_placeholder()`. |
| `test_id` | Find elements using `get_by_test_id()`. |
| `css` | Find elements using a CSS locator. |

For example:

```yaml
- action: find
  text: "rice"
  method: text
  click: true
```

Or:

```yaml
- action: find
  text: "Search"
  method: placeholder
  click: false
```

For role-based discovery:

```yaml
- action: find
  text: "Play"
  method: role
  role: button
  click: true
```

The implementation should prefer accessible locators and semantic information whenever possible.

Avoid relying on fragile CSS selectors when a role, label, placeholder or text locator is available.

The `find` operation should:

1. Construct the appropriate Playwright locator.
2. Check whether the element exists.
3. Determine whether it is visible and interactable.
4. Handle multiple matches appropriately.
5. Scroll the element into view when necessary.
6. Perform the requested interaction if `click: true`.
7. Verify that the expected interaction occurred.

If multiple elements match, do not blindly click the first result. Use visibility, element role, accessible name and surrounding page context to resolve ambiguity. If ambiguity cannot be resolved safely, report it.

The `click` property should default to `false`.

### 4.4. Operation execution

Each operation represents an intended browser outcome, not merely a single API call.

For example:

- `open` must wait for the page to become sufficiently ready.
- `find` must wait for the target element to become available.
- `click` must verify that the interaction produced the expected result.
- `unmute` must check whether the media is already unmuted before changing its state.
- `fullscreen` must check whether the relevant content is already fullscreen.

The execution engine must maintain the current flow position and operation state.

It must not blindly repeat an operation if it has already succeeded.

The engine should preserve the original operation order while allowing safe recovery and continuation when an operation is interrupted.

## 5. Navigation and page loading

This is an important part of the implementation.

The server must not simply call `page.goto()` and immediately execute the next operation.

It must use Playwright's navigation and page lifecycle mechanisms to determine when the page is ready.

### 5.1. Opening websites

For the `open` operation:

1. Validate the URL.
2. Navigate using `page.goto()`.
3. Wait for the appropriate navigation lifecycle state.
4. Confirm that the resulting page has reached a usable state.
5. Continue to the next operation.

Use `domcontentloaded` as the initial navigation milestone, followed by appropriate readiness checks.

Use `load` when relevant, but do not assume that every website requires all network requests to finish.

Do not blindly wait for `networkidle` on every website. Modern websites often maintain persistent network connections, analytics requests or background polling.

Instead, use the following approach:

- Wait for navigation to commit.
- Wait for DOM content to load.
- Wait for the load event where appropriate.
- Use locator-based waiting for elements required by the next operation.
- Detect navigation failures and unexpected redirects.

The agent should not need explicit `wait` operations in ordinary flows.

### 5.2. Page readiness

Implement reusable page-readiness utilities.

These should help determine whether a page is:

- Still navigating.
- Loading its DOM.
- Waiting for application initialization.
- Ready for interaction.
- Blocked by an error page.
- Redirecting.
- Showing a dialog or another blocking browser event.

Do not use arbitrary fixed sleeps as the main mechanism for determining readiness.

Use Playwright's built-in waiting and auto-waiting mechanisms.

### 5.3. Navigation between pages

Playwright navigation must be monitored throughout execution.

Handle:

- Normal navigation.
- Redirects.
- Same-tab navigation.
- New tabs.
- Popups.
- Navigation caused by clicking a link.
- Navigation caused by submitting a form.

If an operation triggers navigation, wait for the resulting page to reach the appropriate readiness state before continuing.

Do not assume that every click results in navigation.

## 6. Autonomous browser event and interruption handling

The application must automatically handle ordinary browser events without requiring the user to define additional operations.

Examples include:

- JavaScript alert dialogs.
- Confirmation dialogs.
- Prompt dialogs.
- New tabs.
- Unexpected popups.
- Redirects.
- Navigation errors.
- Elements becoming detached from the DOM.
- Elements becoming temporarily unavailable.
- Loading interruptions.
- Pages unexpectedly changing state.

### 6.1. Dialog handling

Register Playwright dialog event handlers.

Handle JavaScript dialogs according to their type and context.

Do not automatically accept every confirmation dialog. Dismiss non-essential dialogs where safe, and require explicit authorisation for consequential confirmations.

### 6.2. Popup and tab handling

Monitor newly opened pages through Playwright browser-context events.

Determine whether a new page is:

- An intended destination.
- A legitimate popup required by the workflow.
- An advertisement or unrelated popup.
- A page that should be ignored.

Do not automatically close every new tab.

If a popup is clearly unrelated and does not interfere with the workflow, it may be safely closed.

If the workflow intentionally opens a new tab, switch to that page and continue.

The agent must preserve the correct active page and execution context.

### 6.3. Recovery

If an operation fails because the page changed or an element disappeared:

1. Inspect the current browser and page state.
2. Determine whether navigation occurred.
3. Reconstruct the relevant locator if necessary.
4. Check whether the intended outcome has already occurred.
5. Retry the operation if appropriate.
6. Continue the flow when the operation succeeds.

Do not restart the entire flow unnecessarily.

Recovery must be implemented deterministically using Playwright events, locators, page state and execution history. Do not introduce an AI decision-making component.

## 7. Autonomous waiting, retries and timeouts

Users must never have to specify operation-specific timeouts, sleep durations or retry counts in their YAML files.

Do not require `timeout` or `wait` fields in flow definitions.

Implement a central execution policy that manages timing and retries.

Use Playwright's built-in auto-waiting behaviour for actions such as:

- Clicking.
- Filling inputs.
- Selecting options.
- Waiting for visibility.
- Waiting for elements to become enabled.
- Waiting for navigation.

Use locator assertions and explicit state checks when appropriate.

The execution engine must:

- Wait for elements to become available.
- Wait for navigation when an operation triggers it.
- Recheck elements after DOM changes.
- Detect detached elements.
- Retry transient failures when safe.
- Avoid repeating actions that have already succeeded.

Configure global default action and navigation timeouts centrally.

These values must not be specified in individual flows.

The server must also enforce global safety limits:

- Maximum execution duration.
- Maximum number of retries per operation.
- Maximum number of operation attempts.
- Maximum browser resource consumption where practical.

These limits must be configurable through environment variables.

If a global limit is reached, preserve the execution state and report the reason.

Do not allow infinite retries or endless navigation loops.

## 8. Media playback operations

Implement `unmute`, `mute`, `fullscreen` and `play_video` as dedicated semantic operations.

These operations must not depend on visual recognition or simulated mouse input.

### 8.1. Unmute

The `unmute` operation must:

1. Identify relevant HTML media elements (`video` and `audio`).
2. Determine whether media is currently muted.
3. Enable audio if necessary.
4. Set an appropriate volume level.
5. Verify the resulting media state.

Prefer the media element's DOM properties when available.

If the website uses a custom player, inspect its accessible controls and use Playwright locators to interact with them.

Do not assume that every website uses native HTML video controls.

### 8.4. Play video

The `play_video` operation must search the current page and its frames for a
visible HTML video element, prefer the largest visible video, and attempt to
play it with audio enabled in native fullscreen. It may use the media source
already exposed by the element, but must not extract protected streams, bypass
DRM, or replace the site's playback with a hidden feed.

### 8.2. Mute

The `mute` operation must:

1. Identify the relevant media element.
2. Check whether it is already muted.
3. Mute it if necessary.
4. Verify the resulting state.

### 8.3. Fullscreen

The `fullscreen` operation must:

1. Identify the relevant video or media player.
2. Determine whether fullscreen is already active.
3. If not, locate the player's fullscreen control through accessible DOM information.
4. Activate it through Playwright.
5. Verify that fullscreen has been entered.

Prefer the website's own fullscreen control when available.

Use the Fullscreen API where appropriate, respecting browser user-activation restrictions.

If fullscreen cannot be entered because the website does not expose a usable control or browser restrictions prevent it, report the failure clearly.

### 8.4. Playback state

When relevant, inspect HTML media properties such as:

- `paused`.
- `ended`.
- `muted`.
- `volume`.
- `currentTime`.
- `duration`.
- `readyState`.

Use these properties to verify playback and media state.

Do not assume that a click on a play button means playback has started.

## 9. Execution engine

Implement a dedicated flow execution engine.

Its responsibilities are:

- Load validated flow definitions.
- Maintain operation order.
- Execute operations through Playwright.
- Maintain execution state.
- Handle navigation and browser events.
- Apply retries and global timeout policies.
- Verify operation completion.
- Recover from transient failures.
- Record execution history.

Each operation should have an internal lifecycle:

- `pending`
- `running`
- `completed`
- `failed`
- `skipped`

The execution engine should maintain:

- Current operation index.
- Completed operations.
- Current page.
- Current browser context.
- Relevant navigation events.
- Operation attempts.
- Execution logs.

The engine must be deterministic and must not depend on any AI model.

## 10. Client application

Implement a lightweight Python CLI client that runs directly on another machine or on the Raspberry Pi without Docker.

Example usage:

```bash
automation run example1
```

The client must:

1. Connect to the automation server.
2. Submit the requested flow and parameters.
3. Wait only until the server confirms that the request has been accepted.
4. Display the execution ID.
5. Exit immediately.

The client must not remain running while the flow is executing.

If the server is unavailable, the flow does not exist, the request is invalid or the task cannot be accepted, the client must report the error and exit with a non-zero status.

Support parameter overrides where appropriate:

```bash
automation run example1 --param video_title="Rice video"
```

The client must not implement browser automation itself.

## 11. Server API

Implement the following REST endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Check server availability. |
| GET | `/flows` | List available flows. |
| GET | `/flows/{flow_name}` | Get flow information. |
| POST | `/flows/{flow_name}/run` | Submit a flow. |
| GET | `/executions` | List executions. |
| GET | `/executions/{id}` | Get execution status. |
| POST | `/executions/{id}/cancel` | Cancel an execution. |
| GET | `/executions/{id}/logs` | Retrieve execution logs. |
| GET | `/executions/{id}/trace` | Retrieve the Playwright execution trace. |

A successful submission must return immediately with an execution ID and an accepted status.

Example:

```json
{
  "execution_id": "abc123",
  "status": "accepted"
}
```

The server must maintain execution states:

- `accepted`
- `running`
- `completed`
- `failed`
- `cancelled`

Only one flow should control the persistent browser context at a time.

Initially, reject additional concurrent executions with a clear error rather than allowing conflicting browser interactions.

## 12. Browser session management

Implement persistent browser session management.

The browser should remain running between executions where practical, avoiding unnecessary startup overhead.

Use a persistent browser context with a configurable profile directory.

Persist:

- Cookies.
- Local storage.
- Browser session state where supported.
- Relevant browser preferences.

The system must support clean browser shutdown and recovery after unexpected server termination.

If the browser crashes:

1. Detect the failure.
2. Mark the current operation appropriately.
3. Restart the browser.
4. Recreate the browser context.
5. Restore the persistent profile where possible.
6. Report whether execution can safely resume.

Do not blindly replay operations that may already have produced side effects.

Provide an option to clear the browser profile when necessary.

## 13. Logging and debugging

Every execution must have an associated log containing:

- Execution ID.
- Submitted flow and parameters.
- Current execution state.
- Current operation index.
- Completed operations.
- Browser URL.
- Page title.
- Navigation events.
- Operation attempts.
- Playwright errors.
- Recovery attempts.
- Final outcome or failure reason.

Use Playwright tracing to capture useful execution information.

Enable tracing for failed executions and optionally for all executions through configuration.

Persist trace files and make them accessible through the API.

Provide a configurable retention policy so that traces and logs do not consume unlimited storage.

Do not store unnecessary screenshots. Screenshots may be used for manual debugging, but they must never be used for automated visual interpretation.

## 14. Security and reliability

Implement the following safeguards:

- Validate all flow definitions before execution.
- Validate URLs and restrict navigation to configured domains where practical.
- Do not expose arbitrary code execution through YAML.
- Do not allow arbitrary Python or JavaScript execution through flow definitions.
- Do not expose the browser debugging port to the network.
- Protect the server API with a configurable authentication token.
- Keep browser profile data and execution logs in persistent storage.
- Do not automatically submit passwords or sensitive information unless explicitly authorised.
- Do not perform purchases, send messages, delete data or other consequential actions unless explicitly authorised by the flow.
- Do not automatically accept sensitive confirmation dialogs.
- Prevent conflicting browser sessions.
- Provide execution cancellation.
- Enforce global execution limits.

The flow definitions must only expose explicitly supported operations and parameters.

Where JavaScript evaluation is required internally for media state inspection, keep the implementation restricted to trusted application code and fixed, validated operations. Never execute arbitrary JavaScript supplied by a user through an unrestricted evaluation operation.

## 15. Example flow

Include the following working example:

```yaml
name: example1

description: Open a website and start video playback.

operations:
  - action: open
    url: "https://example.com"

  - action: find
    text: "rice"
    method: text
    click: true

  - action: find
    text: "burghous"
    method: text
    click: true

  - action: click
    target: "play"

  - action: unmute

  - action: fullscreen
```

The system should:

1. Navigate to the specified website.
2. Wait for the page to become ready.
3. Find the text `rice` and click it.
4. Wait for any resulting navigation or page update.
5. Find the text `burghous` and click it.
6. Wait for the resulting page state.
7. Identify and click the playback control.
8. Ensure audio is enabled.
9. Enter fullscreen.
10. Verify the final state.

The YAML must not contain explicit waits or timeouts.

All waiting, navigation handling, retries and verification must be managed by the execution engine.

## 16. Project structure

Use a simple, maintainable structure similar to:

```text
playwright-automation/
├── server/
│   ├── app/
│   │   ├── api/
│   │   ├── browser/
│   │   ├── engine/
│   │   ├── operations/
│   │   ├── flows/
│   │   ├── models/
│   │   └── main.py
│   ├── Dockerfile
│   └── requirements.txt
├── client/
│   ├── cli.py
│   └── requirements.txt
├── flow_definitions/
│   └── example1.yaml
├── data/
│   ├── browser_profile/
│   ├── logs/
│   └── traces/
├── scripts/
│   ├── install.sh
│   ├── start.sh
│   └── stop.sh
├── compose.yaml
├── .env.example
└── README.md
```

Adjust the structure where necessary, but keep the components clearly separated.

## 17. Implementation plan

Implement the actual application incrementally.

### Phase 1 — Browser and Playwright

- Create the ARM64-compatible Docker image.
- Install Playwright and Chromium.
- Verify Chromium starts successfully on the Raspberry Pi.
- Implement persistent browser context management.
- Test basic navigation and page interaction.

### Phase 2 — Flow engine

- Implement YAML loading and validation.
- Implement the operation registry.
- Implement `open`, `find` and `click`.
- Implement navigation and page-readiness handling.
- Implement automatic waiting and retry policies.
- Verify that operations work on real websites.

### Phase 3 — Additional operations

- Implement `type`, `fill`, `select`, `press` and `scroll`.
- Implement `unmute`, `mute` and `fullscreen`.
- Implement browser event and popup handling.
- Implement operation verification.

### Phase 4 — Server and client

- Implement FastAPI.
- Implement execution management.
- Implement the REST API.
- Implement the CLI.
- Verify that the client exits immediately after task acceptance.

### Phase 5 — Reliability and deployment

- Implement logging and Playwright tracing.
- Implement cancellation.
- Implement browser crash recovery.
- Implement security safeguards.
- Measure RAM consumption on the Raspberry Pi.
- Test multiple consecutive executions.
- Document installation and usage.

## 18. Acceptance criteria

The project is considered complete only when:

1. The server starts successfully using Docker Compose on the Raspberry Pi.
2. Chromium runs successfully inside the container on ARM64.
3. Browser sessions persist between executions.
4. The client can submit a flow and exit immediately after acceptance.
5. Flows can be defined through YAML files containing ordered operations.
6. Websites can be opened and navigated using Playwright.
7. Text can be located directly through Playwright locators.
8. Elements can be clicked and interacted with without mouse or keyboard simulation.
9. The system automatically waits for pages and elements to become ready.
10. Users do not need to specify operation timeouts or fixed waiting periods.
11. Navigation, redirects, popups and JavaScript dialogs are handled appropriately.
12. Transient failures can be recovered without unnecessarily restarting the flow.
13. Media playback, audio and fullscreen operations are supported where the website exposes compatible controls.
14. Each operation is verified before being marked complete.
15. Execution logs and Playwright traces are available.
16. The application remains usable within the Raspberry Pi's 4 GB RAM constraints.
17. The complete system can be installed and operated using the documented instructions.

## 19. Development guidelines

- Use Playwright as the sole browser automation technology.
- Do not use any GenAI or LLM.
- Do not use vision models, OCR or screenshot-based interaction.
- Do not use `ydotool`, `xdotool`, PyAutoGUI or similar tools.
- Do not implement mouse or physical keyboard simulation.
- Do not introduce a desktop bridge.
- Do not introduce unnecessary frameworks or abstractions.
- Use Playwright locators and browser APIs directly.
- Prefer accessible roles, labels and text over fragile CSS selectors.
- Use Playwright's auto-waiting and locator assertions instead of arbitrary sleeps.
- Keep the YAML interface simple and declarative.
- Make the execution engine responsible for waiting, retries and recovery.
- Test on the actual Raspberry Pi hardware.
- Document any limitations, particularly with websites that use custom players, shadow DOM, cross-origin frames or anti-automation protections.

### Final instruction

Build the complete application.

Make the necessary implementation decisions yourself according to this specification. Do not stop after producing an architecture proposal, recommendations or isolated code snippets.

Implement the files, run the available tests, fix issues and provide clear instructions for deploying and using the finished system on the Raspberry Pi.

The final result must be a fully operational Playwright-based web automation server with a YAML-driven client interface.
