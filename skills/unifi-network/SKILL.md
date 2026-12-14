---
name: unifi-network
description: Operate a UniFi Network system (gateway, switches, APs, clients, Wi-Fi, VLANs, firewall, DNS, VPN) through unifi-network-mcp, the controller API, or SSH. Use when the user asks to set up access to, inspect, diagnose, or change their UniFi network, or mentions UDM, UCG, UDR, USW, UAP, or the UniFi controller. Not for Protect, Access, or Talk.
---

# UniFi Network

Process steps in order. Do not skip ahead.

For a whole-site diagnosis use `Skill(skill: "unifi-network-health")`, or for improvements use `Skill(skill: "unifi-network-upgrade")`. Skip this routing when either skill loads this protocol.

## Step 1 — Establish access

- Read the standing findings file before inspecting or changing the site.
- If no path is known, ask once where the user wants to keep it, such as in a private notes repo. Continue if the path is pending.
- Honor deliberate settings marked “do not fix.”
- Check whether the `unifi` MCP tools are available. When the task needs console SSH, test `ssh -o BatchMode=yes unifi true`. When it needs device SSH, test key login with the provisioned device username.
- If access is missing, run [guided setup](references/setup.md). Perform the local work yourself, give the user exact console clicks, and use the pane helper for secret entry and interactive commands. Never ask for a secret in chat. After registering MCP, tell the user to restart the agent session so it loads, then finish here.
- Finish here if required SSH still fails. Return to this step if SSH becomes necessary later. Otherwise proceed to Step 2.

## Step 2 — Discover MCP tools

- In lazy mode, discover names and schemas with `unifi_tool_index`, then load via `unifi_load_tools` or call via `unifi_execute`.
- Proceed to Step 3.

## Step 3 — Choose a channel

1. **MCP tools first.** Use `unifi_list_devices` for inventory and `unifi_get_mgmt_settings` for device SSH posture.
2. **Private controller REST next.** The console is a single-page app backed by REST under `/proxy/network/api`, `/proxy/network/v2/api`, `/proxy/network/integration`, or `/api`. Check the [field notes](references/field-notes.md#controller-rest) for routes and session login with CSRF. Use an MCP raw-request tool if exposed. For unknown routes, follow the field-notes DevTools procedure.
3. **SSH to the console or device** for gaps such as kernel logs, `tcpdump`, `nft list ruleset` or `iptables-save`, `mca-cli`, `ubnt-device-info`, and recovery. Availability varies by firmware. Never bypass broken SSH through the UI (see Step 1).
4. **UI last.** State why no API or SSH path exists for the task before using it. Finish here if a required channel is still unavailable.

- Do not use REST or SSH to route around an MCP denial or confirmation requirement; satisfy it or ask the user. Mutations follow the change steps.
- Use the [field notes](references/field-notes.md) for task recipes.
- Proceed to Step 4.

## Step 4 — Assess change risk

Get explicit confirmation before a change that can cut off your access or brick or reboot core gear. Check the management VLAN or subnet, gateway or uplink profiles, ports on the path to the console or agent host, firewall or ACL rules covering the agent host, the Wi-Fi the agent uses, SSH or admin settings, the agent's own admin account, role, password, API key or SSH key, firmware upgrades, gateway restarts, and backup deletion.

- State the proposed change, what could break, and how to revert it. Give the reverse operation or a console-local recovery step the user can perform if remote access drops.
- Wait for confirmation before proceeding.
- Follow the MCP’s own preview-token and policy gates. Proceed to Step 5.

## Step 5 — Carry out the request

- Read current state before writing.
- State the change and its expected effect before applying it.
- Verify the result with a fresh read. Check MCP or SSH reachability after a change affecting that channel.
- Apply risky changes one at a time. Verify access before the next change.
- When the notebook path is known, record deliberate “do not fix” decisions and their reasons, quirks, open items, and checkpoint results there.
- Report what changed, what you verified, and any failure. Finish here.
