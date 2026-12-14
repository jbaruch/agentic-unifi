---
name: unifi-network
description: Operate a UniFi Network system (gateway, switches, APs, clients, Wi-Fi, VLANs, firewall, DNS, VPN) through the unifi-network-mcp tools or SSH to the console and devices. Use when the user asks to inspect, diagnose, or change their UniFi network, or mentions UDM, UCG, UDR, USW, UAP, or the UniFi controller. Not for Protect, Access, or Talk.
---

# UniFi Network

Process steps in order. Do not skip ahead.

## Step 1 — Check access

- Check that the `unifi` MCP server exposes tools. In its default lazy mode, load tools with `unifi_load_tools` or call them through `unifi_execute`.
- Check key-based SSH to the console with the user’s configured alias, such as `unifi`. Check the device’s SSH access when the task needs it.
- If a channel is missing or fails, send the user to the [setup guide](references/setup.md). Leave setup to the user. Finish here if the task needs the unavailable channel.
- Proceed to Step 2.

## Step 2 — Choose a channel

- Use MCP for inventory, settings, and routine changes. Start with `unifi_list_devices` for inventory and `unifi_get_mgmt_settings` for SSH posture.
- Use SSH for gaps such as console or device logs, `tcpdump`, `nft list ruleset` or `iptables-save`, `mca-cli`, `ubnt-device-info`, and recovery. Availability varies by firmware.
- Proceed to Step 3.

## Step 3 — Assess change risk

Get explicit confirmation before a change that can cut off your access or brick or reboot core gear. Check the management VLAN or subnet, gateway or uplink profiles, ports on the path to the console or agent host, firewall or ACL rules covering the agent host, the Wi-Fi the agent uses, SSH or admin settings, the agent's own admin account, role, password, API key or SSH key, firmware upgrades, gateway restarts, and backup deletion.

- State the proposed change, what could break, and how to revert it. Give the reverse operation or a console-local recovery step the user can perform if remote access drops.
- Wait for confirmation before proceeding.
- Follow the MCP’s own preview-token and policy gates. Proceed to Step 4.

## Step 4 — Carry out the request

- Read current state before writing.
- State the change and its expected effect before applying it.
- Verify the result with a fresh read. Check MCP or SSH reachability after a change affecting that channel.
- Apply risky changes one at a time. Verify access before the next change.
- Report what changed, what you verified, and any failure. Finish here.

## Known quirks

- Programmatic calls can return HTTP 403 while the browser works (seen upstream in issue #521, since closed). Ask the user to test session credentials alone, then the optional Integration key alone. Key-only inventory can have fewer fields and different IDs.
- Major firmware upgrades can erase console SSH keys.
- Provisioning overwrites manual device changes.
