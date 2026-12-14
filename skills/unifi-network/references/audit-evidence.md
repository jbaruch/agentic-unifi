# UniFi Network audit evidence

## Collect once

Use the read-only channels in unifi-network Step 3 order. Follow [field notes](field-notes.md) for missing fields, history and SSH checks. Cache results in context by site, device and window. Reuse them across both analyses. Fetch only missing pages or fields.

| Read in order | Keep where available |
|---|---|
| `unifi_list_devices` | Model, firmware, upgrade flag, state, uptime and identifiers for joins |
| `unifi_list_clients` (active) | Traffic, AP or switch port, band, signal, directional rates and units, standard, streams and AP locks |
| `unifi_list_wlans`, `unifi_list_networks` | Join WLANs by network ID to VLANs and live associations. Record bands, security, PMF, minimum rates and steering. |
| `unifi_get_client_wifi_details` | Deduplicate the weakest ~10 transmitting clients and top ~5 wireless traffic sources. Check retries, roaming, signal and rates only for these clients. |
| `unifi_get_device_details` per AP, switch and gateway | Radios, port capabilities, PoE class and budget, negotiated uplinks, actual and preferred mesh parents |
| `unifi_get_device_radio`, `unifi_get_device_stats` per AP | Channel, width, power, airtime, interference, retry and load history by band over matching windows |
| `unifi_get_switch_ports`, `unifi_get_port_stats` per switch | Link speed, forwarding, errors, RX/TX counters, PoE limit and draw |
| `unifi_get_lldp_neighbors` | Trace each path to its wired root and verify both ends of links |
| `unifi_get_network_health` | Per-WAN availability, latency, loss and throughput |
| `unifi_list_events` with `within_hours=168` | Page with `start` and `limit`. Group by structured key, client, day and category. Retain device, WAN, duration and timestamps. |
| `unifi_get_client_sessions` for suspects only (weak, top traffic, most connect/disconnect events) | Association start, duration, bytes and AP. Use available peer history for shared failures. |

- Query system-log `POWER` and `INTERNET_AND_WAN` over the full retained window; these rows outlive client events.
- Keep snapshots distinct from intervals. Use distinct timestamps for counter deltas and exclude resets.
- Mark every failed or partial read and affected check **Not checked**. Name missing fields, caps and fallback coverage. Empty or thinned history cannot establish health.
- Keep site identifiers in the private conversation. Never send them to search or copy them into package files. Write notes only to the private notebook during authorized changes.

## Report

- Start with one summary line including the requested window, observed first and last events and coverage gaps.
- Rank by user impact × confidence (upgrade: free changes first, then purchases). Show up to ten rows, then one line per remaining finding.

| # | Finding and likely cause | Evidence (device, value, window) | Fix or upgrade | Impact or estimated gain | Confidence |
|---|---|---|---|---|---|

- Follow with **Not checked** and **Assumptions**. Label thresholds as heuristics and state sampling limits.
