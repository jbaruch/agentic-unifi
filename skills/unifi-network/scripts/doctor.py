#!/usr/bin/env python3
"""Check configured UniFi access without changing setup. Exit 0/1/2 for pass/fail/usage."""
import argparse
import ast
import http.client
import ipaddress
import json
import re
import shutil
import socket
import ssl
import stat
import subprocess
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from urllib.parse import quote

try:
    import tomllib
except ImportError:
    tomllib = None

CONFIG = {"claude-code": ".mcp.json", "cursor": ".cursor/mcp.json", "codex": "~/.codex/config.toml"}
CHECKS = ("uvx", "MCP registration", "Claude approval", "password file", "API key file",
          "console HTTPS", "local login", "Network access", "Network write", "console SSH", "device SSH")
ADMIN = "In People, set the local admin's Network role to Full Admin."
DEVICE_SSH = ("Open Network → Settings → System → Advanced → Device Authentication "
              "(or Devices → Device Updates and Settings → Device SSH Settings).")
INVALID = "AUTHENTICATION_FAILED_INVALID_CREDENTIALS"
REENTER = ("Confirm the exact case-sensitive username in People and match UNIFI_NETWORK_USERNAME. "
           'Run in-pane.sh secret "<absolute password file>" "UniFi local admin password".')
SSH = ("ssh", "-oBatchMode=yes", "-oConnectTimeout=5", "-oStrictHostKeyChecking=yes",
       "-oUpdateHostKeys=no", "-oCheckHostIP=no", "-oControlPath=none", "-oClearAllForwardings=yes",
       "-oPermitLocalCommand=no", "-oForwardAgent=no", "-oForwardX11=no", "-T")


def mapping(value):
    return value if isinstance(value, dict) else {}

def rows(value):
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def parse_server(agent, source, *, parser=tomllib):
    if agent != "codex":
        return mapping(mapping(mapping(json.loads(source)).get("mcpServers")).get("unifi"))
    if parser is not None:
        return mapping(mapping(parser.loads(source).get("mcp_servers")).get("unifi"))
    # The guided setup uses simple TOML strings and a quoted string array.
    server = {}
    sections = re.split(r"(?m)^\s*\[([\w.-]+)\]\s*(?:#[^\n]*)?$", source)
    for table, body in zip(sections[1::2], sections[2::2]):
        if table in ("mcp_servers.unifi", "mcp_servers.unifi.env"):
            target = server.setdefault("env", {}) if table.endswith(".env") else server
            for key, literal in re.findall(r"""(?m)^\s*(\w+)\s*=\s*("(?:[^"\\\n]|\\.)*"|'[^'\n]*'|\[[^\]]*\])""", body):
                target[key] = ast.literal_eval(literal)
    return server


def secret_status(path):
    if path is None:
        return "path is missing"
    try:
        entry, parent = path.stat(), path.resolve().parent.stat()
    except (OSError, RuntimeError, ValueError):
        return "file is missing or inaccessible"
    modes = f"file {stat.S_IMODE(entry.st_mode):03o}, parent {stat.S_IMODE(parent.st_mode):03o}"
    if not stat.S_ISREG(entry.st_mode) or not entry.st_size:
        return f"expected a non-empty regular file ({modes})"
    return modes if modes == "file 600, parent 700" else f"wrong permissions ({modes})"


def login_result(status, body):
    error = mapping(body.get("error"))
    if status == 200:
        return "accepted", ""
    if status == 0:
        detail = "certificate verification failed" if body.get("tls_error") else "HTTPS request failed"
        return detail, "Check the console HTTPS certificate and UNIFI_NETWORK_VERIFY_SSL."
    if status in (400, 401, 403) and INVALID in (body.get("code"), body.get("message"), body.get("error"), error.get("code")):
        return "wrong username or password", REENTER
    if status == 429:
        return "HTTP 429 (rate-limited)", "Wait for the console's login cooldown before rerunning."
    # Never echo arbitrary server text: it can contain credentials or device addresses.
    message = http.client.responses.get(status, "unrecognized response")
    server_message = body.get("message")
    if server_message in ("Unauthorized", "Forbidden", "Invalid request", "Service unavailable"):
        message = server_message
    return f"HTTP {status} ({message})", "Check the login error in the local console before rerunning."


def request(conn, path, cookies, login=None):
    headers = {"Cookie": "; ".join(f"{key}={item.coded_value}" for key, item in cookies.items())}
    if login is not None:
        headers["Content-Type"] = "application/json"
    try:
        conn.request("POST" if login is not None else "GET", path,
                     None if login is None else json.dumps(login), headers)
        with conn.getresponse() as response:
            for key, value in response.getheaders():
                if key.lower() == "set-cookie":
                    cookies.load(value)
            try:
                return response.status, mapping(json.loads(response.read()))
            except ValueError:
                return response.status, {}
    except ssl.SSLCertVerificationError:
        return 0, {"tls_error": True}
    except (OSError, ValueError, http.client.HTTPException, CookieError):
        return 0, {}


