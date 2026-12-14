# UniFi site notebook

unifi-network owns the site notebook. The unifi-network-health and unifi-network-upgrade skills read it through unifi-network and write only by its rules.

## Format

A Markdown file whose first line is `<!-- unifi-notebook schema_version=1 -->`, followed by these sections. Each record is a dated bullet such as `- 2026-01-31: <text>`.

- `## Deliberate decisions`: settings marked “do not fix,” with the reason.
- `## Open items`: unresolved findings and quirks.
- `## Checkpoints`: dated measurements for later comparison.

## Reader

- Accept `schema_version=1`. Stop and ask on a higher version.
- Treat a file without the marker as a legacy free-form notebook. Use it read-only, offer to add the marker and sections, and never rewrite it unasked.

## Writer

- Append dated bullets under the matching section.
- Never delete or edit user text. Mark a resolved item with a new dated entry instead.
