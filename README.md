# Agentic UniFi

This ACR plugin lets coding agents inspect, diagnose, and change your UniFi Network through MCP and SSH. It covers UniFi Network only.

Setup gives your agent Network admin API access and root SSH on the console. If you don’t want an agent to have that access, skip this plugin.

## Install

From your consumer project, replace `<tag>` with the release tag and `<agent>` with `claude-code`, `codex`, or `cursor`.

```sh
acr install 'github:jbaruch/agentic-unifi@<tag>' --agent '<agent>'
```

Complete the [one-time MCP and SSH setup](skills/unifi-network/references/setup.md) for your agent.

| Skill | Use |
| --- | --- |
| [`unifi-network`](skills/unifi-network/SKILL.md) | Inspect and manage gateways, switches, APs, clients, Wi-Fi, VLANs, firewall rules, DNS, and VPNs. |
