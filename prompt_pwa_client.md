# Build a Team-Based Football Streaming Launcher PWA

## 1. Project objective

Build a simple, responsive Progressive Web App (PWA) that acts as a frontend for an existing Python browser automation and flow execution system.

The application should allow users to:

1. Maintain a list of football teams.
2. Select a team to discover available streaming links.
3. See the team's current match information, when available.
4. Receive streaming links dynamically as the backend discovers them.
5. Select a streaming link to launch playback through the existing browser automation system.

The application should be minimal, easy to use, and optimized for quickly finding and opening a stream.

**Important architectural constraint:** The frontend is a static website. The existing Python backend remains responsible for flow execution, browser automation, and asynchronous event generation. The frontend must communicate with the backend rather than attempting to execute flows or browser automation itself.

Before implementing anything, inspect the existing project architecture, particularly:
- The Python backend server.
- The CLI implementation and its communication protocol.
- The asynchronous event-emission mechanism.
- The flow execution system.
- How flows are stored and loaded from the server-side `flows_definitions` directory.
- The existing `collect` and `play` flows.
- The expected template arguments for each flow.

Reuse the existing infrastructure and conventions wherever possible.

---

## 2. Technologies and architecture

Use the following technology stack:

| Technology | Purpose |
|---|---|
| Vite | Frontend development server and static production builds |
| React | UI components and application state |
| TypeScript | Type safety |
| Tailwind CSS | Styling and responsive layouts |
| React Router | Client-side navigation |
| Lucide React | Icons |
| Native WebSocket API | Persistent asynchronous communication with the backend |
| LocalStorage | Persist saved team names |
| vite-plugin-pwa | PWA manifest, service worker, and installation support |

Avoid unnecessary dependencies and large UI frameworks.

### Frontend architecture

Organize the frontend into reusable components and separate its responsibilities:

- UI components: rendering pages and controls.
- Flow communication: submitting executions and receiving asynchronous events.
- Application state: managing active flow executions and their results.
- Team persistence: managing saved team names.
- Match information: retrieving and displaying current match data.

A possible project structure:

```text
src/
├── components/
│   ├── TeamCard.tsx
│   ├── AddTeamDialog.tsx
│   ├── MatchInformation.tsx
│   ├── StreamList.tsx
│   └── FlowStatus.tsx
├── pages/
│   ├── HomePage.tsx
│   └── TeamPage.tsx
├── hooks/
│   ├── useFlowExecution.ts
│   ├── useTeamStorage.ts
│   └── useMatchInformation.ts
├── lib/
│   ├── api.ts
│   ├── flow-client.ts
│   └── types.ts
├── App.tsx
└── main.tsx
```

Adapt this structure when necessary, but maintain a clear separation of concerns.

---

## 3. Static hosting and local deployment

The application must be a static PWA hosted locally.

Use Vite to generate static assets. Do not introduce:
- Next.js.
- Server-side rendering.
- A Node.js production application server.
- Backend API routes in the frontend.
- Server actions.
- A frontend-managed database.

All application functionality should run in the browser.

The production build must be generated using:

```bash
npm install
npm run build
```

The output should be a `dist/` directory containing the static website.

The website must be servable using a simple HTTP server, such as Nginx, Caddy, or Python's HTTP server.

For example:

```bash
python -m http.server 8080 -d dist
```

### Backend configuration

Do not hardcode the backend URL throughout the frontend.

Use a build-time environment variable:

```env
VITE_BACKEND_URL=http://localhost:8000
```

Derive the WebSocket URL from this configuration, or use a separate environment variable if necessary.

For example:

```env
VITE_BACKEND_URL=http://localhost:8000
VITE_BACKEND_WS_URL=ws://localhost:8000
```

All frontend HTTP and WebSocket communication must use this centralized configuration.

The application should support:
- Local access from the same machine.
- Access from another device on the local network, provided the backend is reachable.

Do not assume `localhost` refers to the backend machine when the application is accessed from another device. In that case, the configured backend address must use the host machine's LAN IP or hostname.

Configure the Python backend to accept the frontend origin, including appropriate CORS and WebSocket origin handling.

