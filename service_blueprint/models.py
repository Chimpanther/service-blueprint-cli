from dataclasses import dataclass


@dataclass(frozen=True)
class PortMapping:
    host: int
    container: int
    protocol: str = "tcp"


@dataclass(frozen=True)
class Service:
    name: str
    depends_on: tuple[str, ...] = ()
    ports: tuple[PortMapping, ...] = ()


@dataclass(frozen=True)
class Blueprint:
    services: tuple[Service, ...]
