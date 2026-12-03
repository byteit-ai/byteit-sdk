"""The ``byteit`` command: every public API operation as a command.

The commands are read from ``commands.json``, generated with this SDK from the
same API definition, so a new API operation is a new command with no code here.
Operations that manage API keys or delete data are not offered.

Authenticate with ``--api-key`` or the ``BYTEIT_API_KEY`` environment variable.
Every command is one API request, retried only when the API answers 429 (after
the wait it asks for). ``byteit wait`` polls a job with backoff, so scripts and
AI agents do not need a polling loop of their own.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

CATALOGUE_PATH = Path(__file__).with_name("commands.json")
API_KEY_ENV = "BYTEIT_API_KEY"
BASE_URL_ENV = "BYTEIT_BASE_URL"
DEFAULT_BASE_URL = "https://byteit.ai"
TIMEOUT_SECONDS = 60.0

EXIT_OK, EXIT_API_ERROR, EXIT_USAGE, EXIT_TIMEOUT = 0, 1, 2, 3

# A 429 means the request was not processed, so even a create is safe to resend.
MAX_RATE_LIMIT_RETRIES = 3
MAX_RETRY_AFTER_SECONDS = 60.0

STATUS_COMMAND = "read-job-status"
COMPLETED_STATUS = "completed"
FAILED_STATUSES = frozenset({"failed", "error", "cancelled"})
# 1s, 1.5s, 2.25s, ... capped at 10s: the SDK's own polling schedule.
POLL_FIRST_SECONDS, POLL_FACTOR, POLL_MAX_SECONDS = 1.0, 1.5, 10.0

_JSON_TYPES = frozenset({"integer", "number", "boolean", "object", "array"})


@dataclass(frozen=True)
class Command:
    """One API operation offered as a command."""

    name: str
    title: str
    description: str
    method: str
    path: str
    path_params: tuple[str, ...]
    query_params: tuple[str, ...]
    body_encoding: str | None
    file_fields: tuple[str, ...]
    read_only: bool
    properties: dict[str, Any]
    required: tuple[str, ...]

    @classmethod
    def from_catalogue(cls, entry: dict[str, Any]) -> Command:
        """Build a command from its entry in ``commands.json``."""
        schema = entry["input_schema"]
        return cls(
            name=entry["name"].replace("_", "-"),
            title=entry["title"],
            description=entry["description"],
            method=entry["method"],
            path=entry["path"],
            path_params=tuple(entry["path_params"]),
            query_params=tuple(entry["query_params"]),
            body_encoding=entry["body_encoding"],
            file_fields=tuple(entry["file_fields"]),
            read_only=entry["read_only"],
            properties=schema.get("properties") or {},
            required=tuple(schema.get("required") or ()),
        )


@dataclass(frozen=True)
class Catalogue:
    """API version and commands by name."""

    version: str
    commands: dict[str, Command]

    @classmethod
    def load(cls, path: Path = CATALOGUE_PATH) -> Catalogue:
        """Read the generated ``commands.json``."""
        data = json.loads(path.read_text(encoding="utf-8"))
        commands = (Command.from_catalogue(entry) for entry in data["tools"])
        return cls(data["version"], {command.name: command for command in commands})


class UsageError(Exception):
    """The arguments cannot form an API request."""


def main(
    argv: list[str] | None = None,
    *,
    catalogue: Catalogue | None = None,
    transport: httpx.BaseTransport | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    """Run one command; return the process exit code."""
    catalogue = catalogue or Catalogue.load()
    args = build_parser(catalogue).parse_args(argv)
    if not args.api_key:
        print(f"byteit: set {API_KEY_ENV} or pass --api-key.", file=sys.stderr)
        return EXIT_USAGE
    client = httpx.Client(
        base_url=args.base_url,
        headers={
            "X-API-Key": args.api_key,
            "User-Agent": f"byteit-cli/{catalogue.version}",
        },
        timeout=TIMEOUT_SECONDS,
        transport=transport,
    )
    with client:
        try:
            if args.command == "wait":
                status = catalogue.commands[STATUS_COMMAND]
                return wait(client, status, args.id, args.timeout, sleep)
            command = catalogue.commands[args.command]
            response = send(client, command, _arguments(command, args), sleep)
        except UsageError as error:
            print(f"byteit: {error}", file=sys.stderr)
            return EXIT_USAGE
        except httpx.HTTPError as error:
            print(f"byteit: cannot reach {args.base_url}: {error}", file=sys.stderr)
            return EXIT_API_ERROR
        return print_response(response, getattr(args, "output", None))


def build_parser(catalogue: Catalogue) -> argparse.ArgumentParser:
    """Build the argument parser: global options plus one subcommand per command."""
    parser = argparse.ArgumentParser(
        prog="byteit",
        description="ByteIt API from the command line. Run `byteit COMMAND -h` "
        "for the options of a command.",
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get(API_KEY_ENV),
        help=f"API key (default: ${API_KEY_ENV}). Prefer the variable: a flag is "
        "visible in shell history and the process list",
    )
    parser.add_argument(
        "--base-url",
        default=os.environ.get(BASE_URL_ENV, DEFAULT_BASE_URL),
        help=f"API address (default: ${BASE_URL_ENV} or {DEFAULT_BASE_URL})",
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    for command in catalogue.commands.values():
        _add_command(commands, command)
    if STATUS_COMMAND in catalogue.commands:
        waiting = commands.add_parser(
            "wait",
            help="Wait until a job is completed or failed",
            description="Poll a job's status with backoff (1s up to 10s) until it "
            "is completed (exit 0) or failed (exit 1), or the timeout (exit 3).",
        )
        waiting.add_argument("--id", required=True, help="Job id")
        waiting.add_argument(
            "--timeout", type=float, default=600.0, help="Seconds (default: 600)"
        )
    return parser


def _add_command(commands: Any, command: Command) -> None:
    sub = commands.add_parser(
        command.name,
        help=command.title,
        description=command.description,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    for name, schema in command.properties.items():
        sub.add_argument(
            f"--{name.replace('_', '-')}", dest=name, **_option(command, name, schema)
        )
    if command.read_only:
        sub.add_argument(
            "--output", "-o", type=Path, help="Write the response to this file"
        )


def _option(command: Command, name: str, schema: dict[str, Any]) -> dict[str, Any]:
    help_text = schema.get("description", "").split("\n")[0]
    option: dict[str, Any] = {"required": name in command.required}
    if name in command.file_fields and schema.get("type") == "array":
        return {
            **option,
            "type": Path,
            "action": "append",
            "help": "File path (repeatable)",
        }
    if name in command.file_fields:
        return {**option, "type": Path, "help": "File path"}
    if "enum" in schema:
        option["choices"] = schema["enum"]
    if schema.get("type") in _JSON_TYPES:
        option["type"] = _json_value
        help_text = f"{help_text} (JSON, or @file.json)".strip()
    return {**option, "help": help_text}


def _json_value(text: str) -> Any:
    try:
        if text.startswith("@"):
            text = Path(text[1:]).read_text(encoding="utf-8")
    except OSError as error:
        raise argparse.ArgumentTypeError(f"cannot read {text[1:]}") from error
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise argparse.ArgumentTypeError(f"not valid JSON: {error.msg}") from error


def _arguments(command: Command, args: argparse.Namespace) -> dict[str, Any]:
    return {
        name: getattr(args, name)
        for name in command.properties
        if getattr(args, name, None) is not None
    }


def send(
    client: httpx.Client,
    command: Command,
    arguments: dict[str, Any],
    sleep: Callable[[float], None] = time.sleep,
) -> httpx.Response:
    """Send the command's API request, waiting out up to 3 rate-limit answers."""
    request = _request(client, command, arguments)
    for attempt in range(MAX_RATE_LIMIT_RETRIES + 1):
        response = client.send(request)
        if response.status_code != 429 or attempt == MAX_RATE_LIMIT_RETRIES:
            return response
        delay = _retry_after(response)
        print(f"byteit: rate limited, retrying in {delay:g}s", file=sys.stderr)
        sleep(delay)
    return response


