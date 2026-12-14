# Agentic UniFi

This ACR plugin lets coding agents inspect, diagnose, and change your UniFi Network through MCP, the controller API, and SSH. It covers UniFi Network only.

Setup gives your agent Network admin API access and root SSH on the console. If you don’t want an agent to have that access, skip this plugin.

## Install

From your consumer project, use the repository owner and release tag, then choose `claude-code`, `codex`, or `cursor` for `<agent>`.

```sh
acr install 'github:<owner>/agentic-unifi@<tag>' --agent '<agent>'
```

Ask your agent to set up UniFi Network access. It runs the [guided setup](skills/unifi-network/references/setup.md) and gives you the console steps that need your input.

## How to use

| Skill | Ask your agent |
|---|---|
| `unifi-network` | “Which AP is my laptop using?” |
| `unifi-doctor` | “Check everything and tell me what’s wrong and how to set it up.” |
| `unifi-network-health` | “What’s wrong with my network and how do I fix it?” |
| `unifi-network-upgrade` | “How do I improve my network?” |

The health sweep and upgrade advisor run read-only until you choose fixes. The advisor lists free changes before purchases and estimates gains from measured links.
