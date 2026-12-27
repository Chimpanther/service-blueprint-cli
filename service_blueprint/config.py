from pathlib import Path
import re
import tomllib

from .models import Blueprint, PortMapping, Service


_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_-]*$")
_ROOT_FIELDS = {"services"}
_SERVICE_FIELDS = {"name", "depends_on", "ports"}
_PORT_FIELDS = {"host", "container", "protocol"}


class ConfigurationError(ValueError):
    def __init__(self, messages: list[str]) -> None:
        self.messages = tuple(messages)
        super().__init__("; ".join(messages))


def _is_integer(value: object) -> bool:
    return type(value) is int


def load_blueprint(path: str | Path) -> Blueprint:
    """Read and parse a TOML service blueprint."""
    source = Path(path)
    try:
        with source.open("rb") as file:
            document = tomllib.load(file)
    except OSError as error:
        raise ConfigurationError([f"could not read {source}: {error.strerror or error}"]) from error
    except tomllib.TOMLDecodeError as error:
        raise ConfigurationError([f"invalid TOML: {error}"]) from error

    issues: list[str] = []
    if not isinstance(document, dict):
        raise ConfigurationError(["the document must be a TOML table"])

    unknown_root = sorted(set(document) - _ROOT_FIELDS)
    if unknown_root:
        issues.append(f"unknown top-level fields: {', '.join(unknown_root)}")

    raw_services = document.get("services")
    if not isinstance(raw_services, list):
        issues.append("services must be an array of tables")
        raise ConfigurationError(issues)
    if not raw_services:
        issues.append("define at least one service")

    services: list[Service] = []
    seen_names: set[str] = set()

    for index, raw_service in enumerate(raw_services):
        prefix = f"services[{index}]"
        if not isinstance(raw_service, dict):
            issues.append(f"{prefix} must be a table")
            continue

        unknown_fields = sorted(set(raw_service) - _SERVICE_FIELDS)
        if unknown_fields:
            issues.append(f"{prefix} has unknown fields: {', '.join(unknown_fields)}")

        name = raw_service.get("name")
        if not isinstance(name, str) or not _NAME_PATTERN.fullmatch(name):
            issues.append(f"{prefix}.name must start with a lowercase letter and contain only lowercase letters, digits, underscores, or hyphens")
            continue
        if name in seen_names:
            issues.append(f"service name {name!r} is defined more than once")
        seen_names.add(name)

        raw_dependencies = raw_service.get("depends_on", [])
        dependencies: list[str] = []
        if not isinstance(raw_dependencies, list):
            issues.append(f"{prefix}.depends_on must be an array of service names")
        else:
            for dependency_index, dependency in enumerate(raw_dependencies):
                if not isinstance(dependency, str) or not dependency:
                    issues.append(f"{prefix}.depends_on[{dependency_index}] must be a non-empty string")
                else:
                    dependencies.append(dependency)

        raw_ports = raw_service.get("ports", [])
        ports: list[PortMapping] = []
        if not isinstance(raw_ports, list):
            issues.append(f"{prefix}.ports must be an array of tables")
        else:
            for port_index, raw_port in enumerate(raw_ports):
                port_prefix = f"{prefix}.ports[{port_index}]"
                if not isinstance(raw_port, dict):
                    issues.append(f"{port_prefix} must be a table")
                    continue

                unknown_port_fields = sorted(set(raw_port) - _PORT_FIELDS)
                if unknown_port_fields:
                    issues.append(f"{port_prefix} has unknown fields: {', '.join(unknown_port_fields)}")

                host = raw_port.get("host")
                container = raw_port.get("container")
                protocol = raw_port.get("protocol", "tcp")
                valid = True

                for field_name, value in (("host", host), ("container", container)):
                    if not _is_integer(value) or not 1 <= value <= 65535:
                        issues.append(f"{port_prefix}.{field_name} must be an integer from 1 to 65535")
                        valid = False

                if not isinstance(protocol, str) or protocol.lower() not in {"tcp", "udp"}:
                    issues.append(f"{port_prefix}.protocol must be tcp or udp")
                    valid = False

                if valid:
                    ports.append(PortMapping(host, container, protocol.lower()))

        services.append(Service(name, tuple(dependencies), tuple(ports)))

    if issues:
        raise ConfigurationError(issues)
    return Blueprint(tuple(services))
