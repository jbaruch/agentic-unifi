---
name: unifi-network-upgrade
description: Find quantified upgrade and optimization opportunities on a working UniFi Network site (uplink bottlenecks, Wi-Fi standard mismatches, PoE headroom, EoL firmware, mesh hops, radio config). Use when the user asks how to improve, speed up, or upgrade their network. Estimates cite measured link rates and spec sheets.
---

# UniFi Network Upgrade

Process steps in order. Do not skip ahead.

## Step 1 — Establish read-only access

- Load `Skill(skill: "unifi-network")` first for access, channel order and the change protocol. Use its registered name if prefixed by ACR.
- Follow its Steps 1–2. Exclude notebook “do not fix” items. If site access fails, report the blocker and finish here.
- Follow unifi-network Step 3 throughout. Stay read-only until the user selects fixes.
- Follow `Read(file_path: "<base>/references/audit-evidence.md")`, where `<base>` is the unifi-network skill directory (ACR: `acr__<owner>__agentic-unifi__unifi-network`). If unavailable, report the missing reference and finish here.
- Proceed to Step 2.

## Step 2 — Evaluate improvements

- Inventory each device’s model, Wi-Fi standard, radios, maximum port speeds and PoE class. Match active clients by standard, streams, band, measured directional PHY rates and traffic.
- Trace each busy path in one direction and unit. Its link ceiling is the minimum of client PHY, AP radio, AP or client switch ports and every uplink including mesh. Omit absent hops. Include WAN limits for internet traffic.
- Distinguish negotiated rates from supported maxima. Check concurrent demand on shared links before claiming saturation.

| Opportunity | Test before recommending |
|---|---|
| Free radio changes | Check effective width, channel utilization, legal channels, band steering, minimum rates and which WLAN each client class uses. Match client support and signal. Avoid wider channels under contention. |
| Existing ports or wiring | Check for a spare faster compatible port or wired backhaul. Compare mesh hop rates and shared airtime. |
| Multi-gig path | Trace a 1 GbE link feeding a faster AP or client. Check both ends, cabling and the next upstream limit. |
| Wi-Fi generation | Compare client and AP bands, streams and standards. Verify both support the proposed mode. |
| PoE headroom | Use the PoE calculator’s `fits` and `remaining_w`. Verify per-port class and supply before proposing a swap. |
| End of life | Verify model and firmware support dates. Separate support risk from speed gains. |

- At runtime, web-search vendor spec sheets for candidate equipment and vendor support or EoL notices for affected models. Cite each URL and lookup date. Use public model names only.
- Recompute the minimum with only the proposed changes. Credit speed gains only if the binding limit rises. If another tied limit remains, omit the speed recommendation.
- Pipe `{"hops": [{"name", "rate_mbps", "wireless", "proposed_mbps"?}]}` to `uv run --no-project --python '>=3.11' "<skill dir>/scripts/headroom.py"`, where `<skill dir>` is the directory containing this loaded `SKILL.md`. Rates are Mbps for one path and direction. State the wireless factors 0.5 and 0.65 as assumptions. It prints JSON with `current`, `proposed` (`limiting_hops`, `ceiling_mbps`) and `headroom_pct` per factor. Exit 2 means invalid input, with the reason on stderr. Base the speed recommendation on whether the path ceiling rises, meaning `headroom_pct` above 0; displayed ceilings are rounded. Use `headroom_pct` to quantify the gain and `limiting_hops` to name all bottlenecks, including ties.
- Pipe JSON with `budget_w`, `retained_loads_w` (a list) and `replacement_peak_w` to `uv run --no-project --python '>=3.11' "<skill dir>/scripts/poe.py"`. Supply finite nonnegative wattages. Exit 0 returns JSON with `available_w` after retained loads, `remaining_w` after replacement and boolean `fits`. Exit 2 reports invalid input on stderr.
- Mark gain **unquantified** for missing measurements, absent specs, uncertain shared airtime or unsupported rate projections. State what measurement would resolve it.
- Proceed to Step 3.

## Step 3 — Report opportunities

- Use the 'Report' section of audit-evidence.md. Name the next limiting hop and a repeatable traffic test for each speed estimate.
- If no improvement is supported, say so. Proceed to Step 4.

## Step 4 — Offer selected changes

- If no change applies, finish here. Otherwise end the report by offering to walk through the numbered changes one at a time. Without acceptance, finish here.
- If accepted, run the 'Fix session' in audit-evidence.md. Purchases stay discussion-only. Apply only selected configuration changes, following Steps 4–5 of the loaded base skill, including explicit risk confirmation and fresh verification. Finish here.
