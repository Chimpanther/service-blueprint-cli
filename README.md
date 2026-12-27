# Service Blueprint CLI

A small Python command-line tool for checking a service stack before you try to start it. It reads a TOML file, validates service dependencies and published host ports, then prints a startup plan or a Mermaid graph.

The tool does not start containers or connect to a host; it only validates the blueprint.

## Requirements

- Python 3.11 or newer
- No runtime dependencies

## Run

From this directory:

```sh
python3 -m service_blueprint check examples/stack.toml
python3 -m service_blueprint plan examples/stack.toml
python3 -m service_blueprint graph examples/stack.toml
```

Run the test suite with:

```sh
sh test.sh
```

## Configuration

Each service is a TOML table. A service can list dependencies and published ports. Port conflicts are checked by host port and protocol. The example in `examples/stack.toml` models a database, an API, and a web app.

The plan command orders dependencies first. The graph command emits Mermaid text.

## What it checks

- Service names and TOML field types
- References to missing services and self-dependencies
- Dependency cycles
- Host port conflicts for TCP and UDP

This project is a learning exercise built with Python’s standard library.
