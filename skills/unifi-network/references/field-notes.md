# UniFi Network field notes

## API behavior

- Use a dedicated local admin for session-based API calls. UI.com SSO and two-factor credentials cannot log in through the local API. If MCP returns HTTP 403 while the browser works, isolate the credentials by testing the local admin alone and then the optional Integration key alone. Key-only inventory can have fewer fields and different IDs.
- For direct v2 POSTs, retain the session cookie and send its CSRF token in `X-CSRF-Token`. Read the token from an authenticated GET response header when present. Prefer `X-Updated-CSRF-Token` when the console sends it.
- The controller owns firewall policy order. A controller API PUT with a new `index` can return HTTP 200 and leave the order unchanged. Use `unifi_get_firewall_policy_ordering` and `unifi_reorder_firewall_policies` when supported. They require session credentials and an Integration key. Use the IDs and complete ordering returned by the ordering tool.
- If supported ordering is unavailable, recreating a policy can move it to the end if the controller appends new policies. Confirm the change with the user. Save the full policy JSON and prepare the replacement before deletion. Plan for the gap in enforcement. Delete and immediately recreate, then compare settings field by field, including source and destination. If the create response is ambiguous, read current state before retrying.
- The Policy Table can show a different order from the controller. Read the effective order back through the API. Generate matching test traffic and verify the result with a packet capture or a change in rule hit counts.

## Logs and history

- System log depth depends on event volume. Busy sites may have only days of detail, and older windows can lose entries between reads. Record checkpoint results in the private site notebook while the evidence is available.
- Start with `unifi_list_events`. Check the time window and category coverage. For a full v2 query, use `POST /proxy/network/v2/api/site/<site>/system-log/all` with fixed `timestampFrom` and `timestampTo` in epoch milliseconds. Start at `pageNumber` 0 and keep `pageSize` fixed. Fetch through the last page or until a page is empty. If you stop at a client-imposed cap, report partial coverage.
- Use `unifi_get_client_sessions` for client stability. Set `duration` and `limit` for the question. If you need a longer or explicit window, use `POST /proxy/network/api/s/<site>/stat/session` with `type` set to `all`, `start` and `end` in epoch seconds, and `mac` set to the client’s address. Some controllers retain about 90 days. Check the coverage you actually received.
- Build each session interval from its start and duration. Sort and merge overlapping or touching intervals before measuring gaps. Roaming can create overlapping sessions.

## SSH on devices

- Capture on an AP upstream of the gateway when investigating client traffic the gateway may drop. With device SSH access, check for `tcpdump` and the actual capture interface. A tagged VLAN may use a bridge such as `br0.<vlan>`.
- Keep stderr and check exit status for remote diagnostics. Some BusyBox builds use `timeout -t N` for a limit of N seconds. Check `timeout --help` on the device.
- On switches that expose PoE status through `swctrl`, use `swctrl poe show id 1-8` for an eight-port example. Adjust the range to the switch. Check the total power limit and per-port status when diagnosing a PoE interruption.
- If SSH reports a changed host key, check for an address reassignment and verify the expected fingerprint through a trusted channel before replacing the saved key.
- After a major firmware upgrade, check console SSH keys if login stops working. Device provisioning can overwrite manual device changes.

## Wi-Fi and the UI

- Check **AirView → Connectivity**, where available, for failure reasons such as DHCP timeout, WPA authentication failure, or failed roaming.
- If the Wi-Fi settings panel still shows **Apply Changes** after saving, check for an unsaved-changes prompt on navigation. Reopening the panel can show pending values. Verify stored settings with a fresh API read.
- Wi-Fi advanced settings can display effective values while in **Auto**. Switching to **Manual** can pin the whole set. Review each value before switching modes.
- Sample client quality metrics while the client passes traffic. Idle readings can look degraded. Repeated one- or two-second connections that moved traffic suggest a deauthentication loop. Confirm with the disconnect reason or an association trace.

## Investigation method

- Establish the first and last event timestamps before proposing a cause.
- Compare outage windows across clients on the same AP. If outages align, check AP uptime, uplink, and power events before changing client settings.
- Use structured event keys for counts. To characterize a log, aggregate the full set for the stated window and disclose any filters or missing coverage.
