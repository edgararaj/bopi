#!/usr/bin/env python3
import argparse
import os
import sys

import requests


def parse_param(raw: str) -> tuple[str, str]:
    if "=" not in raw:
        raise argparse.ArgumentTypeError("parameters must use name=value")
    name, value = raw.split("=", 1)
    if not name:
        raise argparse.ArgumentTypeError("parameter name cannot be empty")
    return name, value


def main() -> int:
    parser = argparse.ArgumentParser(prog="automation")
    subparsers = parser.add_subparsers(dest="command", required=True)
    run = subparsers.add_parser("run")
    run.add_argument("flow")
    run.add_argument("--param", action="append", type=parse_param, default=[], metavar="NAME=VALUE")
    args = parser.parse_args()

    base_url = os.getenv("AUTOMATION_SERVER_URL", "http://127.0.0.1:8000").rstrip("/")
    token = os.getenv("AUTOMATION_API_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    parameters = dict(args.param)

    try:
        response = requests.post(
            f"{base_url}/flows/{args.flow}/run",
            json=parameters,
            headers=headers,
            timeout=10,
        )
    except requests.RequestException as exc:
        print(f"error: server unavailable: {exc}", file=sys.stderr)
        return 1

    if not response.ok:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        print(f"error: request rejected ({response.status_code}): {detail}", file=sys.stderr)
        return 1

    try:
        accepted = response.json()
        print(accepted["execution_id"])
    except (ValueError, KeyError):
        print("error: server returned an invalid response", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
