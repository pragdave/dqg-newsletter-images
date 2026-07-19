import argparse
from pathlib import Path

from dqg_newsletter import paths, progress
from dqg_newsletter.bootstrap import ensure_external_dependencies
from dqg_newsletter.config import load_config
from dqg_newsletter.convert import convert_heic_dir
from dqg_newsletter.layout import run_layout
from dqg_newsletter.render import render_pdf
from dqg_newsletter.select import run_select


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dqg-newsletter")
    subparsers = parser.add_subparsers(dest="command", required=True)

    for name in ("run", "convert"):
        sub = subparsers.add_parser(name)
        sub.add_argument("--input", required=True)
        sub.add_argument("--config", required=True)

    for name in ("select", "layout", "render"):
        sub = subparsers.add_parser(name)
        sub.add_argument("--config", required=True)

    return parser


def _do_convert(input_dir: str) -> None:
    progress.stage(f"Converting HEIC images from {input_dir}")
    convert_heic_dir(Path(input_dir), paths.CONVERTED_DIR)


def _do_select(config) -> None:
    run_select(paths.CONVERTED_DIR, paths.SELECTED_DIR, paths.MANIFEST_JSON, config)


def _do_layout(config) -> None:
    progress.stage("Computing page layout")
    run_layout(paths.SELECTED_DIR, paths.LAYOUT_JSON, config)


def _do_render(config) -> None:
    render_pdf(paths.LAYOUT_JSON, paths.SELECTED_DIR, config, paths.OUTPUT_PDF)


def main(argv: list[str] | None = None) -> int:
    progress.stage("Checking external dependencies")
    ensure_external_dependencies()

    parser = build_parser()
    args = parser.parse_args(argv)
    config = load_config(Path(args.config))

    if args.command == "run":
        _do_convert(args.input)
        _do_select(config)
        _do_layout(config)
        _do_render(config)
    elif args.command == "convert":
        _do_convert(args.input)
    elif args.command == "select":
        _do_select(config)
    elif args.command == "layout":
        _do_layout(config)
    elif args.command == "render":
        _do_render(config)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
