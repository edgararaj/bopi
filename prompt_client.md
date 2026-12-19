# Project Specification: Local Web Automation PWA

## 1. Project Overview

Develop a Progressive Web App (PWA) that acts as the user-facing interface for a local web automation system running on a Raspberry Pi.

The application must allow users to:
- View all available automation flows.
- Execute flows with a single click.
- Create new flows.
- Edit existing flows.
- Delete flows.
- Monitor flow execution and inspect logs.

The PWA will communicate with a backend API running on the same Raspberry Pi. The backend is responsible for managing flow definitions and executing them through Playwright.

**Important architectural decision:** All flow definitions must be stored centrally on the server as YAML files inside a `flows_definitions/` directory. The server is the single source of truth. The PWA must not maintain its own persistent copies of flow definitions.

All devices accessing the PWA must see and manage the same collection of flows.

## 2. System Architecture

The system consists of three main components:

1. **PWA frontend:** Provides the interface for managing and executing flows.
2. **Web server:** Serves the PWA and proxies API requests to the automation backend.
3. **Automation backend:** Manages flow definitions, validates requests and executes flows using Playwright.

All components run on the Raspberry Pi.

Users access the PWA from any device on the local network using the Raspberry Pi's fixed IP address or configured hostname.

```text
+---------------------------+
| Phone / Tablet / Laptop   |
|                           |
|       PWA Frontend        |
+-------------+-------------+
              |
              | HTTP / HTTPS
              |
+-------------v-------------+
|       Raspberry Pi        |
|                           |
|       Web Server          |
|      (PWA + Proxy)        |
|             |             |
|             v             |
|      Automation API       |
|             |             |
|       +-----+------+      |
|       |            |      |
|       v            v      |
|  Flow Manager   Playwright|
|       |            |      |
|       v            v      |
| flows_definitions/ Browser |
|    *.yaml                 |
+---------------------------+
```

The PWA must never communicate directly with Playwright or the browser. All automation actions must go through the backend API.

## 3. Technology Stack

### Frontend
- React
- TypeScript
- Vite
- Tailwind CSS
- React Router
- Lucide React for icons
- A suitable drag-and-drop library for operation reordering

### Backend integration
- REST API
- JSON for API communication
- YAML for persistent flow definitions on the server

### PWA
- Vite PWA plugin
- Web App Manifest
- Installable application experience
- Application icons and standalone display mode

The application does not need to support offline operation. All functionality depends on a connection to the Raspberry Pi backend.

## 4. Flow Definition Storage

All flow definitions must be stored on the Raspberry Pi in:

```text
flows_definitions/
├── example1.yaml
├── example2.yaml
└── another_flow.yaml
```

Each flow must be represented by one YAML file.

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

  - action: click
    target: "play"

  - action: unmute

  - action: fullscreen
```

### Storage requirements

- The backend must be responsible for creating, reading, updating and deleting YAML files.
- The frontend must never access the filesystem directly.
- Creating a flow through the PWA must create a corresponding YAML file in `flows_definitions/`.
- Editing a flow must update its existing YAML file.
- Deleting a flow must remove its corresponding YAML file.
- Listing flows must return the definitions currently present in the directory.
- Changes must be persisted immediately when the user saves them.
- Flow definitions must survive application restarts and container restarts. The directory must therefore be backed by persistent storage when using Docker.
- The backend must validate YAML content before saving it.
- Invalid YAML or invalid flow definitions must be rejected with useful error messages.
- File operations must be protected against path traversal and arbitrary file access.
- The frontend must not be able to specify arbitrary filesystem paths.

### Flow identity and filenames

Use a stable identifier for each flow.

The backend should manage the relationship between the flow identifier and its YAML filename. A simple initial approach is to use the flow name as the filename, provided that names are validated and sanitized.

For example:

```text
flows_definitions/example1.yaml
```

The flow's internal name and its filename must remain consistent.

Avoid silently overwriting another flow when a name collision occurs. Renaming a flow should update its filename safely.

## 5. Backend API Requirements

The existing automation backend must be extended to provide flow management endpoints.

### Flow management

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/flows` | List all stored flows |
| GET | `/api/flows/{flow_id}` | Retrieve a specific flow |
| POST | `/api/flows` | Create a new flow |
| PUT | `/api/flows/{flow_id}` | Update an existing flow |
| DELETE | `/api/flows/{flow_id}` | Delete a flow |

The API should return flow definitions as JSON, even though they are persisted as YAML files.

Example response from `GET /api/flows`:

```json
{
  "flows": [
    {
      "id": "example1",
      "name": "example1",
      "description": "Open a website and start video playback.",
      "operations_count": 4
    }
  ]
}
```

The frontend should retrieve the complete definition when opening a flow for editing.