### PWA requirements

Configure `vite-plugin-pwa` to provide:
- A valid web app manifest.
- Application name and short name.
- Application icons.
- Appropriate theme and background colors.
- Installability on supported browsers.

Offline functionality is not required. Do not implement offline flow execution or attempt to cache backend responses.

The application should communicate with the live backend whenever the user interacts with it.

---

## 4. Main page: saved teams

The main page should display a simple grid of cards representing the user's saved football teams.

Example:

- Porto
- Benfica
- Braga
- Sporting
- Real Madrid

Each card should display the team's name and be clickable.

Include a plus icon that allows users to add another team.

When clicked, it should open a small dialog or input interface where the user can enter a team name and add it to the list.

Users should also be able to remove teams from the list through a small contextual control on each card.

### Team persistence

Persist the team list using browser LocalStorage.

Requirements:
- Teams must remain available after refreshing the page.
- Adding a team should immediately update the interface.
- Removing a team should immediately update the interface.
- Prevent accidental duplicate team entries, using case-insensitive comparison.
- Handle an empty team list with a helpful message.

Do not confuse team data with flow definitions. The frontend must never edit or store flow YAML files.

---

## 5. Selecting a team: start stream discovery

When the user selects a team card:

1. Navigate to that team's page.
2. Start the `collect` flow for that team.
3. Establish or maintain the asynchronous connection required to receive events.
4. Display the flow's execution status.
5. Populate the streaming links section as results arrive.

The operation must be equivalent to:

```bash
./cli.py run collect --team_name "Porto"
```

For example, selecting Benfica should trigger the equivalent of:

```bash
./cli.py run collect --team_name "Benfica"
```

The frontend must submit the flow name and its template arguments to the backend.

The conceptual request is:

```json
{
  "type": "run_flow",
  "flow": "collect",
  "arguments": {
    "team_name": "Benfica"
  }
}
```

The actual payload and communication mechanism must follow the existing backend protocol. Do not assume the conceptual example is the exact API schema.

Do not hardcode team names or create separate flows for individual teams.

### Prevent duplicate executions

Navigating to a team page should trigger discovery only once for that page visit or intended execution.

Avoid accidentally starting duplicate flows due to:
- React component re-renders.
- React Strict Mode.
- Multiple event handlers.
- Page refreshes or route changes.

Make flow submission an explicit, controlled operation.

---

## 6. Asynchronous streaming link reception

This is one of the most important requirements.

The existing `collect` flow can execute multiple `collect_stream_links` actions. Each action can emit an asynchronous output event while the overall flow is still running.

The frontend must receive and process these events using exactly the same communication mechanism and event protocol implemented for the CLI.

Inspect the CLI to understand:
- How a flow is submitted.
- How the persistent connection is established.
- How asynchronous messages are received.
- How action output events are represented.
- How flow termination is communicated.
- How errors and disconnections are handled.

Do not invent a separate event protocol for the frontend.

### Receiving output events

An output event may have the following structure:

```json
{
  "type": "action_output",
  "action": "collect_stream_links",
  "output": "stream_links",
  "data": {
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
}
```

When such an event arrives, the frontend should immediately update the streaming links section.

Create one button for each returned link.

For example:

```text
Available streams

[ Sport TV2 PT ]
[ Sport TV+ PT ]
```

The frontend must support multiple output events from the same execution.

If another `collect_stream_links` action emits more results later, those results must also appear in the interface.

Requirements:
- Never assume the first output is the final output.
- Accumulate results from multiple events.
- Do not replace previous results when a new event arrives.
- Avoid duplicate entries where appropriate.
- Preserve the channel name and corresponding URL.
- Handle empty results gracefully.
- Display new links without requiring a page refresh.

Each event must be associated with the correct flow execution.

Do not accidentally display results from an unrelated execution or team.

---

## 7. Team page: layout and information

The team page should contain three main sections.

### A. Team and current match information

At the top, display:
- Team name.
- Current opponent, if there is a match.
- Current score.
- Match status or elapsed time.

Example:

```text
Porto

Porto 2 - 1 Benfica
72' | Live
```

Retrieve match information from an available free public source.