def ssh_result(stderr, *, device=False):
    lower = stderr.lower()
    if lower == "ssh unavailable":
        return "ssh executable unavailable", "Install OpenSSH and ensure ssh is on PATH."
    if "remote host identification has changed" in lower:
        return "host key changed", "Verify the fingerprint, then run ssh-keygen -R <host>."
    if "host key verification failed" in lower:
        return "host key is untrusted", "Verify the fingerprint and approve the host key in an interactive SSH session."
    if "could not resolve hostname" in lower and not device:
        return "alias missing or unresolved", "Add or correct the Host block in ~/.ssh/config."
    if "permission denied (publickey" in lower:
        return ("public key not accepted", DEVICE_SSH + " Verify the provisioned username and key." if device else
                "Run in-pane.sh run -- ssh-copy-id -i <pubkey> <alias>.")
    if "connection refused" in lower or "timed out" in lower:
        return ("SSH appears disabled or unreachable", DEVICE_SSH if device else
                "Open Settings → Control Plane → Console → SSH and enable SSH.")
    return "SSH probe failed", DEVICE_SSH if device else "Check the Host block and console SSH in guided setup."


def ssh(*args):
    try:
        result = subprocess.run([*SSH, *args], capture_output=True, text=True,
                                errors="replace", timeout=9, check=False)
        return result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return 1, "", "connection timed out"
    except OSError:
        return 1, "", "ssh unavailable"


def key_material(key):
    parts = key.split()
    if len(parts) >= 2 and parts[0].startswith(("ssh-", "ecdsa-", "sk-")):
        return parts[1]
    return parts[0] if parts else ""


def public_key(identity):
    try:
        return key_material(Path(identity + ".pub").expanduser().read_text())
    except (OSError, RuntimeError, ValueError):
        return ""


def check_ssh(alias, network):
    code, config, stderr = ssh("-G", "-v", "--", alias)
    options = [line.partition(" ") for line in config.splitlines()]
    host = next((value for key, _, value in options if key == "hostname"), alias)
    if code or (host == alias and f"Applying options for {alias}\n" not in stderr):
        yield "console SSH", *ssh_result(stderr if code else "could not resolve hostname")
    else:
        code, _, stderr = ssh("--", alias, "true")
        yield "console SSH", *(ssh_result(stderr) if code else ("key login works", ""))
    if network is None:
        return
    inventory, settings = network
    keys = settings.get("x_ssh_keys", [])
    username = settings.get("x_ssh_username")
    material = {key_material(str(mapping(key).get("key", key))) for key in keys if key} if isinstance(keys, list) else set()
    material.discard("")
    identities = (value for key, _, value in options if key == "identityfile" and value != "none")
    identity = next((value for value in identities if public_key(value) in material), None)
    if settings.get("x_ssh_enabled") is not True or not isinstance(username, str) or not re.fullmatch(r"[\w.-]+", username):
        yield "device SSH", "SSH disabled or username unavailable", DEVICE_SSH + " Enable SSH and set its username."
    elif identity is None:
        yield "device SSH", "no alias IdentityFile public key is installed", DEVICE_SSH + " Add the alias's IdentityFile .pub."
    else:
        for device in sorted(inventory, key=lambda item: item.get("type") != "usw"):
            if device.get("state") != 1:
                continue
            try:
                address = ipaddress.ip_address(str(device.get("ip")))
            except ValueError:
                continue
            code, _, stderr = ssh("-F", "/dev/null", "-oIdentitiesOnly=yes", "-i", identity,
                                  "-l", username, "--", str(address), "true")
            yield "device SSH", *(ssh_result(stderr, device=True) if code else ("configured key login works", ""))
            return
        yield "device SSH", "matching key configured; no online device with an address", None


def https_checks(host, env, password):
    try:
        with socket.create_connection((host, 443), timeout=4):
            pass
    except (OSError, UnicodeError):
        yield "console HTTPS", "TCP 443 unreachable", "Check UNIFI_NETWORK_HOST and the local route to the console."
        return
    yield "console HTTPS", "TCP 443 reachable", ""
    try:
        login = {"username": env["UNIFI_NETWORK_USERNAME"], "password": password.read_text().rstrip("\r\n")}
    except (OSError, ValueError):
        yield "local login", "password file unreadable", REENTER
        return
    context = ssl.create_default_context()
    if str(env.get("UNIFI_NETWORK_VERIFY_SSL", "")).lower() not in ("true", "1", "yes", "on"):
        context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
    connection = http.client.HTTPSConnection(host, timeout=5, context=context)
    cookies = SimpleCookie()
    try:
        status, body = request(connection, "/api/auth/login", cookies, login)
        yield "local login", *login_result(status, body)
        if status == 200:
            return (yield from network_checks(connection, cookies, str(env.get("UNIFI_NETWORK_SITE", "default"))))
    finally:
        connection.close()


