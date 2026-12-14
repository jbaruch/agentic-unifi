#!/usr/bin/env python3
"""Check configured UniFi access without changing setup.

Prints one JSON object on stdout:
  {"schema_version": 1, "ok": bool,
   "checks": [{"name": str, "status": "pass"|"fail"|"skip", "detail": str, "fix": str}]}
"fix" is empty unless status is "fail". "ok" is true when no check failed.
Exit 0 when ok, 1 when a check failed, 2 on invalid usage (message on stderr).
"""
import argparse
import base64
import hashlib
import http.client
import ipaddress
import json
import os
import re
import shutil
import socket
import ssl
import stat
import subprocess
import tomllib
from http.cookiejar import CookieJar
from pathlib import Path
from pwd import getpwuid
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import (
    HTTPCookieProcessor,
    HTTPErrorProcessor,
    HTTPSHandler,
    ProxyHandler,
    Request,
    build_opener,
)

CONFIG = {"claude-code": ".mcp.json", "cursor": ".cursor/mcp.json", "codex": "~/.codex/config.toml"}
CHECKS = ("uvx", "MCP registration", "Claude approval", "erase tools", "password file", "API key file",
          "console HTTPS", "local login", "Network access", "Network write", "console SSH", "device SSH")
TRUTHY = ("true", "1", "yes", "on")
ERASE_CATEGORIES = ("CLIENTS", "SYSTEM")
ADMIN = "In People, set the local admin's Network role to Full Admin."
SSH_ALIAS = "unifi"
HOST_FIX = "Add or correct the Host unifi block in ~/.ssh/config with HostName matching UNIFI_NETWORK_HOST and User root."
DEVICE_SSH = ("Open Network → Settings → System → Advanced → Device Authentication "
              "(or Devices → Device Updates and Settings → Device SSH Settings).")
PIN_FIX = ("Pin the console certificate: follow the TLS pin step in guided setup, show the SHA-256 fingerprint "
           "to the user once, and set UNIFI_NETWORK_SSL_FINGERPRINT in the MCP env.")
INVALID = "AUTHENTICATION_FAILED_INVALID_CREDENTIALS"
REENTER = ("Confirm the exact case-sensitive username in People and match UNIFI_NETWORK_USERNAME. "
           'Run in-pane.sh secret "<absolute password file>" "UniFi local admin password".')
SSH = ("ssh", "-oBatchMode=yes", "-oConnectTimeout=5",
       "-oUpdateHostKeys=no", "-oControlPath=none", "-oClearAllForwardings=yes",
       "-oPermitLocalCommand=no", "-oForwardAgent=no", "-T")

def mapping(value):
    return value if isinstance(value, dict) else {}

def rows(value):
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []

def parse_server(agent, source):
    config, key = (tomllib.loads(source), "mcp_servers") if agent == "codex" else (json.loads(source), "mcpServers")
    return mapping(mapping(mapping(config).get(key)).get("unifi"))

def erase_gate_open(env, category):
    """Mirror unifi-core's gate: a non-empty category variable wins over the server one."""
    value = str(env.get(f"UNIFI_POLICY_NETWORK_{category}_DESTRUCTIVE") or "").strip()
    if not value:
        value = str(env.get("UNIFI_POLICY_NETWORK_DESTRUCTIVE") or "").strip()
    return value.lower() in TRUTHY


def secret_status(path):
    if path is None:
        return "path is missing"
    try:
        entry, parent = path.stat(), path.parent.stat()
    except OSError:
        return "file is missing or inaccessible"
    modes = f"file {stat.S_IMODE(entry.st_mode):03o}, parent {stat.S_IMODE(parent.st_mode):03o}"
    if not stat.S_ISREG(entry.st_mode) or not entry.st_size:
        return f"expected a non-empty regular file ({modes})"
    return modes if modes == "file 600, parent 700" else f"wrong permissions ({modes})"