Requirements:
- Prefer sources that do not require authentication or paid subscriptions.
- Do not invent match information.
- Clearly distinguish live matches from scheduled or completed matches.
- Display a suitable message when no current match is found.
- Handle temporarily unavailable sources gracefully.
- Refresh match information periodically while the page is open.

Match information is supplementary. It must not delay or block the `collect` flow.

If a suitable free source cannot be found, implement the match information integration as a separate module with a clearly documented provider interface rather than introducing an unreliable or fabricated data source.

### B. Available streams

Display the streaming links returned by the asynchronous `collect` flow as prominent buttons.

Examples:

```text
Available streams

[ Sport TV2 PT ]
[ Sport TV+ PT ]
[ Canal 1 ]
[ Canal 2 HD ]
```

Each button must retain its corresponding URL.

When no results have arrived yet, display a loading state.

For example:

```text
Searching for available streams...
```

If the flow finishes without finding links, display:

```text
No streaming links were found.
```

If the flow is still running after receiving some links, keep displaying those links and indicate that additional results may still arrive.

### C. Flow execution status

Display the state of the discovery flow.

The frontend must distinguish between:

- **Running:** The flow is still executing and may produce more links.
- **Completed:** The flow finished successfully.
- **Failed:** The flow terminated with an error.
- **Interrupted:** The connection was lost or execution stopped unexpectedly.
- **Timed out:** No response was received within the configured inactivity timeout.

Example messages:

Running:

```text
Searching for streaming links...
```

Completed:

```text
Stream discovery completed.
```

Failed:

```text
Stream discovery failed.
```

Interrupted:

```text
Connection to the server was lost.
```

Do not assume receiving a streaming-link event means the flow has finished.

Continue listening until an explicit termination event or another termination condition occurs.

---

## 8. Playing a selected stream

When the user clicks a streaming button:

1. Start the `play` flow.
2. Pass the selected stream URL as the `link` template argument.
3. Display a playback-starting state.
4. Handle the flow's asynchronous lifecycle using the existing backend communication mechanism.

The operation must be equivalent to:

```bash
./cli.py run play --link "https://example.com/stream1"
```

The conceptual request is:

```json
{
  "type": "run_flow",
  "flow": "play",
  "arguments": {
    "link": "https://example.com/stream1"
  }
}
```

Use the actual protocol supported by the backend.

Important:
- Do not open the stream URL directly in the frontend.
- The `play` flow is responsible for opening and handling the stream through browser automation.
- Ensure the selected button passes its exact associated URL.
- Prevent accidental repeated submissions while a playback flow is being started.
- Display playback flow errors and termination status appropriately.

The playback execution must be distinguishable from the discovery execution.

A playback flow must not overwrite the discovery state or accidentally remove previously discovered links.

---

## 9. Flow lifecycle and connection management

Implement a reusable flow communication layer, preferably encapsulated in a `useFlowExecution` hook and a dedicated flow client.

The frontend must correctly manage the lifecycle of executions.

Requirements:
- Maintain a persistent connection while a flow is running.
- Process asynchronous events immediately.
- Support multiple outputs from one execution.
- Associate events with the correct execution.
- Handle explicit flow termination.
- Handle connection loss.
- Handle inactivity timeouts consistently with the CLI.
- Avoid displaying events from unrelated executions.
- Clean up connections and subscriptions when they are no longer needed.
- Avoid duplicate flow submissions.
- Distinguish discovery and playback executions.

### Navigating between pages

If the user leaves a team page while its discovery flow is still running, avoid silently losing the execution state.

Use an application-level flow state manager or equivalent approach so that:
- The execution can continue receiving events while the user navigates within the application.
- Returning to the team page restores the execution status and previously received links.
- The frontend does not accidentally submit another discovery flow just because the component mounted again.

If the backend does not support reconnecting to an existing execution, do not invent that capability. Document the limitation and implement the safest behavior supported by the existing protocol.

### Multiple executions

Design the communication layer so that discovery and playback flows can coexist without mixing their events.

If the backend supports execution identifiers, use them to associate events with the correct execution.

