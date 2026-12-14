# UniFi site notebook

unifi-network owns the site notebook. The unifi-network-health and unifi-network-upgrade skills read it through unifi-network and write only by its rules.

## Format

A Markdown file whose first line is `<!-- unifi-notebook schema_version=1 -->`, followed by these sections. Version 1 records use `- [schema_version=1] YYYY-MM-DD: <text>`.

- `## Deliberate decisions`: settings marked “do not fix,” with the reason.
- `## Open items`: unresolved findings and quirks.
- `## Checkpoints`: dated measurements for later comparison.

## Reader

- Accept file marker version 1 and version 1 records. An unstamped bullet is no usable prior state until unifi-network migrates it. Report such bullets as unmigrated and do not rely on them.
- For a higher file or record version, report it as unavailable, stop and ask how to proceed.
- A notes file without the marker is no usable prior state. Say it exists, do not rely on it, and offer the Writer's migration.

## Writer

- Migrate only in unifi-network Step 5, after the user explicitly approved the migration and the Reader version checks pass. For a markerless file, add the marker and sections and move each dated note into its section. Add the `[schema_version=1]` prefix to each unstamped dated bullet, leaving its text unchanged.
- Append only version 1 records under the matching section, including resolution entries. Apart from that prefix, leave existing records and user text untouched.
