from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from service_blueprint.config import ConfigurationError, load_blueprint
from service_blueprint.models import Blueprint, PortMapping, Service
from service_blueprint.validation import startup_order, validate_blueprint


ROOT = Path(__file__).resolve().parents[1]


class ConfigurationTests(unittest.TestCase):
    def load_text(self, text: str):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "blueprint.toml"
            path.write_text(text, encoding="utf-8")
            return load_blueprint(path)

    def test_loads_services_dependencies_and_ports(self):
        blueprint = self.load_text(
            '[[services]]\nname = "db"\n'
            '[[services.ports]]\nhost = 5432\ncontainer = 5432\n'
            '[[services]]\nname = "api"\ndepends_on = ["db"]\n'
        )
        self.assertEqual([service.name for service in blueprint.services], ["db", "api"])
        self.assertEqual(blueprint.services[0].ports[0], PortMapping(5432, 5432, "tcp"))

    def test_rejects_unknown_fields(self):
        with self.assertRaises(ConfigurationError) as raised:
            self.load_text('[[services]]\nname = "api"\ndepends = ["db"]\n')
        self.assertIn("unknown fields: depends", raised.exception.messages[0])

    def test_rejects_invalid_port_range(self):
        with self.assertRaises(ConfigurationError) as raised:
            self.load_text(
                '[[services]]\nname = "api"\n'
                '[[services.ports]]\nhost = 70000\ncontainer = 80\n'
            )
        self.assertTrue(any("host must be an integer from 1 to 65535" in message for message in raised.exception.messages))

    def test_reports_toml_syntax_errors(self):
        with self.assertRaises(ConfigurationError):
            self.load_text('[[services]\nname = "api"\n')


class ValidationTests(unittest.TestCase):
    def test_startup_order_is_dependency_first_and_deterministic(self):
        services = (
            Service("web", ("api",)),
            Service("api", ("db",)),
            Service("db"),
        )
        self.assertEqual(startup_order(services), ("db", "api", "web"))

    def test_reports_unknown_dependency(self):
        blueprint = Blueprint((Service("api", ("database",)),))
        self.assertIn("api depends on unknown service 'database'", validate_blueprint(blueprint))

    def test_reports_dependency_cycle(self):
        blueprint = Blueprint((Service("api", ("db",)), Service("db", ("api",))))
        self.assertTrue(any("dependency cycle" in issue for issue in validate_blueprint(blueprint)))
        self.assertEqual(startup_order(blueprint.services), ())

    def test_reports_duplicate_host_port_for_same_protocol(self):
        blueprint = Blueprint((
            Service("api", ports=(PortMapping(8080, 8000),)),
            Service("web", ports=(PortMapping(8080, 3000),)),
        ))
        self.assertTrue(any("8080/tcp is assigned more than once" in issue for issue in validate_blueprint(blueprint)))

    def test_allows_same_host_number_for_tcp_and_udp(self):
        blueprint = Blueprint((
            Service("tcp-app", ports=(PortMapping(5353, 5353, "tcp"),)),
            Service("udp-app", ports=(PortMapping(5353, 5353, "udp"),)),
        ))
        self.assertEqual(validate_blueprint(blueprint), ())

    def test_rejects_self_dependency(self):
        blueprint = Blueprint((Service("api", ("api",)),))
        self.assertTrue(any("cannot depend on itself" in issue for issue in validate_blueprint(blueprint)))


class CommandLineTests(unittest.TestCase):
    def test_check_and_plan_commands(self):
        config = ROOT / "examples" / "stack.toml"
        check = subprocess.run(
            [sys.executable, "-m", "service_blueprint", "check", str(config)],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        plan = subprocess.run(
            [sys.executable, "-m", "service_blueprint", "plan", str(config)],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertIn("3 services", check.stdout)
        self.assertEqual(plan.returncode, 0, plan.stderr)
        self.assertLess(plan.stdout.index("1. database"), plan.stdout.index("2. api"))
        self.assertIn("api: 8080/tcp -> container 8000", plan.stdout)

    def test_graph_command_prints_dependency_edges(self):
        config = ROOT / "examples" / "stack.toml"
        result = subprocess.run(
            [sys.executable, "-m", "service_blueprint", "graph", str(config)],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("graph TD", result.stdout)
        self.assertIn("-->", result.stdout)


if __name__ == "__main__":
    unittest.main()
