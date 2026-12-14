#!/usr/bin/env python3
"""Offline fixture tests for the UniFi Doctor."""
import importlib.util
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "skills/unifi-network/scripts/doctor.py"
SPEC = importlib.util.spec_from_file_location("doctor", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
doctor = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(doctor)

ENV = {"UNIFI_NETWORK_HOST": "example.lan", "UNIFI_NETWORK_USERNAME": "local-admin"}
SERVER = {"command": "uvx", "args": ["unifi-network-mcp==1.2.3"], "env": ENV}
MCP_JSON = json.dumps({"mcpServers": {"unifi": SERVER}})
MCP_TOML = """[mcp_servers.unifi]
command = 'uvx'
args = [
  "unifi-network-mcp==1.2.3", # package pin
]

[mcp_servers.unifi.env]
UNIFI_NETWORK_HOST = "example.lan"
UNIFI_NETWORK_USERNAME = 'local-admin'

[mcp_servers.other]
command = "ignored"
"""


class DoctorTests(unittest.TestCase):
    def test_agent_config_formats(self):
        for agent in ("claude-code", "cursor"):
            with self.subTest(agent=agent):
                self.assertEqual(doctor.parse_server(agent, MCP_JSON), SERVER)
                self.assertEqual(doctor.parse_server(agent, "{}"), {})
        self.assertEqual(doctor.parse_server("codex", MCP_TOML), SERVER)
        self.assertEqual(doctor.parse_server("codex", MCP_TOML, parser=None), SERVER)

    def test_secret_file(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            secret = parent / "secret"
            self.assertIn("missing", doctor.secret_status(secret))
            secret.touch()
            secret.chmod(0o600)
            self.assertIn("non-empty", doctor.secret_status(secret))
            secret.write_text("fixture-secret")
            parent.chmod(0o755)
            secret.chmod(0o644)
            self.assertEqual(doctor.secret_status(secret), "wrong permissions (file 644, parent 755)")
            parent.chmod(0o700)
            secret.chmod(0o600)
            self.assertEqual(doctor.secret_status(secret), "file 600, parent 700")

    def test_ssh_stderr(self):
        for stderr, detail, fix in (
            ("connect to host example.lan: Connection refused", "disabled", "Control Plane"),
            ("Connection timed out", "disabled", "Control Plane"),
            ("Permission denied (publickey,password).", "not accepted", "ssh-copy-id"),
            ("REMOTE HOST IDENTIFICATION HAS CHANGED", "host key changed", "ssh-keygen -R"),
            ("Host key verification failed.", "untrusted", "Verify the fingerprint"),
            ("Could not resolve hostname example.lan", "unresolved", "Host block"),
        ):
            with self.subTest(stderr=stderr):
                result, action = doctor.ssh_result(stderr)
                self.assertIn(detail, result)
                self.assertIn(fix, action)

    def test_login_response(self):
        self.assertEqual(doctor.login_result(200, {}), ("accepted", ""))
        for status in (400, 401, 403):
            with self.subTest(status=status):
                detail, fix = doctor.login_result(status, {"code": doctor.INVALID})
                self.assertEqual(detail, "wrong username or password")
                self.assertIn("case-sensitive", fix)
                self.assertIn("in-pane.sh secret", fix)
        self.assertIn("Wait", doctor.login_result(429, {})[1])
        self.assertEqual(doctor.login_result(500, {"message": "fixture-secret"})[0],
                         "HTTP 500 (Internal Server Error)")

    def test_failed_login_is_attempted_once(self):
        with tempfile.TemporaryDirectory() as directory:
            password = Path(directory) / "password"
            password.write_text("fixture-secret\n")
            with patch.object(doctor.socket, "create_connection"), \
                 patch.object(doctor, "request", return_value=(403, {"code": doctor.INVALID})) as request:
                results = list(doctor.https_checks(ENV["UNIFI_NETWORK_HOST"], ENV, password))
        self.assertEqual([name for name, _, _ in results], ["console HTTPS", "local login"])
        self.assertEqual(request.call_count, 1)
        self.assertNotIn("fixture-secret", str(results))

    def test_one_online_switch_with_matching_key(self):
        with tempfile.TemporaryDirectory() as directory:
            identity = Path(directory) / "test-key"
            identity.with_suffix(".pub").write_text("ssh-ed25519 Zml4dHVyZQ== local-comment")
            settings = {"x_ssh_enabled": True, "x_ssh_username": "device-admin",
                        "x_ssh_keys": [{"key": "Zml4dHVyZQ==", "type": "ssh-ed25519"}]}
            inventory = [{"type": "uap", "ip": "192.0.2.1", "state": 1},
                         {"type": "usw", "ip": "192.0.2.2", "state": 1}]
            config = f"hostname example.lan\nidentityfile {identity}\n"
            with patch.object(doctor, "ssh", side_effect=[(0, config, ""), (0, "", ""), (0, "", "")]) as ssh:
                results = list(doctor.check_ssh("unifi", (inventory, settings)))
        self.assertEqual(results[-1], ("device SSH", "configured key login works", ""))
        self.assertEqual(ssh.call_args.args[-5:], ("-l", "device-admin", "--", "192.0.2.2", "true"))

    def test_missing_registration_skips_probes(self):
        with tempfile.TemporaryDirectory() as directory:
            output = StringIO()
            with patch.object(sys, "argv", ["doctor.py", "--project", directory, "--agent", "cursor"]), \
                 patch.object(doctor.shutil, "which", return_value=None), redirect_stdout(output):
                self.assertEqual(doctor.main(), 1)
        self.assertIn("FAIL uvx:", output.getvalue())
        self.assertIn("FAIL MCP registration:", output.getvalue())
        self.assertIn("SKIP local login:", output.getvalue())
        self.assertIn("SKIP device SSH:", output.getvalue())


if __name__ == "__main__":
    unittest.main()
