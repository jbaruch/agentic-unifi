---
name: unifi-network-upgrade
description: Find quantified upgrade and optimization opportunities on a working UniFi Network site (uplink bottlenecks, Wi-Fi standard mismatches, PoE headroom, EoL firmware, mesh hops, radio config). Use when the user asks how to improve, speed up, or upgrade their network. Estimates cite measured link rates and spec sheets.
---

# UniFi Network Upgrade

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

## Step 3 — Evaluate improvements

- Inventory each device’s model, Wi-Fi standard, radios, maximum port speeds and PoE class. Match active clients by standard, streams, band, measured directional PHY rates and traffic.
- Trace each busy path in one direction and unit. Its link ceiling is the minimum of client PHY, AP radio, AP or client switch ports and every uplink including mesh. Omit absent hops. Include WAN limits for internet traffic.
- Distinguish negotiated rates from supported maxima. Check concurrent demand on shared links before claiming saturation.

| Opportunity | Test before recommending |
|---|---|
| Free radio changes | Check effective width, channel utilization, legal channels and band steering. Match client support and signal. Avoid wider channels under contention. |
| Existing ports or wiring | Check for a spare faster compatible port or wired backhaul. Compare mesh hop rates and shared airtime. |
| Multi-gig path | Trace a 1 GbE link feeding a faster AP or client. Check both ends, cabling and the next upstream limit. |
| Wi-Fi generation | Compare client and AP bands, streams and standards. Verify both support the proposed mode. |
| PoE headroom | Subtract retained loads and replacement peak draw from available budget. Verify per-port class and supply before proposing a swap. |
| End of life | Verify model and firmware support dates. Separate support risk from speed gains. |

- At runtime, web-search vendor spec sheets for candidate equipment and vendor support or EoL notices for affected models. Cite each URL and lookup date. Use public model names only.
- Recompute the minimum with only the proposed changes. Credit speed gains only if the binding limit rises. If another tied limit remains, omit the speed recommendation.
- Estimate usable ceilings at both 50% and 65% of wireless PHY, an explicit assumption. Apply the same factor to current measured and plausible new wireless rates before taking each minimum. Keep wired caps unchanged unless upgraded.
- For each factor, compute `100 × (new usable ceiling / current usable ceiling − 1)`. Report the range as potential headroom. Show the measured baseline, limiting hop and assumptions beside it. Never promise application throughput.
- Mark gain **unquantified** for missing measurements, absent specs, uncertain shared airtime or unsupported rate projections. State what measurement would resolve it.
- Proceed immediately to Step 4.

## Step 4 — Report opportunities

- Use the shared report format. List free configuration wins first, then purchases. Name the next limiting hop and a repeatable traffic test for each speed estimate.
- If no improvement is supported, say so. Proceed immediately to Step 5.

## Step 5 — Offer selected changes

- If no change applies, finish here. Otherwise ask which numbered changes to apply. Without a selection, finish here.
- For selected configuration changes only, follow Steps 4–5 of the loaded base skill, including explicit risk confirmation and fresh verification. Finish here.
