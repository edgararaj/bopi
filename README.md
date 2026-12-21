# Playwright Automation Server

A lightweight FastAPI and Playwright service for YAML-defined browser automation.
It is designed for Raspberry Pi 4 (ARM64) and runs Chromium directly on the host.
Interaction uses Playwright locators and browser APIs only.

## Requirements

- Raspberry Pi 4 Model B with 64-bit Debian/Raspberry Pi OS
- Python 3.11 or newer
- Local network access to the server port

## Install on the Raspberry Pi

```bash
cp .env.example .env
chmod +x .scripts/*.sh
./.scripts/install.sh
./.scripts/start.sh
```

The default server URL is `http://<raspberry-pi-ip>:8000`.
Set `SERVER_PORT`, browser viewport, timeouts, limits, trace retention, and an
optional `API_AUTH_TOKEN` in `.env`.

To stop the service:

```bash
./.scripts/stop.sh
```

## Team-based PWA

The static Matchday PWA lives in `pwa/`; it submits the existing `collect` and
`play` flows to this server and does not run browser automation itself. Install
Node.js 20 or newer and npm, then configure the frontend:

```bash
cd pwa
cp .env.example .env
npm install
./start.sh
```

`start.sh` rebuilds the app and serves it on port 8080. By default, the PWA
connects to port 8000 on the hostname used to open the app; for example, opening
`http://raspi.local:8080` connects to `http://raspi.local:8000`. Set
`VITE_BACKEND_URL` in `pwa/.env` only if the backend uses another host or port.
Discovered streams are cached per team in the browser until `Try again` is
pressed. Starting discovery or playback for another team/stream cancels the
currently active browser flow; active flows can also be cancelled from the
team page. The home page also lists currently live fixtures; selecting one
opens its match page and searches streams using the home team's name.

Open `http://<pwa-host>:8080`. `serve.py` serves only the generated static files
and falls back to `index.html` for React Router routes, so direct navigation and
refresh work. The PWA can also be hosted by Nginx or Caddy with an SPA fallback
to `index.html`; no Node production server is used.

For a browser on another device, use the backend machine's hostname or LAN
address to open the PWA. Add that exact PWA origin to `FRONTEND_ORIGINS` in the
backend `.env` and restart the backend. The defaults include `http://raspi.local:8080`
and localhost Vite development, preview, and static-server ports.

If `API_AUTH_TOKEN` is configured, set the same value as
`VITE_BACKEND_TOKEN` before building. Browser WebSockets cannot set an
Authorization header, so the PWA sends the token in the initial WebSocket
request; it is included in the static JavaScript bundle and is visible to
anyone who can access that build. Use this only on a trusted local network. Do
not publish a token-bearing frontend publicly; use a trusted reverse proxy or
an authentication design that does not expose a server token in client code.

The PWA persists team names in browser LocalStorage and keeps flow state while
navigating between its routes. Backend executions cannot currently be resumed
after a full page reload or browser restart. In that case the existing flow
continues on the server, but the PWA does not reconnect or submit a duplicate
automatically. The backend serializes browser access, so the PWA prevents
starting playback or another search while a flow is running.

Match information comes from ESPN's public, unauthenticated scoreboard API for
the Portuguese, English, Spanish, Italian, German, and French top leagues and
the UEFA Champions League. Results refresh every five minutes. Unlisted
competitions, unavailable data, and no-fixture states are shown as such rather
than being inferred or fabricated.

## Define a flow

Flows are YAML files in `flow_definitions/`. The filename without `.yaml` is the
flow name. Supported actions are:

- `open`, `find`, `click`, `type`, `fill`, `select`
- `press`, `scroll`, `unmute`, `mute`, `fullscreen`, `play_video`
- `collect_stream_links`
- `back`, `forward`, `reload`

`find` checks the current page immediately. If its text or locator has no visible
match, the operation fails without waiting for the action timeout or retrying;
use `open` or other flow steps first if the page needs time to load.

Example:

```yaml
name: example1
description: Open a site and interact with it.
operations:
  - action: open
    url: "https://example.com"
  - action: find
    text: "Rice"
    method: text
    click: true
  - action: fill
    target: "Search"
    method: placeholder
    value: "rice"
  - action: press
    key: "Enter"
```

`play_video` locates a visible HTML video in the page or its frames, then
attempts playback, unmutes it, and requests native fullscreen. It uses the
page's own media element and exposed source; it does not extract protected
streams or bypass DRM. Sites that hide playback in inaccessible players may
need a site-specific flow.

`collect_stream_links` runs on the currently displayed event page. It reads
visible interactive controls and matches channel/provider names (for example
Canal, Sport TV, DAZN, ESPN, and Sky Sports). It returns the matching channel
names, the current match-page URL, and the URLs of matching channel buttons.
It does not search for events, click controls, reveal hidden content, or navigate.

```yaml
- action: collect_stream_links
  output: stream_links
  play_flow: "play_dzeko11"
  debug: false
```