def login_result(status, body):
    if status == 200:
        return "accepted", ""
    if status == 0:
        reason = body.get("tls_error")
        if isinstance(reason, FingerprintMismatch):
            return "certificate fingerprint mismatch", "Verify the console certificate and correct UNIFI_NETWORK_SSL_FINGERPRINT."
        return ("certificate verification failed" if isinstance(reason, ssl.SSLCertVerificationError) else "HTTPS request failed",
                "Check the console HTTPS certificate, UNIFI_NETWORK_VERIFY_SSL and UNIFI_NETWORK_SSL_FINGERPRINT.")
    error = body.get("error")
    if status in (400, 401, 403) and INVALID in (body.get("code"), body.get("message"), error, mapping(error).get("code")):
        return "wrong username or password", REENTER
    if status == 429:
        return "HTTP 429 (rate-limited)", "Wait for the console's login cooldown before rerunning."
    message = http.client.responses.get(status, "unrecognized response")
    return f"HTTP {status} ({message})", "Check the login error in the local console before rerunning."

class FingerprintMismatch(ssl.SSLError):
    """The peer DER certificate does not match the configured pin."""

def session(context, fingerprint):
    class Connection(http.client.HTTPSConnection):
        def connect(self):
            super().connect()
            certificate = self.sock.getpeercert(binary_form=True) if isinstance(self.sock, ssl.SSLSocket) else None
            if not certificate or hashlib.sha256(certificate).hexdigest() != fingerprint:
                self.close()
                raise FingerprintMismatch

    class HTTPS(HTTPSHandler):
        def https_open(self, req):
            return self.do_open(Connection if fingerprint is not None else http.client.HTTPSConnection, req, context=context)

    class ReturnStatus(HTTPErrorProcessor):
        def http_response(self, request, response):
            return response  # Report errors and redirects without following them.
        https_response = http_response

    return build_opener(ProxyHandler({}), HTTPS(context=context), ReturnStatus(), HTTPCookieProcessor(CookieJar()))

def request(opener, url, login=None):
    req = Request(url) if login is None else Request(
        url, json.dumps(login).encode(), {"Content-Type": "application/json"})
    try:
        with opener.open(req, timeout=5) as response:
            try:
                body = json.load(response)
            except (json.JSONDecodeError, UnicodeError):
                body = {}
            return response.code, mapping(body)
    except (OSError, http.client.HTTPException, UnicodeError) as error:
        return 0, {"tls_error": error.reason if isinstance(error, URLError) else error}

def ssh_result(stderr, *, device=False):
    lower = stderr.lower()
    if lower == "ssh unavailable":
        return "ssh executable unavailable", "Install OpenSSH and ensure ssh is on PATH."
    if "remote host identification has changed" in lower:
        return "host key changed", ("Often address churn: confirm the device's self-reported MAC matches the controller record, then run ssh-keygen -R <host>."
                                    if device else "Verify the new console fingerprint through a trusted channel (local console), then run ssh-keygen -R <host>.")
    if "host key verification failed" in lower:
        return "host key is untrusted", "Verify the fingerprint and approve the host key in an interactive SSH session."
    if "could not resolve hostname" in lower and not device:
        return "alias missing or unresolved", "Add or correct the Host block in ~/.ssh/config."
    if "permission denied (publickey" in lower:
        fix = DEVICE_SSH + " Verify the provisioned username and key." if device else "Run in-pane.sh run -- ssh-copy-id -i <pubkey> <alias>."
        return "public key not accepted", fix
    if "connection refused" in lower or "timed out" in lower:
        return ("SSH appears disabled or unreachable", DEVICE_SSH if device else
                "Open Settings → Control Plane → Console → SSH and enable SSH.")
    return "SSH probe failed", DEVICE_SSH if device else "Check the Host block and console SSH in guided setup."

def ssh_tool(*args):
    try:
        result = subprocess.run(args, check=False, capture_output=True, errors="replace", timeout=9)
    except (subprocess.TimeoutExpired, OSError) as error:
        return 255, "", "connection timed out" if isinstance(error, subprocess.TimeoutExpired) else "ssh unavailable"
    return result.returncode, result.stdout, result.stderr

def ssh(*args):
    return ssh_tool(*SSH, *args)

def key_material(key):
    parts = key.split() if isinstance(key, str) else []
    if len(parts) >= 2 and parts[0].startswith(("ssh-", "ecdsa-", "sk-")):
        return parts[1]
    return parts[0] if parts else ""

def public_key(identity):
    try:
        return key_material(Path(identity + ".pub").expanduser().read_text())
    except (OSError, RuntimeError, UnicodeError):
        return ""

