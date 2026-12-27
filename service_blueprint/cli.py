import argparse
import sys
from pathlib import Path

from .config import ConfigurationError, load_blueprint
from .validation import startup_order, validate_blueprint


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="service-blueprint",
        description="Validate service dependencies and port assignments from TOML.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for command, help_text in (
        ("check", "validate the blueprint"),
        ("plan", "show a safe startup order and port map"),
        ("graph", "print a Mermaid dependency graph"),
    ):
        child = commands.add_parser(command, help=help_text)
        child.add_argument("config", type=Path, help="path to a TOML blueprint")
    return parser


def _load_and_validate(path: Path):
    try:
        blueprint = load_blueprint(path)
    except ConfigurationError as error:
        print("Invalid configuration:", file=sys.stderr)
        for message in error.messages:
            print(f"  - {message}", file=sys.stderr)
        return None

    issues = validate_blueprint(blueprint)
    if issues:
        print("Blueprint has problems:", file=sys.stderr)
        for message in issues:
            print(f"  - {message}", file=sys.stderr)
        return None
    return blueprint


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    blueprint = _load_and_validate(args.config)
    if blueprint is None:
        return 1

    if args.command == "check":
        print(f"Blueprint is valid: {len(blueprint.services)} services, no dependency or port conflicts.")
        return 0

    if args.command == "plan":
        order = startup_order(blueprint.services)
        print("Startup order:")
        for position, name in enumerate(order, start=1):
            print(f"  {position}. {name}")
        print("Host port map:")
        mappings = [
            (service.name, port.host, port.container, port.protocol)
            for service in sorted(blueprint.services, key=lambda item: item.name)
            for port in sorted(service.ports, key=lambda item: (item.protocol, item.host, item.container))
        ]
        if not mappings:
            print("  (no published ports)")
        else:
            for name, host, container, protocol in mappings:
                print(f"  {name}: {host}/{protocol} -> container {container}")
        return 0

    ids = {service.name: f"service_{index}" for index, service in enumerate(sorted(blueprint.services, key=lambda item: item.name))}
    print("graph TD")
    for service in sorted(blueprint.services, key=lambda item: item.name):
        print(f'  {ids[service.name]}["{service.name}"]')
    for service in sorted(blueprint.services, key=lambda item: item.name):
        for dependency in sorted(service.depends_on):
            print(f"  {ids[dependency]} --> {ids[service.name]}")
    return 0