def network_checks(connection, cookies, site):
    base = "/proxy/network/api"
    scope = f"{base}/s/{quote(site, safe='')}"
    status, profile = request(connection, f"{base}/self", cookies)
    if status in (404, 405):
        status, profile = request(connection, f"{scope}/self", cookies)
    if status in (404, 405):
        status, _ = request(connection, f"{scope}/stat/sysinfo", cookies)
    code, devices = request(connection, f"{scope}/stat/device", cookies)
    inventory = rows(devices.get("data"))
    if (status != 200 or code != 200 or not isinstance(devices.get("data"), list)
            or any(mapping(item.get("meta")).get("rc", "ok") != "ok" for item in (profile, devices))):
        yield "Network access", f"read failed (profile {status or 'unreachable'}, inventory {code or 'unreachable'})", ADMIN
        return
    yield "Network access", f"{len(inventory)} devices", ""
    fields = [profile, *rows(profile.get("data"))]
    if any(p.get("can_write") is True or p.get("is_super") is True or p.get("site_role") == "admin" for p in fields):
        yield "Network write", "profile reports write access", ""
    elif any(p.get("can_write") is False or p.get("read_only") is True or p.get("site_role") == "readonly" for p in fields):
        yield "Network write", "admin is read-only", ADMIN
    else:
        yield "Network write", "profile does not report write access", None
    status, response = request(connection, f"{scope}/rest/setting/mgmt", cookies)
    if status in (404, 405):
        status, response = request(connection, f"{scope}/rest/setting", cookies)
    for item in rows(response.get("data")) if status == 200 else []:
        if item.get("key") == "mgmt" or "x_ssh_enabled" in item:
            return inventory, item
    yield "device SSH", "management settings unavailable", DEVICE_SSH + " Verify admin access and device settings."


def read_config(project, agent):
    if agent is None:
        agent = next((name for name, path in CONFIG.items()
                      if (project / Path(path).expanduser()).is_file()), "claude-code")
    try:
        return agent, parse_server(agent, (project / Path(CONFIG[agent]).expanduser()).read_text())
    except (OSError, SyntaxError, ValueError):
        return agent, {}


def project_approval(project):
    try:
        settings = mapping(json.loads((project / ".claude/settings.local.json").read_text()))
        return settings.get("enableAllProjectMcpServers") is True
    except (OSError, ValueError):
        return False


def checks(project, agent, alias):
    agent, server = read_config(project, agent)
    command = server.get("command", "uvx")
    executable = isinstance(command, str) and (command == "uvx" or Path(command).is_absolute()) and shutil.which(command)
    yield "uvx", *(("executable available", "") if executable else
                   ("executable unavailable", "Install uv, then set command to uvx or its absolute executable path."))
    env = mapping(server.get("env"))
    host, username = (env.get("UNIFI_NETWORK_" + key) for key in ("HOST", "USERNAME"))
    args = server.get("args")
    pinned = isinstance(args, list) and any(re.fullmatch(r"unifi-network-mcp==[0-9]+(?:[._!+-]?[a-zA-Z0-9]+)*", str(arg)) for arg in args)
    if not (pinned and server.get("command") and isinstance(host, str) and isinstance(username, str)
            and username and re.fullmatch(r"[a-zA-Z0-9_.-]+|[a-fA-F0-9:]+:[a-fA-F0-9:]+", host)):
        yield "MCP registration", "unifi entry missing or invalid", f"Add or correct the pinned unifi entry in {CONFIG[agent]} using guided setup."
        return
    yield "MCP registration", "unifi registered with a package pin", ""
    if agent != "claude-code":
        yield "Claude approval", "only applies to Claude Code", None
    elif project_approval(project):
        yield "Claude approval", "project servers enabled", ""
    else:
        yield "Claude approval", "enableAllProjectMcpServers unset or false", (
            "Approve unifi at session start or set enableAllProjectMcpServers to true in .claude/settings.local.json.")

    password = None
    for label, key in (("password file", "PASSWORD_FILE"), ("API key file", "API_KEY_FILE")):
        variable = "UNIFI_NETWORK_" + key
        if key == "API_KEY_FILE" and variable not in env:
            yield label, "optional file not configured", None
            continue
        try:
            path = project / Path(env[variable]).expanduser() if env.get(variable) else None
        except (RuntimeError, TypeError):
            path = None
        detail = secret_status(path)
        fix = "" if detail == "file 600, parent 700" else (
            f'Use chmod 700 "<secret directory>" and chmod 600 "<secret file>". If missing or empty, '
            f'run in-pane.sh secret "<absolute secret file>" "UniFi {label}" and set {variable} to that path.')
        yield label, detail, fix
        if key == "PASSWORD_FILE" and not fix:
            password = path
    network = (yield from https_checks(host, env, password)) if password is not None else None
    yield from check_ssh(alias, network)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--agent", choices=CONFIG)
    parser.add_argument("--ssh-alias", default="unifi")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", args.ssh_alias):
        parser.error("--ssh-alias must be an SSH Host name")
    results = {name: (detail, fix) for name, detail, fix in checks(args.project, args.agent, args.ssh_alias)}
    failed = False
    for name in CHECKS:
        detail, fix = results.get(name, ("prerequisite failed", None))
        status = "SKIP" if fix is None else "FAIL" if fix else "PASS"
        print(f"{status} {name}: {detail}")
        if fix:
            print(f"  fix: {fix}")
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