def trust_device_key(ip, fingerprint, known_hosts):
    code, output, _ = ssh_tool("ssh-keyscan", "-t", "rsa", "-T", "5", ip)
    lines = [line.split() for line in output.splitlines() if line and not line.startswith("#")]
    fields = lines[0] if len(lines) == 1 else []
    if code or len(fields) != 3 or fields[:2] != [ip, "ssh-rsa"]:
        return "could not scan the device RSA host key", DEVICE_SSH + " Check device SSH reachability."
    try:
        blob = base64.b64decode(fields[2], validate=True)
    except ValueError:
        return "could not fingerprint the device RSA host key", "Check the OpenSSH key scan."
    # Controllers record the RSA key as MD5 colon hex or as OpenSSH-style SHA256:<base64>.
    md5 = hashlib.md5(blob).digest().hex(":")
    sha256 = "SHA256:" + base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")
    # SHA256 base64 is case-sensitive; only the MD5 hex is compared case-insensitively.
    if fingerprint != sha256 and fingerprint.lower() != md5:
        return ("device host key does not match the controller record",
                "Verify before trusting. Use the field-notes MAC/address-churn check.")
    try:
        known_hosts.parent.mkdir(mode=0o700, exist_ok=True)
        with os.fdopen(os.open(known_hosts, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600), "a+b") as keys:
            keys.seek(max(0, keys.tell() - 1))
            prefix = b"\n" if keys.read(1) not in (b"", b"\n") else b""
            keys.write(prefix + (" ".join(fields) + "\n").encode("ascii"))
    except OSError:
        return "could not save the verified device host key", "Check access to ~/.ssh/known_hosts."
    return "", ""

def check_ssh(host, network):
    code, config, stderr = ssh("-G", "--", SSH_ALIAS)
    options = config.splitlines()
    if code or f"hostname {host}" not in options or "user root" not in options:
        yield "console SSH", *(ssh_result(stderr) if code else
                               ("alias does not resolve to the configured console as root", HOST_FIX))
        return
    code, _, stderr = ssh("-oStrictHostKeyChecking=yes", "--", SSH_ALIAS, "true")
    yield "console SSH", *(ssh_result(stderr) if code else ("key login works", ""))
    if network is None:
        return
    inventory, settings = network
    device = next((item for item in sorted(inventory, key=lambda item: item.get("type") != "usw")
                   if item.get("ip") and item.get("state") == 1 and item.get("type") not in ("udm", "ugw", "uxg")
                   and isinstance(item.get("x_ssh_hostkey_fingerprint"), str)
                   and item["x_ssh_hostkey_fingerprint"]), None)
    if device is None:
        yield "device SSH", "no online device with an address and a controller-recorded host key fingerprint", None
        return
    username = settings.get("x_ssh_username")
    if settings.get("x_ssh_enabled") is not True or not isinstance(username, str) or not re.fullmatch(r"[\w.-]+", username):
        yield "device SSH", "SSH disabled or username unavailable", DEVICE_SSH + " Enable SSH and set its username."
        return
    material = {key_material(k.get("key", "")) for k in rows(settings.get("x_ssh_keys"))} - {""}
    identities = (line.removeprefix("identityfile ") for line in options if line.startswith("identityfile "))
    identity = next((value for value in identities if public_key(value) in material), None)
    if identity is None:
        yield "device SSH", "no alias IdentityFile public key is installed", DEVICE_SSH + " Add the alias's IdentityFile .pub."
        return
    ip = str(device["ip"])
    try:
        ipaddress.ip_address(ip if "%" not in ip else "")
    except ValueError:
        yield "device SSH", "device address is invalid", "Verify the device address in the controller inventory."
        return
    try:
        known_hosts = Path(getpwuid(os.getuid()).pw_dir, ".ssh", "known_hosts")
        code = ssh_tool("ssh-keygen", "-F", ip)[0] if known_hosts.exists() else 1
    except (KeyError, OSError):
        code = 255
    # Old Dropbear builds sign only with ssh-rsa; allow it on every probe, not just the first.
    host_key_options = ("-oHostKeyAlgorithms=+ssh-rsa",)
    if code == 1:
        detail, fix = trust_device_key(ip, device["x_ssh_hostkey_fingerprint"], known_hosts)
        if fix:
            yield "device SSH", detail, fix
            return
        host_key_options += ("-oUserKnownHostsFile=~/.ssh/known_hosts", "-oGlobalKnownHostsFile=none")
    elif code:
        yield "device SSH", "could not look up the device host key", "Check OpenSSH and access to ~/.ssh/known_hosts."
        return
    code, _, stderr = ssh("-F", "/dev/null", "-oStrictHostKeyChecking=yes", *host_key_options, "-oIdentitiesOnly=yes",
                          "-i", identity, "-l", username, "--", ip, "true")
    yield "device SSH", *(ssh_result(stderr, device=True) if code else ("configured key login works", ""))

