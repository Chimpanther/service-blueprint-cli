import heapq

from .models import Blueprint, Service


def _topological_result(services: tuple[Service, ...]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    names = {service.name for service in services}
    indegree = {
        service.name: sum(dependency in names for dependency in service.depends_on)
        for service in services
    }
    dependents: dict[str, list[str]] = {name: [] for name in names}

    for service in services:
        for dependency in service.depends_on:
            if dependency in names:
                dependents[dependency].append(service.name)

    ready = [name for name, degree in indegree.items() if degree == 0]
    heapq.heapify(ready)
    ordered: list[str] = []

    while ready:
        name = heapq.heappop(ready)
        ordered.append(name)
        for dependent in sorted(dependents[name]):
            indegree[dependent] -= 1
            if indegree[dependent] == 0:
                heapq.heappush(ready, dependent)

    blocked = tuple(sorted(names - set(ordered)))
    return tuple(ordered), blocked


def startup_order(services: tuple[Service, ...]) -> tuple[str, ...]:
    """Return a deterministic topological ordering, or an empty tuple on a cycle."""
    ordered, blocked = _topological_result(services)
    return ordered if not blocked else ()


def validate_blueprint(blueprint: Blueprint) -> tuple[str, ...]:
    """Return all dependency and host-port problems in a blueprint."""
    services_by_name = {service.name: service for service in blueprint.services}
    issues: list[str] = []
    occupied_ports: dict[tuple[str, int], list[str]] = {}

    for service in blueprint.services:
        if len(set(service.depends_on)) != len(service.depends_on):
            issues.append(f"{service.name} lists a dependency more than once")

        for dependency in service.depends_on:
            if dependency == service.name:
                issues.append(f"{service.name} cannot depend on itself")
            elif dependency not in services_by_name:
                issues.append(f"{service.name} depends on unknown service {dependency!r}")

        for port in service.ports:
            occupied_ports.setdefault((port.protocol, port.host), []).append(service.name)

    for (protocol, host_port), owners in sorted(occupied_ports.items()):
        if len(owners) > 1:
            names = ", ".join(sorted(owners))
            issues.append(f"host port {host_port}/{protocol} is assigned more than once: {names}")

    ordered, blocked = _topological_result(blueprint.services)
    if blocked:
        names = ", ".join(blocked)
        issues.append(f"a dependency cycle prevents a complete startup order (cycle members or downstream services blocked: {names})")

    return tuple(issues)
