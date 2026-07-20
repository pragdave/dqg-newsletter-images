from dataclasses import dataclass
from pathlib import Path

from PIL import Image


@dataclass
class PlacedImage:
    path: str
    x: float
    y: float
    width: float
    height: float


def get_aspect_ratio(path: Path) -> float:
    with Image.open(path) as img:
        width, height = img.size
    return width / height


def justify_rows(
    images: list[tuple], content_width: float, padding: float, target_height: float
) -> list[list[tuple]]:
    rows: list[list[tuple]] = []
    current: list[tuple] = []
    current_width = 0.0

    for item in images:
        _, aspect_ratio = item
        image_width = target_height * aspect_ratio
        added_width = image_width if not current else image_width + padding

        if current and current_width + added_width > content_width:
            rows.append(current)
            current = [item]
            current_width = image_width
        else:
            current.append(item)
            current_width += added_width

    if current:
        rows.append(current)

    return rows


def compute_row_height(
    row: list[tuple],
    content_width: float,
    padding: float,
    row_min: float,
    row_max: float,
    target_height: float,
    stretch: bool,
) -> float:
    if not row:
        raise ValueError("compute_row_height requires a non-empty row")

    if not stretch:
        return target_height

    sum_aspect = sum(ar for _, ar in row)
    total_padding = padding * (len(row) - 1)
    available_width = content_width - total_padding
    height = available_width / sum_aspect

    return max(row_min, min(row_max, height))


import json

from dqg_newsletter.config import Config


def _place_row(row, x_start, y, height, padding) -> list[PlacedImage]:
    placed = []
    x = x_start
    for path, aspect_ratio in row:
        width = height * aspect_ratio
        placed.append(PlacedImage(path=str(path), x=x, y=y, width=width, height=height))
        x += width + padding
    return placed


def _build_page(
    remaining: list[tuple], config: Config, is_first_page: bool, target_height: float
) -> tuple[list[PlacedImage], int, float]:
    lc = config.layout
    tc = config.title
    content_width = lc.page_width - 2 * lc.margin
    content_height = lc.page_height - 2 * lc.margin

    working = remaining
    placed: list[PlacedImage] = []
    y = lc.margin
    used_height = 0.0

    while working and used_height < content_height:
        in_reserved_band = is_first_page and (y - lc.margin) < tc.reserved_box_height
        row_width = (
            content_width - tc.reserved_box_width if in_reserved_band else content_width
        )
        x_start = lc.margin + (tc.reserved_box_width if in_reserved_band else 0)

        # A row that starts inside the reserved band gets the narrowed width
        # for its whole height, so cap that height to what's left in the
        # band -- otherwise the row can run well past the title text,
        # leaving a gap in the title column below it.
        row_max = lc.row_height_max
        if in_reserved_band:
            remaining_band_height = tc.reserved_box_height - (y - lc.margin)
            row_max = max(lc.row_height_min, min(lc.row_height_max, remaining_band_height))

        rows = justify_rows(working, row_width, lc.padding, target_height)
        row = rows[0]
        is_last_row_overall = len(row) == len(working)
        height = compute_row_height(
            row, row_width, lc.padding, lc.row_height_min, row_max,
            target_height, stretch=not is_last_row_overall,
        )

        if used_height + height > content_height and placed:
            break  # this row doesn't fit; start a new page

        placed_row = _place_row(row, x_start, y, height, lc.padding)
        placed.extend(placed_row)
        working = working[len(row):]

        y += height + lc.padding
        used_height += height + lc.padding

    consumed = len(remaining) - len(working)
    return placed, consumed, used_height


def compute_layout(image_paths: list[Path], config: Config) -> list[list[PlacedImage]]:
    lc = config.layout
    content_height = lc.page_height - 2 * lc.margin

    images_with_ratio = [(p, get_aspect_ratio(p)) for p in image_paths]

    pages: list[list[PlacedImage]] = []
    remaining = images_with_ratio
    page_index = 0

    while remaining:
        is_first_page = page_index == 0

        placed, consumed, used_height = _build_page(
            remaining, config, is_first_page, lc.row_height_target
        )
        whitespace_fraction = (content_height - used_height) / content_height

        # If a lot of the page is left empty and there are more images to place,
        # retry with progressively shorter rows so an extra row can fit.
        target_height = lc.row_height_target
        while (
            whitespace_fraction > lc.max_bottom_whitespace_fraction
            and consumed < len(remaining)
            and target_height > lc.row_height_min
        ):
            target_height = max(lc.row_height_min, target_height - 10)
            candidate_placed, candidate_consumed, candidate_used_height = _build_page(
                remaining, config, is_first_page, target_height
            )
            candidate_whitespace_fraction = (
                content_height - candidate_used_height
            ) / content_height

            if candidate_consumed > consumed or candidate_whitespace_fraction < whitespace_fraction:
                placed, consumed, used_height = candidate_placed, candidate_consumed, candidate_used_height
                whitespace_fraction = candidate_whitespace_fraction

        pages.append(placed)
        remaining = remaining[consumed:]
        page_index += 1

    return pages


def write_layout_json(pages: list[list[PlacedImage]], out_path: Path) -> None:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    data = [
        [{"path": p.path, "x": p.x, "y": p.y, "width": p.width, "height": p.height} for p in page]
        for page in pages
    ]
    out_path.write_text(json.dumps(data, indent=2))


def run_layout(input_dir: Path, out_path: Path, config: Config) -> list[list[PlacedImage]]:
    input_dir = Path(input_dir)
    image_paths = sorted(input_dir.glob("*.jpg"), key=lambda p: p.name.lower())
    pages = compute_layout(image_paths, config)
    write_layout_json(pages, out_path)
    return pages
