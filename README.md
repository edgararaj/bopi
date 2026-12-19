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
- `press`, `scroll`, `unmute`, `mute`, `fullscreen`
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

Template parameters use `{{ parameter_name }}` in any string field. For example:

```yaml
  - action: fill
    target: "Search"
    value: "{{ video_title }}"
```

## Run a flow

Install the CLI on another machine or directly on the Raspberry Pi:

```bash
python3 -m pip install -r client/requirements.txt
export AUTOMATION_SERVER_URL=http://<raspberry-pi-ip>:8000
# Export only when API_AUTH_TOKEN is configured:
export AUTOMATION_API_TOKEN=<token>
python3 client/cli.py run example1
python3 client/cli.py run example1 --param video_title="Rice video"
```

The CLI prints the execution ID and exits immediately. Check progress with the
REST API:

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
| GET | `/flows` | List flows |
| GET | `/flows/{flow_name}` | Get flow details |
| POST | `/flows/{flow_name}/run` | Submit a flow |
| GET | `/executions` | List executions |
| GET | `/executions/{id}` | Get execution state |
| POST | `/executions/{id}/cancel` | Cancel an execution |
| GET | `/executions/{id}/logs` | Download JSON-lines logs |
| GET | `/executions/{id}/trace` | Download a Playwright trace |
| POST | `/browser/profile/clear` | Clear the persistent browser profile |

Only one flow can run at a time. Additional submissions return HTTP 409.

## Persistent data

- `data/browser_profile/`: persistent Chromium profile
- `data/logs/`: execution JSON-lines logs
- `data/traces/`: Playwright trace ZIP files

Set `LOG_RETENTION_DAYS` and `TRACE_RETENTION_DAYS` to control cleanup.

## Browser behavior

This server uses Playwright Chromium. It does not open Firefox or control the
system's existing browser.

Chromium is installed directly on the host by `./scripts/install.sh`.
It runs in headless mode by default (`HEADLESS=true`), so no browser window is
visible. Set `HEADLESS=false` and run in a desktop session to open a visible
Chromium window. A headless or SSH-only host may require a display server such
as Xvfb or Wayland for visible mode.

## Limitations

Custom players, cross-origin frames, shadow DOM, and anti-automation protection
may require a flow-specific accessible control or label to be exposed by the
site. The server never uses screenshots or OCR and does not execute JavaScript
from YAML.
