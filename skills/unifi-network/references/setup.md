# Guide UniFi Network setup

Run this checklist on the machine hosting the agent, with network access to the console and any devices needed for the task. Reuse working access and existing config. Ask for the console hostname and local admin username if needed. Never ask the user to paste a password, key, or other secret into chat. Give the user the console clicks as each UI step comes up and perform the local steps yourself.

## Prepare local files

1. For MCP setup, check for `uvx`. If missing, install uv using the [instructions for the host OS](https://docs.astral.sh/uv/getting-started/installation/). The pinned MCP server needs Python 3.13 or newer, which uv can install. Create a mode-`700` directory at `~/.config/unifi-mcp/<console>`, using the console hostname. Reuse that console’s existing mode-`600` `password` and `api-key` files. Preserve other consoles’ files.
2. When the task needs console or device SSH and access is missing, create `~/.ssh` with mode `700` if needed. Reuse a matching dedicated key or generate one with `ssh-keygen -t ed25519 -f ~/.ssh/unifi_ed25519 -N ''`. Preserve existing keys and unrelated SSH config. For console SSH, set `HostName <console>`, `User root`, `IdentityFile ~/.ssh/unifi_ed25519`, and `IdentitiesOnly yes` under `Host unifi` in `~/.ssh/config`.

## Use the pane helper

Resolve `scripts/in-pane.sh` from the directory containing the loaded unifi-network `SKILL.md` and invoke it by absolute path.

- `in-pane.sh secret FILE "PROMPT"` prompts in the pane and writes a mode-`600` file on success. Pass an absolute destination and a prompt label.
- `in-pane.sh run -- CMD [ARGS...]` runs the interactive command in the pane and returns its exit status. Tell the user what they should enter there before opening it.
- On exit 3 with "No pane backend available.", give the user the printed Bash fallback and ask for the exit status. On exit 124, check the pane before retrying. Verify captured files by existence and permissions.

## Establish console TLS trust

Establish trust before signing in or sending credentials. If the console certificate passes CA and hostname verification, set `UNIFI_NETWORK_VERIFY_SSL` to `"true"` in the MCP env and use standard CA verification for private REST.

For a self-signed console, capture the leaf certificate and print its SHA-256 fingerprint with OpenSSL. Substitute the actual console hostname.

```sh
leaf=$(openssl s_client -connect "<console>:443" -servername "<console>" </dev/null 2>/dev/null | openssl x509)
printf '%s\n' "$leaf" | openssl x509 -noout -fingerprint -sha256
```

Show the fingerprint to the user and have them confirm it against a trusted copy or the console certificate viewer on a trusted connection. Write the full line as OpenSSL prints it to `UNIFI_NETWORK_SSL_FINGERPRINT` in the MCP env. Before a browser sign-in, verify the browser's presented certificate matches the confirmed fingerprint. The MCP pin replaces CA and hostname checks. The doctor requires a pin or CA verification before login. [Server TLS docs](https://github.com/sirkirby/unifi-mcp/blob/network/v0.58.0/docs/tls-verification.md)

For private REST, derive the public-key pin once from the same confirmed leaf certificate held in `$leaf`. Use a shell with `pipefail` enabled. On success, store the base64 value in `~/.config/unifi-mcp/<console>/pubkey-pin` beside the password as a non-secret file.

```sh
printf '%s\n' "$leaf" | openssl x509 -noout -pubkey | openssl pkey -pubin -outform der | openssl dgst -sha256 -binary | base64
```

## Configure MCP access

1. For a missing local admin, give the user this click path. Sign in locally at `https://<console>` using the console address in place of `<console>`. Use the local console instead of `unifi.ui.com`. In the left menu, open **People → Add New Person** (older: **Admins & Users → Create New**). Enter **Name**, select **Admin**, and set a username and password. Select **Local Account Only** (older: **Restrict to local access only**). Select **Admin Custom** (older: clear **Use a pre-defined role**). Set **Network** to **Full Admin** (older: **Full Management**). Set **Control Plane** (older: **OS Settings**) to **None**. Click **Save** (older: **Create**). Consoles in a UniFi Organization may block local-only accounts (unverified). [Home Assistant’s UniFi Local user instructions](https://www.home-assistant.io/integrations/unifi/#local-user)
2. If the password file is missing, open the pane helper in `secret` mode for `~/.config/unifi-mcp/<console>/password` with the prompt “UniFi local admin password”. Ask the user to enter their local admin password in the pane.
3. If the task needs an API key for DPI or firewall operations and the file is missing, give the user **Settings → Control Plane → Integrations → Create New API Key**. Some builds show **Integrations** directly in Network. If the menu entry is missing, have the user open `https://<console>/network/default/integrations`. Open a separate secret prompt for `~/.config/unifi-mcp/<console>/api-key`. Keep the local admin for session-based writes and historical reads. [UniFi API key setup](https://help.ui.com/hc/en-us/articles/45659771676695-Automate-Hotspot-Guest-Management)
4. Merge the `unifi` entry into the config for the agent in use. Confirm the exact username the user created in **People** and write it, with identical casing, into `UNIFI_NETWORK_USERNAME`. Use the actual host and absolute secret file paths. Use the TLS setting established above and omit the fingerprint entry when using CA verification. Omit `UNIFI_NETWORK_API_KEY_FILE` if no key file is available. Set `command` to the absolute path to `uvx` if the agent cannot find it on PATH. Explain the erase capabilities in [Warnings](#warnings) when writing the env.

### Claude Code and Cursor

Use the project’s `.mcp.json` for Claude Code or `.cursor/mcp.json` for Cursor. For Claude Code, remove `enableAllProjectMcpServers` if present in the project’s `.claude/settings.local.json`. Append `"unifi"` to the existing `enabledMcpjsonServers` list if missing, or create the list with that entry. [Claude Code MCP](https://code.claude.com/docs/en/mcp) · [Cursor MCP](https://cursor.com/guides/coding-agent-mcp)

```json
{
  "mcpServers": {
    "unifi": {
      "command": "uvx",
      "args": ["unifi-network-mcp==0.58.0"],
      "env": {
        "UNIFI_NETWORK_HOST": "<console>",
        "UNIFI_NETWORK_USERNAME": "<exact-local-username>",
        "UNIFI_NETWORK_TOOL_PERMISSION_MODE": "confirm",
        "UNIFI_POLICY_NETWORK_DESTRUCTIVE": "true",
        "UNIFI_NETWORK_SSL_FINGERPRINT": "<sha256-fingerprint>",
        "UNIFI_NETWORK_PASSWORD_FILE": "/absolute/path/.config/unifi-mcp/<console>/password",
        "UNIFI_NETWORK_API_KEY_FILE": "/absolute/path/.config/unifi-mcp/<console>/api-key"
      }
    }
  }
}
```

### Codex

Tell the user that `~/.codex/config.toml` is global and that this registration applies across their Codex projects before editing it. Merge this server entry and copy the Claude Code/Cursor environment settings into `[mcp_servers.unifi.env]`. [Codex MCP](https://developers.openai.com/codex/mcp)

```toml
[mcp_servers.unifi]
command = "uvx"
args = ["unifi-network-mcp==0.58.0"]
```

The plugin maintainer reviews the `unifi-network-mcp==0.58.0` pin monthly and bumps it only after the doctor and a smoke test pass on a real console.

## Configure SSH access

1. When console SSH is needed, run `ssh -o BatchMode=yes unifi true`. On failure, check [troubleshooting](#troubleshoot-console-ssh). If SSH is disabled, have the user enable it and set the console SSH password under **Settings → Control Plane → Console → SSH**. [UniFi SSH setup](https://help.ui.com/hc/en-us/articles/204909374-Connecting-to-UniFi-with-Debug-Tools-SSH)
2. If the batch test still fails, run `in-pane.sh run -- ssh-copy-id -i ~/.ssh/unifi_ed25519.pub unifi`. Have the user verify any host fingerprint prompt through a trusted channel and enter the console SSH password in the pane. Repeat the batch test.
3. If device SSH is missing, print the contents of `~/.ssh/unifi_ed25519.pub` for the user to paste. Give them **Network → Settings → System → Advanced → Device Authentication → SSH Keys** or **Network → Devices → Device Updates and Settings → Device SSH Settings** on newer builds. [UniFi device SSH keys](https://help.ui.com/hc/en-us/articles/235247068-Adding-SSH-Keys-to-UniFi-Devices)

## Troubleshoot console SSH

1. Confirm **Settings → Control Plane → Console → SSH** is on. Console SSH is separate from Network device SSH. On refusal or timeout, check the alias host, local route, and TCP port 22 reachability. Verify a changed host fingerprint through a trusted channel before updating `known_hosts`.
2. Use the pane helper with `run -- ssh -o PubkeyAuthentication=no -o PreferredAuthentications=password,keyboard-interactive unifi` to test the console password once. Have the user enter the password in the pane and exit after login. Check the alias uses `root` and have the user verify the console SSH password if authentication fails.
3. Run `ssh -vv -o BatchMode=yes unifi true`. Check the offered identity and whether the console accepts its key type. If the key is refused, use the pane helper to check root ownership and modes `700` for `/root/.ssh` and `600` for `/root/.ssh/authorized_keys`. Firmware upgrades can erase the key. Re-add the public key if missing and repeat the batch test.

## Run the doctor

After MCP registration and any required SSH setup, run `Skill(skill: "unifi-doctor")` to check access, including MCP tool availability in the current session. If `uv` is missing, [install uv](https://docs.astral.sh/uv/getting-started/installation/) first. The skill runs `uv run --no-project --python '>=3.11' "<absolute doctor.py path>" --agent <agent> --project "<consumer project dir>"`.

UniFi OS can return HTTP 403 with `AUTHENTICATION_FAILED_INVALID_CREDENTIALS` for a wrong username or password, alongside HTTP 400 or 401 on other builds. Confirm the exact username in **People** and use the pane helper to re-enter the password.

## Warnings

- `UNIFI_POLICY_NETWORK_DESTRUCTIVE=true` allows forgetting clients (erasing their name, notes, fixed IP settings and history), deleting backups and pruning existing automatic backups, and each erasing call still requires a preview and the user's confirmation.
- Root SSH changes can break connectivity or brick hardware.
- Provisioning can overwrite manual device changes.
- Local modifications may affect support or warranty.
