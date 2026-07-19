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
