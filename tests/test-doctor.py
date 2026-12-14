#!/usr/bin/env python3
"""Offline fixture tests for the UniFi Doctor."""
import importlib.util
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from unittest.mock import Mock, patch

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
args = ["unifi-network-mcp==1.2.3"]
[mcp_servers.unifi.env]
UNIFI_NETWORK_HOST = "example.lan"
UNIFI_NETWORK_USERNAME = 'local-admin'
"""


class DoctorTests(unittest.TestCase):
    def test_agent_config_formats(self):
        for agent in ("claude-code", "cursor"):
            with self.subTest(agent=agent):
                self.assertEqual(doctor.parse_server(agent, MCP_JSON), SERVER)
                self.assertEqual(doctor.parse_server(agent, "{}"), {})
        self.assertEqual(doctor.parse_server("codex", MCP_TOML), SERVER)

    def test_secret_file(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            secret = parent / "secret"
            self.assertIn("missing", doctor.secret_status(secret))
            secret.write_text("fixture-secret")
            secret.chmod(0o600)
            self.assertEqual(doctor.secret_status(secret), "file 600, parent 700")
            secret.chmod(0o644)
            self.assertEqual(doctor.secret_status(secret), "wrong permissions (file 644, parent 700)")

    def test_ssh_stderr(self):
        for stderr, detail, fix in (
            ("connect to host example.lan: Connection refused", "disabled", "Control Plane"),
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
        detail, fix = doctor.login_result(403, {"code": doctor.INVALID})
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

    def test_https_cookie_and_pin(self):
        headers = b"Set-Cookie: TOKEN=header.payload.signature; path=/; samesite=none; secure; httponly\r\n"
        replies = [(200, headers, b"{}"), (200, b"", b'{"data": []}'),
                   (404, b"", b"{}"), (405, b"", b"{}")]
        tls = Mock(spec=doctor.ssl.SSLSocket)
        tls.getpeercert.return_value = b"fixture certificate"
        tls.makefile.side_effect = [BytesIO(
            f"HTTP/1.1 {code} Fixture\r\nContent-Length: {len(body)}\r\n".encode()
            + extra + b"\r\n" + body) for code, extra, body in replies]

        def connect(connection):
            self.assertEqual((connection.host, connection.port), ("2001:db8::1", 443))
            self.assertTrue(connection._context.check_hostname)
            connection.sock = tls

        env = dict(ENV, UNIFI_NETWORK_VERIFY_SSL="true",
                   UNIFI_NETWORK_SSL_FINGERPRINT=doctor.hashlib.sha256(b"fixture certificate").hexdigest())
        with patch.object(doctor.socket, "create_connection"), \
             patch.object(doctor.http.client.HTTPSConnection, "connect", connect):
            password = Mock(**{"read_text.return_value": "fixture-secret"})
            results = {name: fix for name, _, fix in doctor.https_checks("2001:db8::1", env, password)}
            requests = [call.args[0] for call in tls.sendall.call_args_list]
            self.assertEqual([wire.split(b"\r\n", 1)[0] for wire in requests], [
                b"POST /api/auth/login HTTP/1.1", b'{"username": "local-admin", "password": "fixture-secret"}',
                b"GET /proxy/network/api/s/default/stat/device HTTP/1.1",
                b"GET /proxy/network/api/self HTTP/1.1", b"GET /proxy/network/api/s/default/rest/setting/mgmt HTTP/1.1",
            ])
            self.assertIn(b"Cookie: TOKEN=header.payload.signature", requests[2])
            self.assertIsNone(results["Network write"])
            self.assertIn("Verify admin access", results["device SSH"])
            tls.sendall.reset_mock()
            tls.getpeercert.return_value = b"different certificate"
            failed = list(doctor.https_checks("2001:db8::1", env, password))
            self.assertEqual(failed[-1][:2], ("local login", "certificate fingerprint mismatch"))
            tls.sendall.assert_not_called()

    def test_target_mismatches_skip_probes(self):
        with tempfile.TemporaryDirectory() as directory:
            password = Path(directory, "password")
            password.write_text("fixture-secret")
            password.chmod(0o600)
            server = dict(SERVER, env=dict(ENV, UNIFI_NETWORK_PASSWORD_FILE=str(password)))
            Path(directory, ".mcp.json").write_text(json.dumps({"mcpServers": {"unifi": server}}))
            with patch.object(doctor, "ssh", return_value=(0, "hostname example.lan\nuser other\n", "")) as ssh, \
                 patch.object(doctor.socket, "create_connection") as connect:
                results = list(doctor.checks(Path(directory), "claude-code"))
            connect.assert_not_called()
            ssh.assert_called_once_with("-G", "--", "unifi")
        self.assertTrue(any(name == "password file" and fix.startswith("Move") for name, _, fix in results))
        self.assertTrue(any(name == "console SSH" and "Host unifi" in fix for name, _, fix in results))

    def test_one_online_switch_with_matching_key(self):
        with tempfile.TemporaryDirectory() as directory:
            identity = Path(directory) / "test-key"
            identity.with_suffix(".pub").write_text("ssh-ed25519 Zml4dHVyZQ== local-comment")
            settings = {"x_ssh_enabled": True, "x_ssh_username": "device-admin",
                        "x_ssh_keys": [{"key": "Zml4dHVyZQ==", "type": "ssh-ed25519"}]}
            inventory = [{"type": "uap", "ip": "192.0.2.1", "state": 1},
                         {"type": "usw", "ip": "192.0.2.2", "state": 1}]
            config = f"hostname example.lan\nuser root\nidentityfile {identity}\n"
            with patch.object(doctor, "ssh", side_effect=[(0, config, ""), (0, "", ""), (0, "", "")]) as ssh:
                results = list(doctor.check_ssh(ENV["UNIFI_NETWORK_HOST"], (inventory, settings)))
        self.assertEqual(results[-1], ("device SSH", "configured key login works", ""))
        self.assertEqual(ssh.call_args.args[-5:], ("-l", "device-admin", "--", "192.0.2.2", "true"))
        console_args, device_args = ssh.call_args_list[1].args, ssh.call_args_list[2].args
        self.assertIn("-oStrictHostKeyChecking=yes", console_args)
        self.assertIn("-oStrictHostKeyChecking=accept-new", device_args)
        self.assertNotIn("-oStrictHostKeyChecking=accept-new", doctor.SSH)

    def test_invalid_registration_skips_probes(self):
        with tempfile.TemporaryDirectory() as directory:
            argv = ["doctor.py", "--project", directory, "--agent", "claude-code"]
            with patch.object(sys, "argv", argv), patch.object(doctor.shutil, "which", return_value=None):
                for server in ({}, dict(SERVER, command="/fixture/not-uvx"), dict(SERVER, args=["unifi-network-mcp==1.2.3"] * 2)):
                    output = StringIO()
                    Path(directory, ".mcp.json").write_text(json.dumps({"mcpServers": {"unifi": server}}))
                    with self.subTest(server=server), redirect_stdout(output):
                        self.assertEqual(doctor.main(), 1)
                        for row in ("FAIL uvx:", "FAIL MCP registration:", "SKIP local login:", "SKIP device SSH:"):
                            self.assertIn(row, output.getvalue())


if __name__ == "__main__":
    unittest.main()
