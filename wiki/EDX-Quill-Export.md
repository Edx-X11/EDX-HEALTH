# EDX Quill export and backups

## A report for EDX Quill

```sh
edx-health export            # writes the report
edx-health export --open     # and opens it in EDX Quill, when it's installed
```

or the **Export** tab in the window, or *Download a report for EDX Quill* in the phone app
(`GET /api/export/edx-quill` on the hub).

The report covers today's activity and food, the latest vitals, the cycle summary with the last ten logged days,
medications with today's status and supply, and your Medical ID when it has anything in it. It's written to
`~/RBIHealth/backups` as:

| File | What |
|---|---|
| `EDX-Health-Report-<day>.quill.json` | An [EDX Quill JSON](https://github.com/Edx-X11/EDX-Quill/wiki/EDX-Quill-JSON) document (format `edx-quill`, version 1) |
| `EDX-Health-Report-<day>.rbicrate` | A `quill-doc` [RBI crate](https://github.com/Edx-X11/rbicrate) holding the `.quill.json` and a plain-text copy, each with its SHA-256 |

Both open in [EDX Quill](https://quill.etworks.xyz/) with headings, bullet lists and tables, and from there can
be saved as Word, PDF, HTML or Markdown:

```sh
edx-quill ~/RBIHealth/backups/EDX-Health-Report-2026-03-15.quill.json
edx-quill --convert ~/RBIHealth/backups/EDX-Health-Report-2026-03-15.quill.json report.pdf
```

The command-line export and the window make both files; the hub's endpoint makes the `.quill.json`
(`--no-crate` does the same from the command line).

## Backups

```sh
edx-health backup
```

writes `~/RBIHealth/backups/edx-health-backup-<day>.rbicrate`: every journal from `~/RBIHealth/sync`, with a
SHA-256 for each, in an archive that checks itself when opened. Open or verify it with the RBI Crate app, `rbi`,
or RBIScript:

```rbis
let report = crate.verify(p"~/RBIHealth/backups/edx-health-backup-2026-03-15.rbicrate")
print(report.ok, report.files.len())
crate.unpack(p"~/RBIHealth/backups/edx-health-backup-2026-03-15.rbicrate", p"~/restore")
```

To restore, copy the unpacked `journal_*.jsonl` files into `~/RBIHealth/sync`. Journals merge, so restoring into
a folder that already has newer data loses nothing.

A plain copy of `~/RBIHealth/sync` is a complete backup too.
