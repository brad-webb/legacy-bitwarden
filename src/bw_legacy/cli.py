"""Command line for legacy-print.

The program reads a vault export from disk and writes a PDF (and, if you
ask, an HTML file). It does not open a network connection. bw-legacy-print
is the same command.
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
from bw_legacy.ingest import load_exports
from bw_legacy.pdfdoc import render_pdf
from bw_legacy.sources import FORMAT_LIST


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    sources = [Path(name) for name in args.files]
    if args.output:
        output = Path(args.output)
    elif len(sources) == 1:
        output = Path.cwd() / f"{sources[0].stem}-legacy.pdf"
    else:
        output = Path.cwd() / "legacy.pdf"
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
        chosen = None if args.format == "auto" else args.format
        vault = load_exports(sources, fmt=chosen)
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
        quoted = " ".join(shlex.quote(str(path)) for path in sources)
        print(f"  shred -u {quoted} {shlex.quote(str(output))}")
    return 0


def _parser() -> argparse.ArgumentParser:
    prog = _prog_name()
    parser = argparse.ArgumentParser(
        prog=prog,
        description=(
            "Turn an unencrypted password-manager export into a compact paper "
            "document for a legacy envelope. Reads Bitwarden, 1Password, LastPass, "
            "Dashlane, Keeper, NordPass, Proton Pass, KeePass, RoboForm, Enpass, "
            "Apple Passwords, and the browser password stores. Writes a PDF. "
            "Nothing is sent over the network. There is no telemetry. "
            "legacy-print and bw-legacy-print are the same command."
        ),
        epilog=(
            "examples:\n"
            "  legacy-print export.json -o legacy.pdf\n"
            "  legacy-print export.1pux -o legacy.pdf --owner \"Brad\" --html legacy.html\n"
            "  legacy-print chrome.csv 1password.1pux -o legacy.pdf\n"
            "  legacy-print passwords.csv --format edge -o legacy.pdf\n"
            "  legacy-print export.json -o legacy.pdf --exclude-folder Work --exclude-name 'temp-*'\n"
            f"\nformats:\n  auto, {FORMAT_LIST}\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "files",
        nargs="+",
        help="Unencrypted export files. Several files are merged into one document.",
    )
    parser.add_argument(
        "--format",
        default="auto",
        help=(
            "Which program the file came from, if it cannot be recognised. "
            f"Default: auto. One of: auto, {FORMAT_LIST}."
        ),
    )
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
    parser.add_argument("--version", action="version", version=f"{prog} {__version__}")
    return parser


def _prog_name() -> str:
    stem = Path(sys.argv[0]).stem
    if stem in {"legacy-print", "bw-legacy-print"}:
        return stem
    return "legacy-print"


if __name__ == "__main__":
    raise SystemExit(main())
