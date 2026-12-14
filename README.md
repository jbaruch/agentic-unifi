# Agentic UniFi

This plugin lets coding agents inspect, diagnose, and change your UniFi Network through MCP, the controller API, and SSH. It covers UniFi Network only.

Setup gives your agent Network admin API access and root SSH on the console. If you don’t want an agent to have that access, skip this plugin.

## Install

The plugin is distributed through ACR, the [Agentic Context Registry](https://github.com/jbaruch/agentic-context-registry). ACR is a GitHub-native package manager for coding-agent context, not Azure Container Registry. On macOS, install its CLI with Homebrew:

```sh
brew install jbaruch/agentic-context-registry/acr
```

From your project, install the plugin for `claude-code`, `codex`, or `cursor`:

```sh
acr install jbaruch/agentic-unifi --agent claude-code
```

If you use a fork, replace `jbaruch` with the fork's owner.

Ask your agent to set up UniFi Network access. It runs the [guided setup](skills/unifi-network/references/setup.md) and gives you the console steps that need your input.

## How to use

| Skill | Ask your agent |
|---|---|
| `unifi-network` | “Which AP is my laptop using?” |
| `unifi-doctor` | “Check everything and tell me what’s wrong and how to set it up.” |
| `unifi-network-health` | “What’s wrong with my network and how do I fix it?” |
| `unifi-network-upgrade` | “How do I improve my network?” |

The health sweep and upgrade advisor run read-only until you choose fixes. The advisor lists free changes before purchases and estimates gains from measured links.
