---
name: unifi-network-health
description: Run a whole-network health sweep on a UniFi Network site and return ranked problems with concrete fixes. Use when the user asks what is wrong, why Wi-Fi/internet is flaky or slow, or for a network checkup or diagnosis. Offers fixes under the unifi-network change protocol. Not for upgrade advice.
---

# UniFi Network Health

Process steps in order. Do not skip ahead.

## Step 1 — Establish read-only access

- Load `Skill(skill: "unifi-network")` first for access, channel order and the change protocol. Use its registered name if prefixed by ACR.
- Follow its Steps 1–2. Exclude notebook “do not fix” items. If site access fails, report the blocker and finish here.
- Follow its Step 3 throughout. Try MCP, controller REST, then SSH before UI. Stay read-only until the user selects fixes.
- Proceed immediately to Step 2.

## Step 2 — Collect evidence

- Set `<base>` to the directory containing the loaded skill’s `SKILL.md` (ACR suffix `__agentic-unifi__unifi-network`).
- Follow `Read(file_path: "<base>/references/audit-evidence.md")`. If unavailable, report the missing reference and finish here.
- Proceed immediately to Step 3.

## Step 3 — Diagnose site problems

- Judge client quality only during traffic. Separate idle power saving from poor service.
- Inspect raw sessions for loops. For gaps, merge touching or overlapping intervals using the latest end. Count only internal gaps above a stated noise floor.
- Compare failures and recoveries with same-AP peers, AP boots, power and WAN events before blaming a client. Leave attribution open without peer evidence.
- Use these thresholds as investigation prompts. Check effective Auto settings and client compatibility before suggesting changes.

| Check | Signal | Likely cause and next action |
|---|---|---|
| Offline device | State outside connected | Trace power, upstream link, native VLAN and management lease. Consider a port cycle only after confirming a restart is needed. |
| Deauth loop | Repeated 1–2 s sessions moving bytes | Verify disconnect reason. Check AP lock, steering into weak coverage and PMF compatibility. Release a bad lock or adjust steering. |
| Failed joins | Zero-byte attempts | Separate DHCP, WPA and roaming reasons. Check leases, credentials or roaming support accordingly. |
| Weak client | RSSI below −70 dBm or rate far below capability under load | Check uplink imbalance on a walk test. Reposition AP or tune power on one band. |
| Retries | Active radio TX retries above ~15% | Compare weak clients and interference. Move affected clients or narrow the channel. |
| 2.4 GHz crowding | More than two nearby APs sharing a channel or partial overlap | Check mesh sharing and local rules. Prefer 20 MHz on 1/6/11 where permitted. Reduce redundant coverage. |
| Busy radio | Sustained airtime above ~50% | Check contention and DFS moves over time. Replan channels or reduce width. |
| Mesh | Wireless hop or weak actual parent | Trace backhaul to wired root. Wire the AP or assess a stronger parent before disruptive reprovisioning. |
| PoE | Trips or draw above ~90% of budget | Align power events with boots. Verify supply and port class. Offload to a compatible port or injector. |
| Wired link | Rising errors, downshift or flaps | Check both endpoints and physical transitions before swapping cable. Flat RX on a forwarding port suggests aging. |
| WAN | Loss, latency, outage or failover | Pair failure and restoration per WAN. Report durations and site impact. Check monitor, priorities and ISP path. |
| Firmware | Upgrade available or same-model version drift | Check deliberate pins and release compatibility. Schedule confirmed maintenance. |
| Log noise | One key exceeds ~50% of events | Review logging by policy. Classify volume alone as noise. |
| Unresolved client | Missing expected AP or VLAN match | Check stale mappings, private addresses and blocked records before correcting assignments. |

Proceed immediately to Step 4.

## Step 4 — Report ranked findings

- Use the shared report format. Group shared causes and identify affected clients. If clear, state which checks passed within observed coverage.
- Proceed immediately to Step 5.

## Step 5 — Offer fixes

- If no action applies, finish here. Otherwise ask which numbered fixes to apply. Without a selection, finish here.
- For selected fixes only, follow Steps 4–5 of the loaded base skill, including explicit risk confirmation and fresh verification. Finish here.
