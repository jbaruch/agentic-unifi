---
name: unifi-network-health
description: Run a whole-network health sweep on a UniFi Network site and return ranked problems with concrete fixes. Use when the user asks what is wrong, why Wi-Fi/internet is flaky or slow, or for a network checkup or diagnosis. Offers fixes under the unifi-network change protocol. Not for upgrade advice.
---

# UniFi Network Health

Process steps in order. Do not skip ahead.

## Step 1 — Establish read-only access

- Load `Skill(skill: "unifi-network")` first for access, channel order and the change protocol. Use its registered name if prefixed by ACR.
- Follow its Steps 1–2. Exclude notebook “do not fix” items. If site access fails, report the blocker and finish here.
- Follow unifi-network Step 3 throughout. Stay read-only until the user selects fixes.
- Follow `Read(file_path: "<base>/references/audit-evidence.md")`, where `<base>` is the unifi-network skill directory (ACR: `acr__<owner>__agentic-unifi__unifi-network`). If unavailable, report the missing reference and finish here.
- Load field notes with `Read(file_path: "<base>/references/field-notes.md")`.
- Proceed to Step 2.

## Step 2 — Diagnose site problems

- Inspect raw sessions for loops. For gaps, see field-notes “Log retention and client stability.” For idle clients, see “Wi-Fi failure triage and tuning.”
- Compare failures and recoveries with same-AP peers, AP boots, power and WAN events before blaming a client. Leave attribution open without peer evidence.
- Use these thresholds as investigation prompts. Check effective Auto settings and client compatibility before suggesting changes.

| Check | Signal | Likely cause and next action |
|---|---|---|
| Offline device | State outside connected | Trace power, upstream link, native VLAN and management lease. Consider a port cycle only after confirming a restart is needed. |
| Deauth loop | Repeated 1–2 s sessions moving bytes | Verify disconnect reason. Check AP lock, steering into weak coverage and PMF compatibility. Release a bad lock or adjust steering. |
| Failed joins | Zero-byte attempts | Separate DHCP, WPA and roaming reasons. Check leases, credentials or roaming support accordingly. |
| Weak client | RSSI below −70 dBm or rate far below capability under load | Read Minimum RSSI and power per band. Check uplink imbalance on a walk test. Reposition AP or tune power on one band. |
| Retries | Active radio TX retries above ~15% | Compare weak clients and interference. Move affected clients or narrow the channel. |
| 2.4 GHz crowding | More than two nearby APs sharing a channel or partial overlap | Replan per field-notes 'Radio history'. Reduce redundant coverage. |
| Busy radio | Sustained airtime above ~50% | Check contention and DFS moves over time. Replan channels or reduce width. |
| Mesh | Wireless hop or weak actual parent | Trace backhaul to wired root. Wire the AP or assess a stronger parent before disruptive reprovisioning. |
| PoE | Trips or draw above ~90% of budget | Align power events with boots. Verify supply and port class. Offload to a compatible port or injector. |
| Wired link | Rising errors, downshift or flaps | See field-notes 'Switch ports, PoE and wired aging'. |
| WAN | Loss, latency, outage or failover | Pair failure and restoration per WAN. Report durations and site impact. Check monitor, priorities and ISP path. |
| Firmware | Upgrade available or same-model version drift | Check deliberate pins and release compatibility. Schedule confirmed maintenance. |
| Log noise | One key exceeds ~50% of events | Investigate the dominant event before calling it noise: group by policy and capture on an AP. Unanswered retries mean a rule blocks needed traffic (field-notes 'Packet capture and firewall policy'). |
| WLAN mismatch | Legacy or 2.4-only clients on a WLAN meant for modern gear, or the reverse | Check notebook intent. Plan migration before enabling 802.11r, PMF Required or Minimum RSSI there. |
| Unresolved client | Missing expected AP or VLAN match | Check stale mappings, private addresses and blocked records before correcting assignments. |

Proceed to Step 3.

## Step 3 — Report ranked findings

- Use the 'Report' section of audit-evidence.md. Group shared causes and identify affected clients. If clear, state which checks passed within observed coverage.
- Proceed to Step 4.

## Step 4 — Offer fixes

- If no action applies, finish here. Otherwise end the report by offering to walk through the numbered fixes one at a time. Without acceptance, finish here.
- If accepted, run the 'Fix session' in audit-evidence.md. Apply only the selected fixes, following Steps 4–5 of the loaded base skill, including explicit risk confirmation and fresh verification. Finish here.
