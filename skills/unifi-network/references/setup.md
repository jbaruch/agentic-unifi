# Guide UniFi Network setup

Run this checklist on the machine hosting the agent, with network access to the console and any devices needed for the task. Reuse working access and existing config. Ask for the console hostname and local admin username if needed. Never ask the user to paste a password, key, or other secret into chat. Give the user the console clicks as each UI step comes up and perform the local steps yourself.

## Prepare local files

1. For MCP setup, check for `uvx`. If missing, install uv using the [instructions for the host OS](https://docs.astral.sh/uv/getting-started/installation/). The pinned MCP server needs Python 3.13 or newer, which uv can install. Create `~/.config/unifi-mcp` and set its mode to `700`.
2. For missing SSH access, create `~/.ssh` with mode `700` if needed. Reuse a matching dedicated key or generate one with `ssh-keygen -t ed25519 -f ~/.ssh/unifi_ed25519 -N ''`. Preserve existing keys and unrelated SSH config. Add or update the `unifi` host block in `~/.ssh/config` so the effective settings are:

   ```sshconfig
   Host unifi
       HostName <console>
       User root
       IdentityFile ~/.ssh/unifi_ed25519
       IdentitiesOnly yes
   ```

## Use the pane helper

Resolve [`scripts/in-pane.sh`](../scripts/in-pane.sh) from the directory containing the loaded `SKILL.md` and invoke it by absolute path.

- `in-pane.sh secret FILE "PROMPT"` prompts in the pane and writes a mode-`600` file on success. Pass an absolute destination and a prompt label. Keep secret values out of command arguments, chat, and tool output.
- `in-pane.sh run -- CMD [ARGS...]` runs the interactive command in the pane and returns its exit status. Tell the user what they should enter there before opening it.
- If the helper reports that no pane backend is available and exits 3, give the user its printed command to run in a local Bash terminal. Ask for completion or the exit status only. For secret capture, verify file existence and permissions without reading it. On a failed capture, report the pane error and retry with the user.

## Configure MCP access

1. For a missing local admin, give the user this click path. Sign in locally at `https://<console>` using the console address in place of `<console>`. Use the local console instead of `unifi.ui.com`. In the left menu, open **People → Add New Person** (older: **Admins & Users → Create New**). Enter **Name**, select **Admin**, and set a username and password. Select **Local Account Only** (older: **Restrict to local access only**). Select **Admin Custom** (older: clear **Use a pre-defined role**). Set **Network** to **Full Admin** (older: **Full Management**). Set **Control Plane** (older: **OS Settings**) to **None**. Click **Save** (older: **Create**). [Home Assistant’s UniFi Local user instructions](https://www.home-assistant.io/integrations/unifi/#local-user)

   Unverified: Consoles in a UniFi Organization may block local-only accounts.

2. Open the pane helper in `secret` mode for `~/.config/unifi-mcp/unifi-password` with the prompt “UniFi local admin password”. Ask the user to enter their local admin password in the pane.
3. If the task needs the optional API key for DPI or firewall operations, give the user **Settings → Control Plane → Integrations → Create New API Key**. Some builds show **Integrations** directly in Network. If the menu entry is missing, have the user open `https://<console>/network/default/integrations`. Open a separate secret prompt for `~/.config/unifi-mcp/unifi-api-key`. Keep the local admin for session-based writes and historical reads. [UniFi API key setup](https://help.ui.com/hc/en-us/articles/45659771676695-Automate-Hotspot-Guest-Management)
4. Merge the `unifi` entry into the config for the agent in use. Use the actual host, username, and absolute secret file paths. Omit `UNIFI_NETWORK_API_KEY_FILE` if no key was captured. Set `command` to the absolute path to `uvx` if the agent cannot find it on PATH.

### Claude Code and Cursor

Use the project’s `.mcp.json` for Claude Code or `.cursor/mcp.json` for Cursor. For Claude Code, also merge `{"enableAllProjectMcpServers": true}` into the project’s `.claude/settings.local.json`. [Claude Code MCP](https://code.claude.com/docs/en/mcp) · [Cursor MCP](https://cursor.com/guides/coding-agent-mcp)

```json
{
  "mcpServers": {
    "unifi": {
      "command": "uvx",
      "args": ["unifi-network-mcp==0.58.0"],
      "env": {
        "UNIFI_NETWORK_HOST": "<console>",
        "UNIFI_NETWORK_USERNAME": "mcp-admin",
        "UNIFI_NETWORK_PASSWORD_FILE": "/absolute/path/unifi-password",
        "UNIFI_NETWORK_API_KEY_FILE": "/absolute/path/unifi-api-key"
      }
    }
  }
}
```

### Codex

Tell the user that `~/.codex/config.toml` is global and that this registration applies across their Codex projects before editing it. Merge these tables. [Codex MCP](https://developers.openai.com/codex/mcp)

```toml
[mcp_servers.unifi]
command = "uvx"
args = ["unifi-network-mcp==0.58.0"]

[mcp_servers.unifi.env]
UNIFI_NETWORK_HOST = "<console>"
UNIFI_NETWORK_USERNAME = "mcp-admin"
UNIFI_NETWORK_PASSWORD_FILE = "/absolute/path/unifi-password"
UNIFI_NETWORK_API_KEY_FILE = "/absolute/path/unifi-api-key"
```

### TLS

TLS certificate verification is off by default. In the server’s `env`, set `UNIFI_NETWORK_VERIFY_SSL` to the string `"true"` if the console presents a trusted certificate. To pin the console certificate, set `UNIFI_NETWORK_SSL_FINGERPRINT` to its verified SHA-256 fingerprint. [MCP package configuration](https://pypi.org/project/unifi-network-mcp/0.58.0/)

## Configure SSH access

If an existing console SSH setup fails its smoke test, start with [troubleshooting](#troubleshoot-console-ssh).

1. If console SSH is missing, give the user **Settings → Control Plane → Console → SSH**. Have them enable SSH and set the console SSH password there. [UniFi SSH setup](https://help.ui.com/hc/en-us/articles/204909374-Connecting-to-UniFi-with-Debug-Tools-SSH)
2. Open the pane helper with `run -- ssh-copy-id -i ~/.ssh/unifi_ed25519.pub root@<console>`, substituting the real console hostname. Ask the user to verify the host fingerprint through a trusted channel if prompted, then type the console SSH password in the pane. Verify with `ssh -o BatchMode=yes unifi true`.
3. If device SSH is missing, print the contents of `~/.ssh/unifi_ed25519.pub` for the user to paste. Give them **Network → Settings → System → Advanced → Device Authentication → SSH Keys** or **Network → Devices → Device Updates and Settings → Device SSH Settings** on newer builds. Verify key login with the provisioned device SSH username and `~/.ssh/unifi_ed25519`. [UniFi device SSH keys](https://help.ui.com/hc/en-us/articles/235247068-Adding-SSH-Keys-to-UniFi-Devices)

## Verify access

- After MCP registration, tell the user to restart the agent session so the server loads. Claude Code reads `.mcp.json` at startup. Finish any required SSH setup before ending the current session.
- In the restarted session, call `unifi_list_devices` to verify MCP access. On HTTP 403, see [controller REST in the field notes](field-notes.md#controller-rest).

## Troubleshoot console SSH

1. Confirm **Settings → Control Plane → Console → SSH** is on. Console SSH is separate from Network device SSH. On refusal or timeout, check the alias host, local route, and TCP port 22 reachability. Verify a changed host fingerprint through a trusted channel before updating `known_hosts`.
2. Use the pane helper with `run -- ssh -o PubkeyAuthentication=no -o PreferredAuthentications=password,keyboard-interactive unifi` to test the console password once. Have the user enter the password in the pane and exit after login. Check the alias uses `root` and have the user verify the console SSH password if authentication fails.
3. Run `ssh -vv -o BatchMode=yes unifi true`. Check the offered identity and whether the console accepts its key type. If the key is refused, use the pane helper to check root ownership and modes `700` for `/root/.ssh` and `600` for `/root/.ssh/authorized_keys`. Firmware upgrades can erase the key. Re-add the public key if missing and repeat the batch test.

## Verify the pane helper on a supported terminal

For a manual backend check in Rex, tmux, or macOS Terminal, run `in-pane.sh run -- bash -c 'exit 7'` and verify that a new pane or terminal session opens and the caller returns 7. Run `in-pane.sh secret` with a scratch file and prompt label, type a disposable value in the pane, and verify it stays hidden and the file has mode `600`. Remove the scratch file afterward.

## Warnings

- Root SSH changes can break connectivity or brick hardware.
- Provisioning can overwrite manual device changes.
- Local modifications may affect support or warranty.
