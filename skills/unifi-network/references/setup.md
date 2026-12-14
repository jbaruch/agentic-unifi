# Set up UniFi Network access

Do this once from the machine that runs your agent. It needs network access to your UniFi console and any devices you plan to reach over SSH.

## Install uv

Follow the [uv installation instructions](https://docs.astral.sh/uv/getting-started/installation/) for your OS. Make sure the agent can find `uvx` on its PATH. If it cannot, use the absolute path to `uvx` in the `command` field below. The pinned MCP server requires Python 3.13 or later, which uv can install.

## Prepare credentials

1. Open your console locally and use its Admins screen to add a dedicated local-only admin, such as `mcp-admin`. Set a local username and password without UI.com SSO or MFA. Grant Network write permissions. Backups can require Full Admin. The minimum role for all writes is unverified. [UniFi admin setup](https://help.ui.com/hc/en-us/articles/28692158912279-Adding-Admins-in-UniFi)
2. To create the optional API key, open **Settings → Control Plane → Integrations → Create New API Key**. Some builds show **Integrations** directly in Network. If the menu entry is missing, open `https://<console>/network/default/integrations` on your local console. Replace `<console>` with your console host. The key adds DPI and some firewall operations. Keep the local admin configured for session-based writes and historical reads. [UniFi API key setup](https://help.ui.com/hc/en-us/articles/45659771676695-Automate-Hotspot-Guest-Management)
3. Create a file for the password and, if you made a key, a separate file for the key. Store them outside the project. Set each file to mode `600` with `chmod 600` before entering its secret. Put only the secret value in each file. Use the absolute file paths in the agent config.

## Register the MCP server

ACR installs the skill. Register `unifi-network-mcp==0.58.0` in your agent’s config by hand. Replace the example host, username, and file paths. Merge the `unifi` entry into any existing config. Omit `UNIFI_NETWORK_API_KEY_FILE` if you skipped the key.

### Claude Code and Cursor

Use this JSON in the project’s `.mcp.json` for Claude Code or `.cursor/mcp.json` for Cursor. Approve the project server if Claude Code prompts. [Claude Code MCP](https://code.claude.com/docs/en/mcp) · [Cursor MCP](https://cursor.com/guides/coding-agent-mcp)

```json
{
  "mcpServers": {
    "unifi": {
      "command": "uvx",
      "args": ["unifi-network-mcp==0.58.0"],
      "env": {
        "UNIFI_NETWORK_HOST": "unifi.example.lan",
        "UNIFI_NETWORK_USERNAME": "mcp-admin",
        "UNIFI_NETWORK_PASSWORD_FILE": "/absolute/path/unifi-password",
        "UNIFI_NETWORK_API_KEY_FILE": "/absolute/path/unifi-api-key"
      }
    }
  }
}
```

### Codex

Add these tables to `~/.codex/config.toml`. [Codex MCP](https://developers.openai.com/codex/mcp)

```toml
[mcp_servers.unifi]
command = "uvx"
args = ["unifi-network-mcp==0.58.0"]

[mcp_servers.unifi.env]
UNIFI_NETWORK_HOST = "unifi.example.lan"
UNIFI_NETWORK_USERNAME = "mcp-admin"
UNIFI_NETWORK_PASSWORD_FILE = "/absolute/path/unifi-password"
UNIFI_NETWORK_API_KEY_FILE = "/absolute/path/unifi-api-key"
```

### TLS

TLS certificate verification is off by default. In the server’s `env`, set `UNIFI_NETWORK_VERIFY_SSL` to the string `"true"` if your console presents a trusted certificate. To pin the console certificate, set `UNIFI_NETWORK_SSL_FINGERPRINT` to its verified SHA-256 fingerprint. [MCP package configuration](https://pypi.org/project/unifi-network-mcp/0.58.0/)

## Set up SSH

1. On the console, open **Settings → Control Plane → Console → SSH**. Enable SSH and set the console SSH password. [UniFi SSH setup](https://help.ui.com/hc/en-us/articles/204909374-Connecting-to-UniFi-with-Debug-Tools-SSH)
2. From your terminal, connect as `root` with `ssh root@unifi.example.lan`. Substitute your console host and type the SSH password at the prompt. Create `/root/.ssh` if needed and append your public key as its own line in `/root/.ssh/authorized_keys`. Keep the directory at mode `700` and the file at mode `600`. Keep the password out of agent context.
3. For switches and APs, add your public key under **Network → Settings → System → Advanced → Device Authentication → SSH Keys**. On newer builds, look under **Devices → Device Updates and Settings → Device SSH Settings**. Use the provisioned device SSH username when you connect. [UniFi device SSH keys](https://help.ui.com/hc/en-us/articles/235247068-Adding-SSH-Keys-to-UniFi-Devices)
4. Add this alias to `~/.ssh/config`. Replace the host and point `IdentityFile` to the matching private key on your machine.

```sshconfig
Host unifi
    HostName unifi.example.lan
    User root
    IdentityFile ~/.ssh/id_ed25519
```

## Smoke test

1. In a fresh agent session, ask the agent to call `unifi_list_devices` and check that it returns your inventory. On HTTP 403, see [controller REST in the field notes](field-notes.md#controller-rest).
2. Run `ssh -o BatchMode=yes unifi true`. Expect exit status 0. Check key login to each switch or AP you want the agent to reach.

## Troubleshoot console SSH

1. Confirm **Settings → Control Plane → Console → SSH** is on. Console SSH is separate from Network device SSH. On refusal or timeout, check the alias host, local route, and TCP port 22 reachability. Verify a changed host fingerprint through a trusted channel before updating `known_hosts`.
2. Test the console password once interactively with `ssh -o PubkeyAuthentication=no -o PreferredAuthentications=password,keyboard-interactive unifi`. Enter it locally and exit after login. Check the alias uses `root` and the console SSH password if authentication fails.
3. Run `ssh -vv -o BatchMode=yes unifi true`. Check the offered identity and whether the console accepts its key type. If the key is refused, use the password session to check root ownership and modes `700` for `/root/.ssh` and `600` for `/root/.ssh/authorized_keys`. Firmware upgrades can erase the key. Re-add the public key if missing and repeat the batch test.

## Warnings

- Root SSH changes can break connectivity or brick hardware.
- Provisioning can overwrite manual device changes.
- Local modifications may affect support or warranty.