def _request(
    client: httpx.Client, command: Command, arguments: dict[str, Any]
) -> httpx.Request:
    path = command.path
    for name in command.path_params:
        if name not in arguments:
            raise UsageError(f"--{name.replace('_', '-')} is required")
        path = path.replace(f"{{{name}}}", quote(str(arguments[name]), safe=""))
    query = {
        name: _form_value(arguments[name])
        for name in command.query_params
        if name in arguments
    }
    consumed = {*command.path_params, *command.query_params}
    body = {name: value for name, value in arguments.items() if name not in consumed}
    if command.body_encoding == "json":
        return client.build_request(command.method, path, params=query, json=body)
    if command.body_encoding == "multipart":
        files = [
            (name, _upload(file))
            for name in command.file_fields
            if name in body
            for file in _paths(body[name])
        ]
        data = {
            name: _form_value(value)
            for name, value in body.items()
            if name not in command.file_fields
        }
        return client.build_request(
            command.method, path, params=query, data=data, files=files
        )
    return client.build_request(command.method, path, params=query)


def _paths(value: Path | list[Path]) -> list[Path]:
    return value if isinstance(value, list) else [value]


def _upload(path: Path) -> tuple[str, bytes]:
    if not path.is_file():
        raise UsageError(f"no such file: {path}")
    return path.name, path.read_bytes()


