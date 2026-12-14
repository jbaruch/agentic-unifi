# UniFi site notebook

unifi-network owns the site notebook. The unifi-network-health and unifi-network-upgrade skills read it through unifi-network and write only by its rules.

## Format

A Markdown file whose first line is `<!-- unifi-notebook schema_version=1 -->`, followed by these sections. Version 1 records use `- [schema_version=1] YYYY-MM-DD: <text>`.

- `## Deliberate decisions`: settings marked “do not fix,” with the reason.
- `## Open items`: unresolved findings and quirks.
- `## Checkpoints`: dated measurements for later comparison.

## Reader

- Accept file marker version 1. Read each stamped version 1 record and each unstamped dated bullet as legacy version 0. Preserve the meaning of legacy records and leave them read-only.
- For a higher file or record version, report it as unavailable, stop and ask how to proceed.
- Treat a file without the marker as a legacy free-form notebook. Use it read-only, offer to add the marker and sections, and never rewrite it unasked.

## Writer

- Append only version 1 records under the matching section, including resolution entries. Leave existing records and user text untouched.
