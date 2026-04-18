#!/usr/bin/env python3
"""Start one or more servers, wait for readiness, run a command, then clean up.

Preferred usage keeps each server command simple and uses `--server-cwd` for the
working directory. Shell-style command strings such as `cd backend && ...` still
work as a compatibility path, but they are not the recommended default.
"""

from __future__ import annotations

import argparse
import shlex
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Sequence
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SHELL_MARKERS = ("&&", "||", "|", ">", "<")


def is_port_ready(port: int) -> bool:
    """Return True when a localhost TCP port accepts connections."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def is_http_ready(url: str) -> bool:
    """Return True when the URL responds, even if the status code is not 2xx."""
    request = Request(url, method="GET")
    try:
        with urlopen(request, timeout=2):
            return True
    except HTTPError:
        return True
    except (URLError, TimeoutError, OSError):
        return False


def wait_until_ready(port: int, timeout: int, health_url: str | None) -> bool:
    """Poll until either the health URL or port is ready."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if health_url:
            if is_http_ready(health_url):
                return True
        elif is_port_ready(port):
            return True
        time.sleep(0.5)
    return False


def normalize_optional_list(values: Sequence[str] | None, expected: int, default: str | None = None) -> list[str | None]:
    """Expand an optional repeated CLI flag to match the server count."""
    if not values:
        return [default] * expected
    if len(values) != expected:
        raise ValueError(f"Expected {expected} values but received {len(values)}")
    return list(values)


def command_needs_shell(command: str) -> bool:
    """Detect shell-only syntax and use the shell only as a compatibility fallback."""
    return any(marker in command for marker in SHELL_MARKERS)


def launch_server(command: str, cwd: Path) -> subprocess.Popen[str]:
    """Launch a server command with the safest execution mode possible."""
    if command_needs_shell(command):
        print(f"Using shell compatibility mode for: {command}")
        return subprocess.Popen(command, shell=True, cwd=str(cwd))

    return subprocess.Popen(
        shlex.split(command, posix=sys.platform != "win32"),
        cwd=str(cwd),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a command while one or more servers stay alive")
    parser.add_argument("--server", action="append", dest="servers", required=True, help="Server command (repeat per server)")
    parser.add_argument("--port", action="append", dest="ports", type=int, required=True, help="Readiness port for each server")
    parser.add_argument(
        "--server-cwd",
        action="append",
        dest="server_cwds",
        help="Working directory for each server. Prefer this over shell patterns like `cd dir && ...`.",
    )
    parser.add_argument(
        "--health-url",
        action="append",
        dest="health_urls",
        help="Optional HTTP health check URL for each server. When provided, it is used instead of a raw port probe.",
    )
    parser.add_argument("--timeout", type=int, default=60, help="Timeout in seconds per server")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="Command to run after all servers are ready")
    args = parser.parse_args()

    if args.command and args.command[0] == "--":
        args.command = args.command[1:]
    if not args.command:
        print("Error: No command specified to run", file=sys.stderr)
        sys.exit(1)
    if len(args.servers) != len(args.ports):
        print("Error: Number of --server and --port arguments must match", file=sys.stderr)
        sys.exit(1)

    try:
        server_cwds = normalize_optional_list(args.server_cwds, len(args.servers))
        health_urls = normalize_optional_list(args.health_urls, len(args.servers))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    server_processes: list[subprocess.Popen[str]] = []
    try:
        for index, (command, port, cwd_value, health_url) in enumerate(
            zip(args.servers, args.ports, server_cwds, health_urls),
            start=1,
        ):
            cwd = Path(cwd_value).resolve() if cwd_value else Path.cwd()
            print(f"Starting server {index}/{len(args.servers)}: {command}")
            print(f"Working directory: {cwd}")
            process = launch_server(command, cwd)
            server_processes.append(process)

            readiness_target = health_url or f"tcp://127.0.0.1:{port}"
            print(f"Waiting for readiness at {readiness_target} ...")
            if not wait_until_ready(port=port, timeout=args.timeout, health_url=health_url):
                raise RuntimeError(f"Server failed to become ready at {readiness_target} within {args.timeout}s")
            print(f"Server ready: {readiness_target}")

        print(f"\nAll {len(server_processes)} server(s) ready")
        print(f"Running: {' '.join(args.command)}\n")
        result = subprocess.run(args.command)
        sys.exit(result.returncode)

    finally:
        print(f"\nStopping {len(server_processes)} server(s)...")
        for index, process in enumerate(server_processes, start=1):
            try:
                process.terminate()
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            print(f"Server {index} stopped")
        print("All servers stopped")


if __name__ == "__main__":
    main()