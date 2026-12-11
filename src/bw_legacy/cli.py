"""Command line for bw-legacy-print.

The program reads a vault export from disk and writes a PDF (and, if you
ask, an HTML file). It does not open a network connection.
"""

from __future__ import annotations

import argparse
import shlex
import sys
from datetime import datetime
from pathlib import Path

from bw_legacy import __version__
from bw_legacy.document import Options, build_document
from bw_legacy.errors import ExportError
from bw_legacy.htmldoc import render_html
from bw_legacy.parse import load_path
from bw_legacy.pdfdoc import render_pdf


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    source = Path(args.file)
    output = Path(args.output) if args.output else Path.cwd() / f"{source.stem}-legacy.pdf"
    try:
        prepared = datetime.strptime(args.date, "%Y-%m-%d").date() if args.date else None
    except ValueError:
        print("The date must look like 2026-12-11.", file=sys.stderr)
        return 2
    options = Options(
        include_folders=args.include_folder or [],
        exclude_folders=args.exclude_folder or [],
        exclude_names=args.exclude_name or [],
        show_totp=args.totp,
        show_notes=args.notes,
        show_history=args.password_history,
        show_qr=args.qr,
        group_by=args.group,
        sort=args.sort,
        owner=args.owner or "",
        prepared=prepared,
        paper=args.paper.lower(),
        sample_banner=args.sample_banner,
    )
    try:
        vault = load_path(source)
        document = build_document(vault, options)
        pages = render_pdf(document, output)
        if args.html:
            render_html(document, Path(args.html))
    except ExportError as exc:
        print(exc.message, file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if not args.quiet:
        for warning in document.warnings:
            print(warning, file=sys.stderr)
        print(f"Wrote {output} ({pages} {'page' if pages == 1 else 'pages'}, {document.item_count} items).")
        if args.html:
            print(f"Wrote {args.html}.")
        if document.omitted_count:
            print(f"Left out {document.omitted_count} items because of folder or name filters.")
        print("Unencrypted — delete the export and this PDF after printing, for example:")
        print(f"  shred -u {shlex.quote(str(source))} {shlex.quote(str(output))}")
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bw-legacy-print",
        description=(
            "Turn a Bitwarden vault export into a compact paper document for a "
            "legacy envelope. Reads an unencrypted JSON export (or a CSV export) "
            "and writes a PDF. Nothing is sent over the network. There is no telemetry."
        ),
        epilog=(
            "examples:\n"
            "  bw-legacy-print export.json -o legacy.pdf\n"
            "  bw-legacy-print export.json -o legacy.pdf --owner \"Brad\" --html legacy.html\n"
            "  bw-legacy-print export.json -o legacy.pdf --exclude-folder Work --exclude-name 'temp-*'\n"
            "  bw-legacy-print export.json -o legacy.pdf --password-history --paper letter\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("file", help="Unencrypted Bitwarden JSON (or CSV) export")
    parser.add_argument(
        "-o",
        "--output",
        help="PDF to write (default: <export-name>-legacy.pdf in the current folder)",
    )
    parser.add_argument("--html", metavar="FILE", help="Also write a self-contained HTML copy")
    parser.add_argument(
        "--paper",
        choices=("a4", "letter", "A4", "Letter", "LETTER"),
        default="a4",
        help="Page size (default: a4)",
    )
    parser.add_argument("--owner", default="", help='Name on the cover, for example --owner "Brad"')
    parser.add_argument("--date", help="Print date as YYYY-MM-DD (default: today)")
    parser.add_argument(
        "--include-folder",
        action="append",
        default=[],
        metavar="NAME",
        help="Only include folders or collections whose name matches (repeatable, case-insensitive, * wildcards)",
    )
    parser.add_argument(
        "--exclude-folder",
        action="append",
        default=[],
        metavar="NAME",
        help="Leave out a folder or collection (repeatable). An item that also sits in another folder is kept.",
    )
    parser.add_argument(
        "--exclude-name",
        action="append",
        default=[],
        metavar="PATTERN",
        help="Leave out items whose name matches a pattern, for example 'temp-*' (repeatable)",
    )
    parser.add_argument(
        "--totp",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Include one-time setup keys (default: include). Use --no-totp to leave them out.",
    )
    parser.add_argument(
        "--notes",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Include notes (default: include). Use --no-notes to leave them out.",
    )
    parser.add_argument(
        "--qr",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Print a scannable square for each one-time key (default: on).",
    )
    parser.add_argument(
        "--password-history",
        action="store_true",
        help="Include old passwords (off by default)",
    )
    parser.add_argument(
        "--group",
        choices=("folder", "type", "none"),
        default="folder",
        help="Group accounts by folder, by type, or in one alphabetical list (default: folder)",
    )
    parser.add_argument(
        "--sort",
        choices=("name", "type"),
        default="name",
        help="Sort inside each group by name, or by type then name (default: name)",
    )
    parser.add_argument(
        "--sample-banner",
        action="store_true",
        help="Print a cover line saying the contents are fictional (for the bundled sample)",
    )
    parser.add_argument("--quiet", action="store_true", help="Do not print the confirmation")
    parser.add_argument("--version", action="version", version=f"bw-legacy-print {__version__}")
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