The output is available in the execution's `outputs.stream_links` object. It
contains `channels` (channel names), `link` (the current match-page URL),
`links` (matching button objects with `name`, resolved `url`, original `href`,
and visible `text`), `count` (the number of valid button links), and `play_flow`
when configured. The optional debug overlay marks detected channels and
exposes their names and surrounding container metadata. In the PWA, selecting
a channel runs the configured `play_flow` with `match_link`, `channel_name`,
and `video_link` (the selected button URL).

Detection uses a small case-insensitive set of common broadcaster/channel
patterns. It does not identify events, infer arbitrary provider names, inspect
hidden elements, or open links. Update the centralized patterns in
`server/app/stream_detection/streaming_link_detector.py` if a legitimate
broadcaster is not recognized.

Template parameters use `{parameter_name}` (legacy `{{ parameter_name }}` is
also accepted) in any string field. For example:

```yaml
  - action: fill
    target: "Search"
    value: "{video_title}"
```

## Run a flow

Install the CLI on another machine or directly on the Raspberry Pi:

```bash
python3 -m pip install -r client/requirements.txt
export AUTOMATION_SERVER_URL=http://<raspberry-pi-ip>:8000
# Export only when API_AUTH_TOKEN is configured:
export AUTOMATION_API_TOKEN=<token>
python3 client/cli.py example2 --team-name "Benfica"
# Existing automation run FLOW --param NAME=VALUE syntax is also supported:
python3 client/cli.py run example2 --param team_name=Benfica
```

The CLI stays connected over WebSocket while the flow runs, prints action
outputs as they arrive, and exits when it receives a termination event, loses
the connection, or reaches its inactivity timeout. The default inactivity
timeout is 300 seconds; set `AUTOMATION_INACTIVITY_TIMEOUT_SECONDS` or pass
`--inactivity-timeout SECONDS` to change it. Each valid server message resets
the timer.

The server accepts the flow and all template arguments in one WebSocket message.
Template arguments are substituted in YAML string values only; missing names
are reported together and the stored flow file is not modified.

For status and debugging, the REST API remains available:

```bash
curl http://<raspberry-pi-ip>:8000/executions
curl http://<raspberry-pi-ip>:8000/executions/<id>
curl http://<raspberry-pi-ip>:8000/executions/<id>/logs
curl -OJ http://<raspberry-pi-ip>:8000/executions/<id>/trace
```

Set `Authorization: Bearer <token>` on every request when authentication is enabled.

## REST API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| WebSocket | `/ws` | Submit a flow and receive action output/termination events |
| GET | `/flows` | List flows |
| GET | `/flows/{flow_name}` | Get flow details |
| POST | `/flows/{flow_name}/run` | Submit a flow |
| GET | `/executions` | List executions |
| GET | `/executions/{id}` | Get execution state |
| POST | `/executions/{id}/cancel` | Cancel an execution |
| GET | `/executions/{id}/logs` | Download JSON-lines logs |
| GET | `/executions/{id}/trace` | Download a Playwright trace |
| POST | `/browser/profile/clear` | Clear the app-managed browser profile |

Only one flow can run at a time. Additional submissions return HTTP 409.

## Persistent data

- `data/browser_profile/`: persistent Chromium profile
- `data/logs/`: execution JSON-lines logs
- `data/traces/`: Playwright trace ZIP files

Set `LOG_RETENTION_DAYS` and `TRACE_RETENTION_DAYS` to control cleanup.

## Browser behavior

This server automates Chromium through Playwright. It does not automate Firefox
or attach to an already-running browser.

By default, the installer downloads Playwright's Chromium. To use an existing
Chromium installation and profile instead, set these values in `.env` before
running the installer:

```env
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium
BROWSER_PROFILE_DIR=/home/user/.config/chromium
BROWSER_PROFILE_NAME=Profile 1
```

When `CHROMIUM_EXECUTABLE_PATH` is set, the installer skips Playwright's
Chromium download and dependency installation. `BROWSER_PROFILE_DIR` is the
Chromium user-data directory;
`BROWSER_PROFILE_NAME` selects a profile inside it (for example `Default` or
`Profile 1`). Playwright leaves extensions installed in that profile enabled,
so no extension is downloaded or installed by this project. Close Chromium
before starting the service with that profile; do not share an actively used
profile between Chromium and Playwright. The configured user-data directory
must already exist. The profile-clear API only clears the app-managed default
profile; clear an external profile manually in Chromium.

The browser runs headlessly by default (`HEADLESS=true`). Set
`HEADLESS=false` and start it from a desktop session for visible playback.
With visible mode and `DEBUG=false` (the default, including when omitted),
Chromium opens in kiosk fullscreen with the native display viewport, and
the browser's kiosk state is rechecked after each flow action attempt.
`play_video` requests fullscreen while hiding browser navigation. Set
`DEBUG=true` to use the configured window viewport without kiosk mode while
debugging. A headless or SSH-only host may need a display server for visible mode.

## Limitations

Custom players, cross-origin frames, shadow DOM, and anti-automation protection
may require a flow-specific accessible control or label to be exposed by the
site. The server never uses screenshots or OCR and does not execute JavaScript
from YAML.
