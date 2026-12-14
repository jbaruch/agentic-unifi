---
name: unifi-doctor
description: Check that UniFi Network agent access is set up, including the MCP server, credentials, console SSH, and device SSH, and explain how to fix what is broken. Use when the user runs /unifi-doctor or asks whether UniFi access works or why the agent cannot reach UniFi.
---

# UniFi Doctor

Process steps in order. Do not skip ahead. Keep this read-only until the user agrees to a repair, except that the doctor adds a new device's host key to `known_hosts` only after it matches the controller's recorded fingerprint. Console keys are never auto-trusted, and a mismatch always fails.

## Step 1 — Load the access skill

Call `Skill(skill: "unifi-network")` for the access context and record its loaded `SKILL.md` path. Use this doctor's steps for the diagnosis. Proceed immediately to Step 2.

## Step 2 — Run the checker

Resolve `scripts/doctor.py` from the directory containing the loaded UniFi Network `SKILL.md`, the same way its setup guide resolves `in-pane.sh`. With ACR, that directory is the sibling `acr__<owner>__agentic-unifi__unifi-network` of this skill's directory.

If `uv` is missing, the first fix is to [install uv](https://docs.astral.sh/uv/getting-started/installation/). Run `uv run --no-project --python '>=3.11' "<absolute doctor.py path>" --agent <agent> --project "<consumer project dir>"` with the current agent ID (`claude-code`, `cursor`, or `codex`). The script prints one PASS, FAIL, or SKIP line per check and a fix under each failure. Exit 0 means no failures, 1 means a check failed, and 2 means invalid usage. Proceed immediately to Step 3.

## Step 3 — Check the current session

Check whether the `unifi` MCP tools are available in this session, including the lazy tool index if exposed. The script can inspect registration on disk only. If the tools are absent, tell the user to restart the session and approve the project server if prompted. Proceed immediately to Step 4.

## Step 4 — Report the results

Give the user a short table with check, status, and finding, including the current session. If any checks failed, proceed immediately to Step 5. Otherwise finish here.

## Step 5 — Offer repairs

For each failure, offer to run the matching step from guided setup in `references/setup.md`, using the loaded UniFi Network skill directory to resolve that guide. Wait for agreement before making changes. Do the local steps yourself and use the pane helper for secrets. Finish here.
