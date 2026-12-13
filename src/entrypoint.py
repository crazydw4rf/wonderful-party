import argparse
import sys

from .constants import SUPPORTED_LANGUAGES
from .extractor import extract_all_patches
from .motion import export_motion_templates, print_motion_status
from .patcher import apply_patches, build_binaries
from .progress import update_progress_and_badges
from .scenario_list import show_scenario_progress
from .utils import ensure_workspace_setup
from .validator import validate_all


def main():
    parser = argparse.ArgumentParser(
        description="Wonderful Party Translation CLI - Patch and Progress Tools",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # setup
    subparsers.add_parser("setup", help="Bootstrap workspace tools and extract game binaries")

    # extract
    extract_parser = subparsers.add_parser("extract", help="Extract/sync patch templates from scenario data")
    extract_parser.add_argument("lang", choices=list(SUPPORTED_LANGUAGES.keys()), help="Target language code")

    # validate
    val_parser = subparsers.add_parser("validate", help="Validate patch syntax, schema, and original text integrity")
    val_parser.add_argument("lang", nargs="?", choices=list(SUPPORTED_LANGUAGES.keys()), help="Language to validate")

    # apply
    apply_parser = subparsers.add_parser("apply", help="Apply patch files to staging workspace")
    apply_parser.add_argument("lang", choices=list(SUPPORTED_LANGUAGES.keys()), help="Target language code")

    # build
    build_parser = subparsers.add_parser("build", help="Build patched binaries (and optional rePatch zip)")
    build_parser.add_argument("lang", choices=list(SUPPORTED_LANGUAGES.keys()), help="Target language code")
    build_parser.add_argument("--repatch", action="store_true", help="Generate rePatch mod zip for PS Vita")
    build_parser.add_argument(
        "-j", "--jobs",
        type=int,
        default=None,
        help="Max concurrent scenario compile workers (default: auto up to 5)",
    )

    # progress
    subparsers.add_parser("progress", help="Calculate progress statistics and update Shields.io badges")

    # motion-export
    motion_export_parser = subparsers.add_parser(
        "motion-export",
        help="Export classified motion PNG templates and HTML previews for Photoshop editing",
    )
    motion_export_parser.add_argument(
        "--lang",
        choices=list(SUPPORTED_LANGUAGES.keys()),
        default="en",
        help="Language patch overlay to highlight in preview.html (default: en)",
    )

    # motion-status
    motion_status_parser = subparsers.add_parser(
        "motion-status",
        help="Show or sync motion UI sprite translation manifest (patches/{lang}/motion/manifest.json)",
    )
    motion_status_parser.add_argument(
        "lang",
        choices=list(SUPPORTED_LANGUAGES.keys()),
        help="Target language code",
    )
    motion_status_parser.add_argument(
        "--priority",
        choices=["high", "medium", "low"],
        default=None,
        help="Filter by priority tier",
    )
    motion_status_parser.add_argument(
        "--psb",
        default=None,
        help="Filter by PSB name (e.g. dialog.psb.m)",
    )
    motion_status_parser.add_argument(
        "--todo",
        action="store_true",
        help="List only untranslated sprites",
    )
    motion_status_parser.add_argument(
        "--sync",
        action="store_true",
        help="Sync/create patches/{lang}/motion/manifest.json from extracted PSBs before reporting",
    )
    motion_status_parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON for AI agents",
    )

    # motion-ocr
    motion_ocr_parser = subparsers.add_parser(
        "motion-ocr",
        help="Run RapidOCR on motion sprites to detect Japanese text and pixel bounding boxes (requires --extra ocr)",
    )
    motion_ocr_parser.add_argument(
        "lang",
        nargs="?",
        choices=list(SUPPORTED_LANGUAGES.keys()),
        default=None,
        help="Target language (required with --populate-manifest)",
    )
    motion_ocr_parser.add_argument(
        "--priority",
        choices=["high", "medium", "low"],
        default=None,
        help="Filter by priority tier",
    )
    motion_ocr_parser.add_argument(
        "--psb",
        default=None,
        help="Filter by PSB name (e.g. dialog.psb.m)",
    )
    motion_ocr_parser.add_argument(
        "--sprite",
        default=None,
        help="Filter by sprite icon ID (e.g. 0004)",
    )
    motion_ocr_parser.add_argument(
        "--image",
        default=None,
        help="Run OCR on a single PNG image path instead of template directories",
    )
    motion_ocr_parser.add_argument(
        "--save",
        action="store_true",
        help="Write ocr.json into workspace/motion_templates/<priority>/<psb>/<src_key>/",
    )
    motion_ocr_parser.add_argument(
        "--populate-manifest",
        action="store_true",
        help="Fill empty 'original' fields in patches/{lang}/motion/manifest.json for untranslated sprites",
    )
    motion_ocr_parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON",
    )

    # list
    list_parser = subparsers.add_parser(
        "list",
        aliases=["status"],
        help="List per-scenario translation progress with TUI/pager",
    )
    list_parser.add_argument(
        "lang",
        nargs="?",
        choices=list(SUPPORTED_LANGUAGES.keys()),
        help="Target language code (en or id). If omitted, displays both languages.",
    )
    list_parser.add_argument(
        "-s", "--search",
        default="",
        help="Filter scenarios by name, route, or keyword",
    )
    list_parser.add_argument(
        "--sort",
        choices=["name", "progress-desc", "progress-asc", "lines-desc"],
        default="name",
        help="Sort ordering (default: name)",
    )
    list_parser.add_argument(
        "--pager",
        action="store_true",
        help="Force display in system pager (less)",
    )
    list_parser.add_argument(
        "--plain",
        action="store_true",
        help="Force direct plain output without TUI or pager",
    )
    list_parser.add_argument(
        "--tui",
        action="store_true",
        help="Force interactive curses TUI mode",
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    if args.command == "setup":
        ensure_workspace_setup()

    elif args.command == "extract":
        extract_all_patches(args.lang)

    elif args.command == "validate":
        success = validate_all(args.lang)
        if not success:
            sys.exit(1)

    elif args.command == "apply":
        apply_patches(args.lang)

    elif args.command == "build":
        build_binaries(args.lang, repatch=args.repatch, jobs=args.jobs)

    elif args.command == "progress":
        update_progress_and_badges()

    elif args.command == "motion-export":
        export_motion_templates(lang=args.lang)

    elif args.command == "motion-status":
        print_motion_status(
            lang=args.lang,
            priority=args.priority,
            psb=args.psb,
            todo_only=args.todo,
            as_json=args.json,
            sync=args.sync,
        )

    elif args.command == "motion-ocr":
        from .motion_ocr import run_motion_ocr

        run_motion_ocr(
            lang=args.lang,
            priority=args.priority,
            psb=args.psb,
            sprite=args.sprite,
            image_path=args.image,
            save=args.save,
            populate_manifest=args.populate_manifest,
            as_json=args.json,
        )

    elif args.command in ("list", "status"):
        if args.plain:
            mode = "plain"
        elif args.pager:
            mode = "pager"
        elif args.tui:
            mode = "tui"
        else:
            mode = "auto"

        show_scenario_progress(
            lang=args.lang,
            search=args.search,
            sort=args.sort,
            mode=mode,
        )


if __name__ == "__main__":
    main()