def _form_value(value: Any) -> str:
    """Encode a non-file form or query value the way the API parses it."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value)
    return str(value)


def _retry_after(response: httpx.Response) -> float:
    try:
        seconds = float(response.headers.get("Retry-After", "1"))
    except ValueError:
        seconds = 1.0
    return min(max(seconds, 1.0), MAX_RETRY_AFTER_SECONDS)


def wait(
    client: httpx.Client,
    status: Command,
    job_id: str,
    timeout: float,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    """Poll a job until it is done; print its last status; return the exit code."""
    delays = _poll_delays(timeout)
    while True:
        response = send(client, status, {"id": job_id}, sleep)
        code = _finished(response)
        if code is not None:
            return code
        delay = next(delays, None)
        if delay is None:
            print(f"byteit: job {job_id} not done after {timeout:g}s", file=sys.stderr)
            return EXIT_TIMEOUT
        sleep(delay)


def _finished(response: httpx.Response) -> int | None:
    """Print a final status and return its exit code; None while the job runs."""
    if response.status_code >= 400:
        return print_response(response, None)
    processing_status = response.json().get("processing_status")
    if processing_status == COMPLETED_STATUS:
        return print_response(response, None)
    if processing_status in FAILED_STATUSES:
        print_response(response, None)
        return EXIT_API_ERROR
    return None


def _poll_delays(timeout: float) -> Iterator[float]:
    deadline = time.monotonic() + timeout
    delay = POLL_FIRST_SECONDS
    while time.monotonic() + delay < deadline:
        yield delay
        delay = min(delay * POLL_FACTOR, POLL_MAX_SECONDS)


def print_response(response: httpx.Response, output: Path | None) -> int:
    """Print (or save) the response body; return the exit code."""
    code = EXIT_API_ERROR if response.status_code >= 400 else EXIT_OK
    if output is not None and code == EXIT_OK:
        output.write_bytes(response.content)
        print(f"Saved {len(response.content)} bytes to {output}", file=sys.stderr)
        return code
    stream = sys.stderr if code else sys.stdout
    if not response.content:
        print(f"Done (HTTP {response.status_code}).", file=stream)
        return code
    try:
        text = response.content.decode("utf-8")
    except UnicodeDecodeError:
        print(
            f"The response is a binary file ({response.headers.get('Content-Type')}); "
            "save it with --output FILE.",
            file=sys.stderr,
        )
        return EXIT_USAGE
    print(_pretty(text), file=stream)
    return code


def _pretty(text: str) -> str:
    """Indent a JSON body; leave any other text as it is."""
    try:
        return json.dumps(json.loads(text), indent=2, ensure_ascii=False)
    except ValueError:
        return text
