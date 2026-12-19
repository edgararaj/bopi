#!/usr/bin/env python3
import argparse
import json
import os
import re
import sys
import time
from urllib.parse import urlsplit, urlunsplit

from websockets.exceptions import ConnectionClosed, WebSocketException
from websockets.sync.client import connect


def parse_param(raw: str) -> tuple[str, str]:
    if "=" not in raw:
        raise argparse.ArgumentTypeError("parameters must use name=value")
    name, value = raw.split("=", 1)
    name = name.replace("-", "_")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        raise argparse.ArgumentTypeError(f"invalid parameter name: {name}")
    return name, value


def _arguments_from_unknown(tokens: list[str]) -> dict[str, str]:
    arguments = {}
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if not token.startswith("--"):
            raise ValueError(f"unexpected argument: {token}")
        option = token[2:]
        if "=" in option:
            name, value = option.split("=", 1)
        else:
            name = option
            index += 1
            if index >= len(tokens) or tokens[index].startswith("--"):
                raise ValueError(f"--{name} requires a value")
            value = tokens[index]
        name = name.replace("-", "_")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise ValueError(f"invalid argument name: {name}")
        if name in arguments:
            raise ValueError(f"argument was supplied more than once: {name}")
        arguments[name] = value
        index += 1
    return arguments


def parse_arguments(argv: list[str] | None = None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "run":
        argv.pop(0)

    parser = argparse.ArgumentParser(prog="automation")
    parser.add_argument("flow")
    parser.add_argument("--param", action="append", type=parse_param, default=[], metavar="NAME=VALUE")
    parser.add_argument("--inactivity-timeout", type=float, default=None)
    parser.add_argument("--debug", action="store_true")
    args, unknown = parser.parse_known_args(argv)

    try:
        arguments = _arguments_from_unknown(unknown)
    except ValueError as exc:
        parser.error(str(exc))
    for name, value in args.param:
        if name in arguments:
            parser.error(f"argument was supplied more than once: {name}")
        arguments[name] = value

    timeout = args.inactivity_timeout
    if timeout is None:
        try:
            timeout = float(os.getenv("AUTOMATION_INACTIVITY_TIMEOUT_SECONDS", "300"))
        except ValueError:
            parser.error("AUTOMATION_INACTIVITY_TIMEOUT_SECONDS must be a number")
    if timeout <= 0:
        parser.error("inactivity timeout must be greater than zero")
    return args.flow, arguments, timeout, args.debug


def websocket_url(base_url: str) -> str:
    parsed = urlsplit(base_url)
    if parsed.scheme not in {"http", "https", "ws", "wss"} or not parsed.netloc:
        raise ValueError("AUTOMATION_SERVER_URL must be an http(s) URL")
    scheme = "wss" if parsed.scheme in {"https", "wss"} else "ws"
    return urlunsplit((scheme, parsed.netloc, "/ws", "", ""))


def _display_output(event: dict, debug: bool = False) -> None:
    action = event.get("action") or "action"
    output = event.get("output")
    suffix = f" Output: {output}" if output else " Output"
    print(f"\n[{action}]{suffix}")
    data = event.get("data")
    if isinstance(data, dict) and isinstance(data.get("channels"), list):
        channels = data["channels"]
        if not channels:
            print("No streaming channels found.")
        else:
            print(f"Found {len(channels)} streaming channel{'s' if len(channels) != 1 else ''}:")
            for index, channel in enumerate(channels, start=1):
                print(f"  {index}. {channel}")
        if data.get("link"):
            print(f"  Match page: {data['link']}")
        if data.get("play_flow"):
            print(f"  Play flow: {data['play_flow']}")
        links = data.get("links")
        if isinstance(links, list):
            print("Channel button links:")
            for index, link in enumerate(links, start=1):
                if isinstance(link, dict):
                    print(f"  {index}. {link.get('name') or '(unnamed)'}: {link.get('url') or '(no URL)'}")
    elif debug:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    elif isinstance(data, str):
        print(data)
    else:
        print("Output received.")


def consume_events(connection, inactivity_timeout: float, debug: bool = False) -> int:
    deadline = time.monotonic() + inactivity_timeout
    accepted = False

    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            print(
                f"No server response for {inactivity_timeout:g} seconds; timing out.",
                file=sys.stderr,
            )
            return 1
        try:
            raw_message = connection.recv(timeout=remaining)
        except TimeoutError:
            print(
                f"No server response for {inactivity_timeout:g} seconds; timing out.",
                file=sys.stderr,
            )
            return 1
        except ConnectionClosed:
            print("Connection to server closed before flow termination.", file=sys.stderr)
            return 1
        except OSError as exc:
            print(f"Connection to server lost: {exc}", file=sys.stderr)
            return 1

        try:
            event = json.loads(raw_message)
        except (json.JSONDecodeError, TypeError):
            if debug:
                print("Ignoring an invalid server message.", file=sys.stderr)
            continue
        if not isinstance(event, dict) or not isinstance(event.get("type"), str):
            if debug:
                print("Ignoring an invalid server event.", file=sys.stderr)
            continue

        deadline = time.monotonic() + inactivity_timeout
        event_type = event["type"]
        if event_type == "flow_accepted":
            accepted = True
            print(f"Flow submitted: {event.get('flow', 'requested flow')}")
            arguments = event.get("arguments")
            if isinstance(arguments, dict) and arguments:
                formatted = ", ".join(f"{key}={value}" for key, value in arguments.items())
                print(f"Arguments: {formatted}")
        elif event_type == "action_output":
            _display_output(event, debug)
        elif event_type == "flow_terminated":
            status = event.get("status", "unknown")
            if status == "completed":
                print("\nFlow completed successfully.")
                return 0
            if status == "failed":
                print(f"\nFlow failed: {event.get('error', 'unknown error')}", file=sys.stderr)
            else:
                print(f"\nFlow terminated with status: {status}")
            return 1
        elif event_type == "error":
            print(f"Server error: {event.get('message', 'unknown error')}", file=sys.stderr)
            return 1
        elif debug:
            print(json.dumps(event, ensure_ascii=False, indent=2))

        if not accepted and event_type not in {"flow_accepted", "error"} and debug:
            print("Received an event before flow acceptance.", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    flow, arguments, inactivity_timeout, debug = parse_arguments(argv)
    base_url = os.getenv("AUTOMATION_SERVER_URL", "http://127.0.0.1:8000")
    token = os.getenv("AUTOMATION_API_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}

    print("Connecting to server...")
    try:
        uri = websocket_url(base_url)
        with connect(
            uri,
            additional_headers=headers,
            open_timeout=10,
            close_timeout=5,
        ) as connection:
            connection.send(json.dumps({
                "type": "run_flow",
                "flow": flow,
                "arguments": arguments,
            }))
            return consume_events(connection, inactivity_timeout, debug)
    except (OSError, ConnectionClosed, WebSocketException, TimeoutError, ValueError) as exc:
        print(f"Unable to communicate with server: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