### Execution management

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/flows/{flow_id}/run` | Execute a stored flow |
| GET | `/api/executions` | List executions |
| GET | `/api/executions/{id}` | Retrieve execution status |
| POST | `/api/executions/{id}/cancel` | Cancel an execution |
| GET | `/api/executions/{id}/logs` | Retrieve execution logs |
| GET | `/api/executions/{id}/trace` | Retrieve execution trace |

When a flow is executed, the backend must load its YAML definition from `flows_definitions/`, validate it and pass it to the execution engine.

The PWA must not send a separate flow definition when executing a stored flow. It should send the flow identifier, ensuring the server executes the centrally stored version.

### API behaviour

- Return appropriate HTTP status codes.
- Return structured JSON errors.
- Reject invalid flow definitions.
- Reject attempts to update or delete nonexistent flows.
- Prevent conflicting simultaneous executions if the backend supports only one execution at a time.
- Ensure flow management operations do not interfere with an active execution.
- Define safe behaviour if a flow is edited or deleted while it is executing. Prefer using a validated snapshot of the flow definition when execution starts.
- Provide useful error messages for network and validation failures.

## 6. Main Application Interface

The interface should be clean, modern and mobile-first.

Use a dark-first visual theme, with an option to switch between dark and light mode.

### Main screen: Flows

This is the default screen when opening the application.

It should display all flows retrieved from the backend.

Each flow should be represented by a card or list item containing:

- Flow name.
- Short description.
- Number of operations.
- Last execution information, if available.
- Prominent play button.
- Edit button.
- Delete button.

The play button should be immediately accessible without opening the flow.

Include:
- A search field for filtering flows.
- A sorting option, such as alphabetical order or recently modified.
- A prominent button to create a new flow.
- A visible server connection indicator.

The interface must handle loading, empty and error states.

If there are no flows, display an empty state explaining that the user can create their first flow.

## 7. Flow Editor

Provide an interface for creating and editing flows.

### Basic information
- Flow name.
- Flow description.

### Operations

Allow users to:
- Add an operation.
- Edit an operation.
- Remove an operation.
- Reorder operations.

Use a visual operation editor rather than requiring users to write YAML manually.

Each operation should have a suitable form based on its action type.

Initially support the following operations:

- `open`
- `find`
- `click`
- `type`
- `fill`
- `select`
- `press`
- `scroll`
- `unmute`
- `mute`
- `fullscreen`
- `back`
- `forward`
- `reload`

For `find`, support the following methods:

- `text`
- `role`
- `label`
- `placeholder`
- `test_id`
- `css`

Only display fields relevant to the selected operation.

Allow users to reorder operations using drag-and-drop. Also provide alternative up/down controls for accessibility and smaller screens.

### Advanced YAML editor

Optionally provide an advanced mode where users can inspect and edit the YAML definition directly.

Requirements:
- Display valid YAML.
- Validate YAML before saving.
- Display parsing and validation errors.
- Keep the visual editor and YAML editor synchronized.
- Never save invalid definitions.

### Saving

When the user saves a flow:

1. Validate the definition in the frontend.
2. Send the definition to the backend.
3. Let the backend perform authoritative validation.
4. Save the YAML file in `flows_definitions/`.
5. Confirm success only after the backend confirms persistence.
6. Refresh the flow listing.

If saving fails, preserve the user's current editor contents and display the error.

## 8. Flow Execution

When the user presses the play button:

1. Send a request to execute the selected flow.
2. The backend loads the corresponding YAML file.
3. The backend validates the definition.
4. The backend starts execution using Playwright.
5. The backend returns an execution identifier.
6. The PWA navigates to or opens an execution details view.

The PWA should display:
- Flow name.
- Execution identifier.
- Current execution status.
- Start time.
- Duration.
- Operation progress, if the backend provides reliable operation-level progress.
- Execution logs.
- Errors and failure information.

Use polling to retrieve execution updates while the flow is active.

Stop polling when the execution reaches a terminal state:
- `completed`
- `failed`
- `cancelled`

Provide a cancellation button while execution is active.

Do not claim an execution has completed until the backend reports that state.

## 9. Execution History

Provide a dedicated screen for viewing previous executions.

Display:
- Flow name.
- Execution status.
- Start time.
- Duration.
- Relevant error information.

Allow users to open an execution to inspect its details and logs.

The execution history should be retrieved from the backend rather than maintained only in frontend state.

## 10. Navigation and Application Structure

The application should contain three primary sections:

1. **Flows** — Browse, create, edit and execute flows.
2. **Executions** — View execution history and active executions.
3. **Settings** — View connection information and application settings.

On mobile, use a bottom navigation bar.

On desktop, use a sidebar or another appropriate navigation layout.

The interface must adapt to different screen sizes.

## 11. Server Connection and Networking

The PWA will be served by the Raspberry Pi itself.

Users should be able to access it through the Pi's fixed local IP address or hostname.

For example:

```text
http://192.168.1.100/
```

The API should be accessible through the same origin:

```text
http://192.168.1.100/api/
```

Configure the web server to:
- Serve the PWA static files.
- Forward `/api/*` requests to the FastAPI backend.
- Avoid exposing the backend directly to the LAN unless necessary.
- Ensure that frontend and API communication uses the same origin.

Do not hardcode the Raspberry Pi's IP address in the frontend. Derive the API base URL from the current origin.

### PWA security context

Service workers and installable PWA functionality generally require a secure context. A normal HTTP connection to a LAN IP address does not automatically qualify.

Prefer configuring local HTTPS with a certificate trusted by the devices accessing the application. Document the required certificate setup.

## 12. Settings

Provide a settings screen containing:

- Server connection status.
- Current server address.
- Theme selection.
- Application version.
- Basic information about the automation backend.

The server address should normally be derived from the current origin rather than manually configured.

Include a connection test that checks the backend health endpoint.

## 13. Design Guidelines

The visual design should be:
- Modern and minimal.
- Mobile-first.
- Responsive.
- Dark by default, with light theme support.
- Easy to use with touch input.
- Consistent across screens.

Use Lucide icons.

Use clear visual distinctions between:
- Primary actions.
- Secondary actions.
- Destructive actions.
- Execution states.

Execution statuses should have distinct visual indicators.

Avoid unnecessary animations and overly complex navigation.

The application should feel like a lightweight control panel for a local automation server.

## 14. Project Structure

Use a modular frontend structure similar to:

```text
automation-pwa/
├── public/
│   └── icons/
├── src/
│   ├── components/
│   │   ├── layout/
│   │   ├── flows/
│   │   ├── editor/
│   │   ├── executions/
│   │   └── common/
│   ├── pages/
│   │   ├── FlowsPage.tsx
│   │   ├── FlowEditorPage.tsx
│   │   ├── ExecutionsPage.tsx
│   │   ├── ExecutionDetailsPage.tsx
│   │   └── SettingsPage.tsx
│   ├── services/
│   │   ├── api.ts
│   │   ├── flows.ts
│   │   └── executions.ts
│   ├── hooks/
│   ├── types/
│   ├── utils/
│   ├── App.tsx
│   └── main.tsx
├── index.html
├── package.json
├── vite.config.ts
└── README.md
```

The backend should maintain the `flows_definitions/` directory independently of the frontend project.

## 15. Implementation Plan

### Phase 1 — Frontend foundation
- Set up React, TypeScript and Vite.
- Configure Tailwind CSS.
- Configure routing.
- Establish the design system and responsive layout.
- Configure the PWA manifest and installability.

### Phase 2 — Backend flow management
- Implement the flow management API.
- Implement YAML reading and writing.
- Implement validation and safe file handling.
- Ensure persistent storage for `flows_definitions/`.

### Phase 3 — Flow listing
- Retrieve flows from the backend.
- Display flow cards.
- Implement search and sorting.
- Implement empty, loading and error states.

### Phase 4 — Flow editor
- Implement visual operation editing.
- Implement operation reordering.
- Implement create, update and delete operations.
- Add optional YAML editing.

### Phase 5 — Execution interface
- Implement flow execution.
- Implement execution status polling.
- Implement execution details and logs.
- Implement cancellation.

### Phase 6 — Execution history and settings
- Implement execution history.
- Implement backend health checks.
- Implement theme selection.
- Complete connection and error handling.

### Phase 7 — Deployment
- Configure the web server on the Raspberry Pi.
- Configure reverse proxying to the backend.
- Configure persistent flow storage.
- Verify access from different LAN devices.
- Verify PWA installation on supported devices.

## 16. Acceptance Criteria

The application is considered complete when:

1. The PWA can be accessed from multiple devices on the local network.
2. All devices see the same flow definitions.
3. Creating a flow through the PWA creates a YAML file in `flows_definitions/`.
4. Editing a flow updates its corresponding YAML file.
5. Deleting a flow removes its corresponding YAML file.
6. Flow definitions persist across backend and container restarts.
7. The main screen displays all stored flows.
8. Each flow can be executed directly using its play button.
9. Execution status and logs are displayed correctly.
10. Users can create and edit flows without manually writing YAML.
11. Invalid flow definitions cannot be saved.
12. The interface handles backend connection failures gracefully.
13. The interface is responsive and installable on supported devices.
14. The frontend never accesses the server filesystem directly.
15. The backend remains the single source of truth for flow definitions.

## 17. Important Development Constraints

- Do not implement automation logic in the frontend.
- Do not use browser-local storage as the persistent store for flow definitions.
- Do not introduce a database for flow definitions; use YAML files in `flows_definitions/`.
- Do not duplicate flow definitions between frontend and backend.
- Do not implement offline functionality or offline flow management.
- Do not queue actions for execution when the server becomes available again.
- Do not execute arbitrary JavaScript or shell commands supplied by the frontend.
- Keep the API and frontend responsibilities clearly separated.
- Keep the flow YAML schema compatible with the automation backend.
- Prefer simple, maintainable implementations over unnecessary abstractions.

The final result should be a PWA that acts as a central control panel for the automation system, with the Raspberry Pi managing all flow definitions and executions.