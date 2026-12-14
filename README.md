# Agentic UniFi

This ACR plugin lets coding agents inspect, diagnose, and change your UniFi Network through MCP, the controller API, and SSH. It covers UniFi Network only.

Setup gives your agent Network admin API access and root SSH on the console. If you don’t want an agent to have that access, skip this plugin.

## Install

From your consumer project, use the repository owner and release tag, then choose `claude-code`, `codex`, or `cursor` for `<agent>`.

```sh
acr install 'github:<owner>/agentic-unifi@<tag>' --agent '<agent>'
```

Complete the [one-time MCP and SSH setup](skills/unifi-network/references/setup.md) for your agent.
