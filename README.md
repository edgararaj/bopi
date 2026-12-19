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

## Define a flow

Flows are YAML files in `flow_definitions/`. The filename without `.yaml` is the
flow name. Supported actions are:

- `open`, `find`, `click`, `type`, `fill`, `select`
- `press`, `scroll`, `unmute`, `mute`, `fullscreen`, `play_video`
- `collect_stream_links`
- `back`, `forward`, `reload`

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
visible links and buttons, matches channel/provider names (for example Canal,
Sport TV, DAZN, ESPN, and Sky Sports), resolves URLs, and removes duplicates.
It does not search for events, click controls, reveal hidden content, or navigate.

```yaml
- action: collect_stream_links
  output: stream_links
  debug: false
```

The output is available in the execution's `outputs.stream_links` object. It
contains `links` (each containing `name`, resolved `url`, original `href`, and
normalized visible `text`) and `count`. If no matching link is found, the result
contains an empty `links` list and `count: 0`. The optional debug overlay marks
detected links and exposes their names, destinations, and surrounding container
metadata in the result.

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
`HEADLESS=false` and start it from a desktop session to see the Chromium window.
A headless or SSH-only host may need a display server for visible mode.

## Limitations

Custom players, cross-origin frames, shadow DOM, and anti-automation protection
may require a flow-specific accessible control or label to be exposed by the
site. The server never uses screenshots or OCR and does not execute JavaScript
from YAML.