def https_checks(host, env, password):
    try:
        with socket.create_connection((host, 443), timeout=4):
            pass
    except (OSError, UnicodeError):
        yield "console HTTPS", "TCP 443 unreachable", "Check UNIFI_NETWORK_HOST and the local route to the console."
        return
    yield "console HTTPS", "TCP 443 reachable", ""
    verified = str(env.get("UNIFI_NETWORK_VERIFY_SSL", "")).lower() in ("true", "1", "yes", "on")
    # Match unifi-core's parse_fingerprint normalization.
    raw = env.get("UNIFI_NETWORK_SSL_FINGERPRINT")
    fingerprint = "" if raw is None else str(raw).strip()
    pin = re.sub(r"[\s:]", "", fingerprint.split("=", 1)[-1]).lower() if fingerprint else None
    if pin is not None and not re.fullmatch(r"[0-9a-f]{64}", pin):
        yield "local login", "UNIFI_NETWORK_SSL_FINGERPRINT is not a SHA-256 fingerprint", PIN_FIX
        return
    if pin is None and not verified:
        yield "local login", "console certificate not verified or pinned", PIN_FIX
        return
    try:
        login = {"username": env["UNIFI_NETWORK_USERNAME"], "password": password.read_text().rstrip("\r\n")}
    except (OSError, UnicodeError):
        yield "local login", "password file unreadable", REENTER
        return
    context = ssl.create_default_context()
    if pin is not None:  # Like the MCP server, a pin replaces CA and hostname checks.
        context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
    opener = session(context, pin)
    authority = f"[{host}]:443" if ":" in host else f"{host}:443"
    status, body = request(opener, f"https://{authority}/api/auth/login", login)
    yield "local login", *login_result(status, body)
    if status != 200:
        return
    site = quote(str(env.get("UNIFI_NETWORK_SITE", "default")), safe="")
    base = f"https://{authority}/proxy/network/api"
    scope = f"{base}/s/{site}"
    status, devices = request(opener, f"{scope}/stat/device")
    data = devices.get("data")
    if status != 200 or not isinstance(data, list) or mapping(devices.get("meta")).get("rc", "ok") != "ok":
        yield "Network access", f"read failed (inventory {status or 'unreachable'})", ADMIN
        return
    inventory = rows(data)
    yield "Network access", f"{len(inventory)} devices", ""
    status, profile = request(opener, f"{base}/self")
    fields = [profile, mapping(profile.get("data")), *rows(profile.get("data"))] if status == 200 else []
    if any(p.get("can_write") is True or p.get("is_super") is True or p.get("site_role") == "admin" for p in fields):
        yield "Network write", "profile reports write access", ""
    else:
        readonly = any(p.get("can_write") is False or p.get("read_only") is True or p.get("site_role") == "readonly" for p in fields)
        yield "Network write", *(("admin is read-only", ADMIN) if readonly else ("profile does not report write access", None))
    status, response = request(opener, f"{scope}/rest/setting/mgmt")
    for item in rows(response.get("data")) if status == 200 else []:
        if item.get("key") == "mgmt" or "x_ssh_enabled" in item:
            return inventory, item
    yield "device SSH", "management settings unavailable", DEVICE_SSH + " Verify admin access and device settings."

