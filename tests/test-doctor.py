#!/usr/bin/env python3
"""Offline fixture tests for the UniFi Doctor."""
import base64
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from unittest.mock import Mock, call, patch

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
DEVICE_IP = "192.0.2.2"
HOST_KEY_BLOB = b"fixture RSA host key"
HOST_KEY_LINE = f"{DEVICE_IP} ssh-rsa {base64.b64encode(HOST_KEY_BLOB).decode()}\n"
# Real ssh-keyscan output also prints a banner comment on stdout.
SCAN_OUTPUT = f"# {DEVICE_IP}:22 SSH-2.0-dropbear\n" + HOST_KEY_LINE
FINGERPRINT = hashlib.md5(HOST_KEY_BLOB).digest().hex(":").upper()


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
            for fingerprint in (None, " \t\n"):
                with self.subTest(fingerprint=fingerprint), \
                     patch.object(doctor.socket, "create_connection"), \
                     patch.object(doctor, "session", wraps=doctor.session) as session, \
                     patch.object(doctor, "request", return_value=(403, {"code": doctor.INVALID})) as request:
                    env = dict(ENV, UNIFI_NETWORK_VERIFY_SSL="true", UNIFI_NETWORK_SSL_FINGERPRINT=fingerprint)
                    results = list(doctor.https_checks(ENV["UNIFI_NETWORK_HOST"], env, password))
                    self.assertEqual([name for name, _, _ in results], ["console HTTPS", "local login"])
                    self.assertEqual(request.call_count, 1)
                    context, pin = session.call_args.args
                    self.assertIsNone(pin)
                    self.assertTrue(context.check_hostname)
                    self.assertEqual(context.verify_mode, doctor.ssl.CERT_REQUIRED)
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
            connection.sock = tls

        digest = doctor.hashlib.sha256(b"fixture certificate").hexdigest().upper()
        env = dict(ENV, UNIFI_NETWORK_SSL_FINGERPRINT="SHA256 Fingerprint=" + ":".join(
            digest[i:i + 2] for i in range(0, 64, 2)))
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
            alternate = dict(env, UNIFI_NETWORK_SSL_FINGERPRINT=f"  label = {digest[:32]}\t{digest[32:]}  ")
            failed = list(doctor.https_checks("2001:db8::1", alternate, password))
            self.assertEqual(failed[-1][:2], ("local login", "certificate fingerprint mismatch"))
            tls.sendall.assert_not_called()

    def test_unverified_console_fails_closed_before_credentials(self):
        password = Mock()
        for env, detail in ((ENV, "console certificate not verified or pinned"),
                            (dict(ENV, UNIFI_NETWORK_VERIFY_SSL="false"), "console certificate not verified or pinned"),
                            (dict(ENV, UNIFI_NETWORK_SSL_FINGERPRINT=" \t"), "console certificate not verified or pinned"),
                            (dict(ENV, UNIFI_NETWORK_SSL_FINGERPRINT="abc"), "UNIFI_NETWORK_SSL_FINGERPRINT is not a SHA-256 fingerprint"),
                            (dict(ENV, UNIFI_NETWORK_SSL_FINGERPRINT="prefix=="), "UNIFI_NETWORK_SSL_FINGERPRINT is not a SHA-256 fingerprint")):
            with self.subTest(env=env), patch.object(doctor.socket, "create_connection"), \
                 patch.object(doctor, "request") as request:
                results = list(doctor.https_checks("example.lan", env, password))
            self.assertEqual(results[-1][:2], ("local login", detail))
            self.assertIn("TLS pin step", results[-1][2])
            request.assert_not_called()
            password.read_text.assert_not_called()

    def test_claude_approval_is_scoped_to_unifi(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            settings = project / ".claude/settings.local.json"
            settings.parent.mkdir()
            for content, passes in (({"enabledMcpjsonServers": ["unifi"]}, True),
                                    ({"enabledMcpjsonServers": ["other"]}, False),
                                    ({"enableAllProjectMcpServers": True}, False),
                                    ({"enableAllProjectMcpServers": True, "enabledMcpjsonServers": ["unifi"]}, False),
                                    ({}, False)):
                settings.write_text(json.dumps(content))
                with self.subTest(content=content):
                    fix = doctor.project_approval(project, "claude-code")[1]
                    self.assertEqual(fix == "", passes)
                    if "enableAllProjectMcpServers" in content:
                        self.assertIn('add "unifi" to enabledMcpjsonServers, preserving existing entries', fix)
            self.assertEqual(doctor.project_approval(project, "cursor")[1], None)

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

    def test_erase_tools_check_uses_registered_env(self):
        with tempfile.TemporaryDirectory() as directory:
            argv = ["doctor.py", "--project", directory, "--agent", "claude-code"]
            path = Path(directory, ".mcp.json")
            for gates, expected in (
                ({}, "fail"),
                ({"UNIFI_POLICY_NETWORK_DESTRUCTIVE": "false"}, "fail"),
                ({"UNIFI_POLICY_NETWORK_DELETE": "true", "UNIFI_POLICY_DESTRUCTIVE": "true"}, "fail"),
                ({"UNIFI_POLICY_NETWORK_DESTRUCTIVE": "true"}, "pass"),
                ({"UNIFI_POLICY_NETWORK_DESTRUCTIVE": " Yes "}, "pass"),
                ({"UNIFI_POLICY_NETWORK_DESTRUCTIVE": "1"}, "pass"),
                ({"UNIFI_POLICY_NETWORK_CLIENTS_DESTRUCTIVE": "true"}, "fail"),
                ({"UNIFI_POLICY_NETWORK_CLIENTS_DESTRUCTIVE": "on", "UNIFI_POLICY_NETWORK_SYSTEM_DESTRUCTIVE": "true"}, "pass"),
                ({"UNIFI_POLICY_NETWORK_DESTRUCTIVE": "true", "UNIFI_POLICY_NETWORK_CLIENTS_DESTRUCTIVE": "false"}, "fail"),
                ({"UNIFI_POLICY_NETWORK_DESTRUCTIVE": "true", "UNIFI_POLICY_NETWORK_CLIENTS_DESTRUCTIVE": ""}, "pass"),
            ):
                server = dict(SERVER, env=ENV | gates)
                path.write_text(json.dumps({"mcpServers": {"unifi": server}}))
                output = StringIO()
                with self.subTest(gates=gates), patch.object(sys, "argv", argv), redirect_stdout(output), \
                     patch.object(doctor.shutil, "which", return_value="/fixture/uvx"), patch.object(doctor, "check_ssh", return_value=()):
                    doctor.main()
                    report = json.loads(output.getvalue())
                    check = next(check for check in report["checks"] if check["name"] == "erase tools")
                    self.assertEqual(check["status"], expected)
                    self.assertEqual(check["fix"], "" if expected == "pass" else (
                        'Set "UNIFI_POLICY_NETWORK_DESTRUCTIVE": "true" in the unifi env in .mcp.json, remove category '
                        '*_DESTRUCTIVE overrides that are not true, then restart the agent session.'))

    def device_ssh_fixture(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(doctor, "getpwuid", return_value=Mock(pw_dir=directory)))
        identity = Path(directory, "test-key")
        identity.with_suffix(".pub").write_text("ssh-ed25519 Zml4dHVyZQ== local-comment")
        settings = {"x_ssh_enabled": True, "x_ssh_username": "device-admin",
                    "x_ssh_keys": [{"key": "Zml4dHVyZQ==", "type": "ssh-ed25519"}]}
        inventory = [
            {"type": "uap", "ip": "192.0.2.1", "state": 1, "x_ssh_hostkey_fingerprint": FINGERPRINT},
            {"type": "usw", "ip": "192.0.2.3", "state": 1},
            {"type": "usw", "ip": DEVICE_IP, "state": 1, "x_ssh_hostkey_fingerprint": FINGERPRINT},
            {"type": "usw", "ip": "192.0.2.4", "state": 0, "x_ssh_hostkey_fingerprint": FINGERPRINT},
        ]
        config = f"hostname example.lan\nuser root\nidentityfile {identity}\n"
        ssh = self.enterContext(patch.object(doctor, "ssh", side_effect=[(0, config, ""), (0, "", ""), (0, "", "")]))
        key_tool = self.enterContext(patch.object(doctor, "ssh_tool"))
        return inventory, settings, Path(directory, ".ssh", "known_hosts"), ssh, key_tool

    def test_known_device_uses_strict_ssh(self):
        inventory, settings, known_hosts, ssh, key_tool = self.device_ssh_fixture()
        known_hosts.parent.mkdir()
        known_hosts.write_text(HOST_KEY_LINE)
        key_tool.return_value = (0, SCAN_OUTPUT, "")
        results = list(doctor.check_ssh(ENV["UNIFI_NETWORK_HOST"], (inventory, settings)))
        self.assertEqual(results[-1], ("device SSH", "configured key login works", ""))
        key_tool.assert_called_once_with("ssh-keygen", "-F", DEVICE_IP)
        ssh.assert_any_call("-oStrictHostKeyChecking=yes", "--", "unifi", "true")
        self.assertIn("-oStrictHostKeyChecking=yes", ssh.call_args.args)
        self.assertNotIn("-oHostKeyAlgorithms=ssh-rsa", ssh.call_args.args)
        self.assertEqual(ssh.call_args.args[-5:], ("-l", "device-admin", "--", DEVICE_IP, "true"))
        self.assertFalse(any("StrictHostKeyChecking" in option for option in doctor.SSH))
        self.assertEqual(known_hosts.read_text(), HOST_KEY_LINE)

    def test_unknown_device_appends_matching_key_before_strict_ssh(self):
        inventory, settings, known_hosts, ssh, key_tool = self.device_ssh_fixture()
        known_hosts.parent.mkdir()
        existing = "# existing entry without a trailing newline"
        known_hosts.write_text(existing)
        key_tool.side_effect = [(1, "", ""), (0, SCAN_OUTPUT, "")]
        config, console, _ = ssh.side_effect
        responses = iter((config, console))

        def connect(*args):
            if DEVICE_IP not in args:
                return next(responses)
            self.assertEqual(known_hosts.read_text(), existing + "\n" + HOST_KEY_LINE)
            self.assertIn("-oStrictHostKeyChecking=yes", args)
            self.assertIn("-oHostKeyAlgorithms=ssh-rsa", args)
            self.assertEqual(args[-3:], ("--", DEVICE_IP, "true"))
            return 0, "", ""

        ssh.side_effect = connect
        results = list(doctor.check_ssh(ENV["UNIFI_NETWORK_HOST"], (inventory, settings)))
        self.assertEqual(results[-1], ("device SSH", "configured key login works", ""))
        self.assertEqual(key_tool.call_args_list, [call("ssh-keygen", "-F", DEVICE_IP),
                                                  call("ssh-keyscan", "-t", "rsa", "-T", "5", DEVICE_IP)])

    def test_sha256_controller_fingerprint_is_accepted(self):
        sha256 = "SHA256:" + base64.b64encode(hashlib.sha256(HOST_KEY_BLOB).digest()).decode().rstrip("=")
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(doctor, "ssh_tool", return_value=(0, SCAN_OUTPUT, "")):
            known_hosts = Path(directory) / "known_hosts"
            self.assertEqual(doctor.trust_device_key(DEVICE_IP, sha256, known_hosts), ("", ""))
            self.assertEqual(known_hosts.read_text(), HOST_KEY_LINE)
            self.assertEqual(known_hosts.stat().st_mode & 0o777, 0o600)
            known_hosts.unlink()
            swapped = sha256[:7] + sha256[7:].swapcase()
            self.assertNotEqual(doctor.trust_device_key(DEVICE_IP, swapped, known_hosts)[0], "")
            self.assertFalse(known_hosts.exists())

    def test_unknown_device_mismatch_fails_without_adding_key(self):
        inventory, settings, known_hosts, ssh, key_tool = self.device_ssh_fixture()
        inventory[2]["x_ssh_hostkey_fingerprint"] = ":".join(["00"] * 16)
        key_tool.return_value = (0, SCAN_OUTPUT, "")
        results = list(doctor.check_ssh(ENV["UNIFI_NETWORK_HOST"], (inventory, settings)))
        self.assertEqual(results[-1][:2], ("device SSH", "device host key does not match the controller record"))
        self.assertIn("MAC/address-churn", results[-1][2])
        key_tool.assert_called_once_with("ssh-keyscan", "-t", "rsa", "-T", "5", DEVICE_IP)
        self.assertEqual(ssh.call_count, 2)
        self.assertFalse(known_hosts.exists())

    def test_first_verified_key_creates_known_hosts(self):
        inventory, settings, known_hosts, _, key_tool = self.device_ssh_fixture()
        key_tool.return_value = (0, SCAN_OUTPUT, "")
        results = list(doctor.check_ssh(ENV["UNIFI_NETWORK_HOST"], (inventory, settings)))
        self.assertEqual(results[-1], ("device SSH", "configured key login works", ""))
        self.assertEqual(known_hosts.read_text(), HOST_KEY_LINE)
        key_tool.assert_called_once_with("ssh-keyscan", "-t", "rsa", "-T", "5", DEVICE_IP)

    def test_unavailable_or_invalid_scan_fails_without_adding_key(self):
        inventory, settings, known_hosts, ssh, key_tool = self.device_ssh_fixture()
        config, console, _ = ssh.side_effect
        for scan, detail in (
            ((255, "", "connection timed out"), "could not scan the device RSA host key"),
            ((0, f"{DEVICE_IP} ssh-rsa !\n", ""), "could not fingerprint the device RSA host key"),
        ):
            with self.subTest(scan=scan):
                ssh.reset_mock(side_effect=True)
                ssh.side_effect = [config, console]
                key_tool.return_value = scan
                results = list(doctor.check_ssh(ENV["UNIFI_NETWORK_HOST"], (inventory, settings)))
                self.assertEqual(results[-1][:2], ("device SSH", detail))
                self.assertTrue(results[-1][2])
                self.assertFalse(known_hosts.exists())

    def test_verified_key_save_error_stops_before_device_ssh(self):
        inventory, settings, known_hosts, ssh, key_tool = self.device_ssh_fixture()
        known_hosts.mkdir(parents=True)
        key_tool.side_effect = [(1, "", ""), (0, SCAN_OUTPUT, "")]
        results = list(doctor.check_ssh(ENV["UNIFI_NETWORK_HOST"], (inventory, settings)))
        self.assertEqual(results[-1][:2], ("device SSH", "could not save the verified device host key"))
        self.assertTrue(results[-1][2])
        self.assertEqual(ssh.call_count, 2)

    def test_no_online_device_with_fingerprint_skips_device_ssh(self):
        inventory, settings, known_hosts, ssh, key_tool = self.device_ssh_fixture()
        results = list(doctor.check_ssh(ENV["UNIFI_NETWORK_HOST"], (inventory[1::2], settings)))
        self.assertEqual(results[-1][0], "device SSH")
        self.assertIn("fingerprint", results[-1][1])
        self.assertIsNone(results[-1][2])
        self.assertEqual(ssh.call_count, 2)
        key_tool.assert_not_called()
        self.assertFalse(known_hosts.exists())

    def test_invalid_registration_skips_probes(self):
        with tempfile.TemporaryDirectory() as directory:
            argv = ["doctor.py", "--project", directory, "--agent", "claude-code"]
            with patch.object(sys, "argv", argv), patch.object(doctor.shutil, "which", return_value=None):
                for server in ({}, dict(SERVER, command="/fixture/not-uvx"), dict(SERVER, args=["unifi-network-mcp==1.2.3"] * 2)):
                    output = StringIO()
                    Path(directory, ".mcp.json").write_text(json.dumps({"mcpServers": {"unifi": server}}))
                    with self.subTest(server=server), redirect_stdout(output):
                        self.assertEqual(doctor.main(), 1)
                    report = json.loads(output.getvalue())
                    self.assertEqual((report["schema_version"], report["ok"]), (1, False))
                    status = {check["name"]: check["status"] for check in report["checks"]}
                    self.assertEqual(len(status), len(doctor.CHECKS))
                    for name, expected in (("uvx", "fail"), ("MCP registration", "fail"),
                                           ("local login", "skip"), ("device SSH", "skip")):
                        self.assertEqual(status[name], expected)
                    self.assertTrue(all(set(c) == {"name", "status", "detail", "fix"} for c in report["checks"]))


if __name__ == "__main__":
    unittest.main()
