import argparse
import subprocess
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
        sub.add_argument("input_dir")
        sub.add_argument("--config", default="config.yaml")

    for name in ("select", "layout", "render"):
        sub = subparsers.add_parser(name)
        sub.add_argument("--config", default="config.yaml")

    return parser


def prompt_for_drive_link(folder: Path) -> str | None:
    print()
    print("I'm about to open a Finder window containing the converted JPEG images.")
    print("Please upload them to a Google Drive folder, then copy the share link and paste it below.")
    print()
    subprocess.run(["open", str(folder)])
    url = input("Google Drive share link (leave blank to skip): ").strip()
    return url or None


def _do_convert(input_dir: str) -> None:
    progress.stage(f"Converting HEIC images from {input_dir}")
    outputs = convert_heic_dir(Path(input_dir), paths.CONVERTED_DIR)

    if outputs:
        url = prompt_for_drive_link(paths.CONVERTED_DIR)
        if url:
            paths.LINK_URL_FILE.parent.mkdir(parents=True, exist_ok=True)
            paths.LINK_URL_FILE.write_text(url)


def _do_select(config) -> None:
    run_select(paths.CONVERTED_DIR, paths.SELECTED_DIR, paths.MANIFEST_JSON, config)


def _do_layout(config) -> None:
    progress.stage("Computing page layout")
    run_layout(paths.SELECTED_DIR, paths.LAYOUT_JSON, config)


def _do_render(config) -> None:
    if paths.LINK_URL_FILE.exists():
        config.title.link_url = paths.LINK_URL_FILE.read_text().strip()
    render_pdf(paths.LAYOUT_JSON, paths.SELECTED_DIR, config, paths.OUTPUT_PDF)


def main(argv: list[str] | None = None) -> int:
    progress.stage("Checking external dependencies")
    ensure_external_dependencies()

    parser = build_parser()
    args = parser.parse_args(argv)
    config = load_config(Path(args.config))

    if args.command == "run":
        _do_convert(args.input_dir)
        _do_select(config)
        _do_layout(config)
        _do_render(config)
    elif args.command == "convert":
        _do_convert(args.input_dir)
    elif args.command == "select":
        _do_select(config)
    elif args.command == "layout":
        _do_layout(config)
    elif args.command == "render":
        _do_render(config)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