def project_approval(project, agent):
    if agent != "claude-code":
        return "only applies to Claude Code", None
    try:
        settings = mapping(json.loads((project / ".claude/settings.local.json").read_text()))
    except (OSError, json.JSONDecodeError, UnicodeError):
        settings = {}
    scoped = 'Set "enabledMcpjsonServers": ["unifi"] in .claude/settings.local.json.'
    if settings.get("enableAllProjectMcpServers") is True:
        return ("enableAllProjectMcpServers approves every server in .mcp.json",
                'In .claude/settings.local.json, remove enableAllProjectMcpServers and add "unifi" to enabledMcpjsonServers, preserving existing entries.')
    servers = settings.get("enabledMcpjsonServers")
    if isinstance(servers, list) and "unifi" in servers:
        return "unifi approved", ""
    return "unifi is not approved", scoped

def checks(project, agent):
    try:
        server = parse_server(agent, (project / Path(CONFIG[agent]).expanduser()).read_text())
    except (OSError, RuntimeError, json.JSONDecodeError, tomllib.TOMLDecodeError, UnicodeError):
        server = {}
    command = server.get("command", "uvx")
    uvx = isinstance(command, str) and Path(command).name == "uvx"
    available = uvx and shutil.which(command)
    yield "uvx", *(("executable available", "") if available else
                   ("executable unavailable", "Install uv, then set command to uvx or its absolute executable path."))
    env = mapping(server.get("env"))
    host, username = (env.get("UNIFI_NETWORK_" + key) for key in ("HOST", "USERNAME"))
    args = server.get("args")
    pins = sum(isinstance(arg, str) and bool(re.fullmatch(r"unifi-network-mcp==\S+", arg))
               for arg in args) if isinstance(args, list) else 0
    if not (uvx and "command" in server and pins == 1 and all(isinstance(v, str) and v for v in (host, username))):
        yield "MCP registration", "unifi entry missing or invalid", f"Add or correct the pinned unifi entry in {CONFIG[agent]} using guided setup."
        return
    yield "MCP registration", "unifi registered with a package pin", ""
    yield "Claude approval", *project_approval(project, agent)
    closed = [category.lower() for category in ERASE_CATEGORIES if not erase_gate_open(env, category)]
    if not closed:
        yield "erase tools", "destructive gate enabled in config", ""
    else:
        yield ("erase tools", f"destructive gate closed for {', '.join(closed)}",
               f'Set "UNIFI_POLICY_NETWORK_DESTRUCTIVE": "true" in the unifi env in {CONFIG[agent]}, remove category '
               '*_DESTRUCTIVE overrides that are not true, then restart the agent session.')
    password = None
    for label, variable in (("password file", "UNIFI_NETWORK_PASSWORD_FILE"), ("API key file", "UNIFI_NETWORK_API_KEY_FILE")):
        is_password = label == "password file"
        if not is_password and variable not in env:
            yield label, "optional file not configured", None
            continue
        try:
            path = (project / Path(env.get(variable, "")).expanduser()).resolve() if env.get(variable) else None
        except (OSError, RuntimeError, TypeError, ValueError):
            path = None
        detail = secret_status(path)
        fix = "" if detail == "file 600, parent 700" else (
            f'Use chmod 700 "<secret directory>" and chmod 600 "<secret file>". If missing or empty, '
            f'run in-pane.sh secret "<absolute secret file>" "UniFi {label}" and set {variable} to that path.')
        if is_password and path is not None and path.parent.name != host:
            detail = "password directory does not match UNIFI_NETWORK_HOST"
            fix = ("Move the password file to ~/.config/unifi-mcp/<console>/password, using "
                   "UNIFI_NETWORK_HOST for <console>, and update UNIFI_NETWORK_PASSWORD_FILE. " + fix).rstrip()
        yield label, detail, fix
        if is_password and not fix:
            password = path
    network = (yield from https_checks(host, env, password)) if password is not None else None
    yield from check_ssh(host, network)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--agent", choices=CONFIG, required=True)
    args = parser.parse_args()
    results = {name: (detail, fix) for name, detail, fix in checks(args.project, args.agent)}
    report = []
    for name in CHECKS:
        detail, fix = results.get(name, ("prerequisite failed", None))
        status = "skip" if fix is None else "fail" if fix else "pass"
        report.append({"name": name, "status": status, "detail": detail, "fix": fix or ""})
    ok = all(check["status"] != "fail" for check in report)
    print(json.dumps({"schema_version": 1, "checks": report, "ok": ok}))
    return int(not ok)


if __name__ == "__main__":
    raise SystemExit(main())