If execution identifiers are not currently available, inspect the protocol and implement the smallest necessary backend improvement to provide reliable event association.

Do not introduce a complicated execution-management system unnecessarily.

---

## 10. Match information integration

Implement match information retrieval separately from the flow execution system.

Use an available free source of football fixtures and live scores.

The provider should expose a simple interface returning structured information, for example:

```typescript
interface MatchInformation {
  homeTeam: string;
  awayTeam: string;
  homeScore?: number;
  awayScore?: number;
  status: "live" | "scheduled" | "finished" | "unknown";
  elapsedTime?: string;
  startTime?: string;
}
```

The interface should:
- Find the relevant match involving the selected team.
- Return the current score and match status when available.
- Handle no-match cases.
- Refresh periodically.
- Avoid blocking streaming discovery.
- Clearly indicate unavailable information.

Do not scrape arbitrary websites using fragile assumptions if a suitable public data source is available.

Do not introduce paid API dependencies or require users to register for an API key unless absolutely necessary.

---

## 11. Visual design

The interface should be clean, modern, minimal, and responsive.

Prioritize usability over elaborate visual effects.

Suggested design:
- Dark interface suitable for a sports/streaming application.
- Neutral background.
- Clearly distinguishable team cards.
- Prominent streaming buttons.
- Subtle status indicators.
- Consistent spacing and typography.
- Responsive layout for desktop and mobile.

The main page should focus on the team cards.

The team page should prioritize:
1. Team and match information.
2. Available streaming buttons.
3. Flow execution status.

Use Lucide icons for controls such as:
- Plus.
- Back.
- Trash.
- Refresh.
- Loading indicators.

Avoid unnecessary animations, excessive gradients, large decorative illustrations, and complicated dashboard layouts.

The interface should remain functional and readable even when no match information or streaming links are available.

---

## 12. Routing

Use React Router for navigation.

Suggested routes:

```text
/
```

Main page with saved teams.

```text
/team/:teamName
```

Team details, current match, streaming links, and discovery status.

Because this is a static website, configure the local HTTP server to serve the application entry point for client-side routes.

Ensure direct navigation and page refreshes work correctly.

Encode team names safely in URLs.

---

## 13. Testing

Test the complete application lifecycle.

At minimum, verify:

1. The main page displays saved teams.
2. Adding a team works.
3. Removing a team works.
4. Team data persists after refreshing.
5. Selecting a team starts the correct `collect` flow.
6. The correct `team_name` argument is passed.
7. Multiple asynchronous output events are received.
8. Links from multiple output events are accumulated.
9. Duplicate links are handled correctly.
10. Empty output events are handled.
11. Flow completion updates the status.
12. Flow failure updates the status.
13. Connection loss updates the status.
14. Inactivity timeout is handled.
15. Selecting a stream starts the `play` flow.
16. The exact selected URL is passed as the `link` argument.
17. Discovery and playback events do not interfere with each other.
18. Navigating away and returning does not accidentally start duplicate executions.
19. Match information is displayed when available.
20. The frontend can be built and served as a static website.

Use mocked backend events where necessary to test frontend behavior independently of the real browser automation environment.

Also perform an end-to-end test against the actual Python backend.

---

## 14. Implementation process and deliverables

Work directly in the existing project.

Before implementation:
1. Inspect the backend and CLI.
2. Identify the exact communication protocol.
3. Identify the flow submission mechanism.
4. Identify the asynchronous output and termination event formats.
5. Identify the template arguments expected by `collect` and `play`.
6. Determine the backend URL and current deployment constraints.

Then implement the frontend and any minimal backend changes required for integration.

Deliver:
- Complete Vite + React + TypeScript application.
- Responsive UI.
- PWA configuration.
- Backend communication integration.
- Team persistence.
- Match information integration.
- Asynchronous discovery and playback handling.
- Build and local deployment instructions.
- Documentation of any backend changes or protocol limitations.

The final application must be a simple static website that can be built into `dist/` and served locally.

**The most important requirement is a working end-to-end integration with the existing asynchronous Python flow system.** Do not spend time building elaborate UI features before the flow submission, event reception, and playback functionality work correctly.