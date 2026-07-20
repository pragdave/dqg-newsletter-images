import pytest
from dqg_newsletter.layout import justify_rows, compute_row_height


def test_justify_rows_groups_images_by_target_width():
    # Three 400x300 (4:3, ar=1.333) images at target height 200 -> each ~267pt wide.
    # Content width 612-2*24=564. Two images ~534pt (under 564+padding), three ~801pt (over).
    images = [(f"img{i}.jpg", 4 / 3) for i in range(3)]
    rows = justify_rows(images, content_width=564, padding=6, target_height=200)

    assert len(rows) == 2
    assert len(rows[0]) == 2
    assert len(rows[1]) == 1


def test_compute_row_height_stretches_row_to_exact_width():
    row = [("a.jpg", 4 / 3), ("b.jpg", 4 / 3)]
    height = compute_row_height(row, content_width=564, padding=6, row_min=130, row_max=260,
                                 target_height=200, stretch=True)

    total_width = sum(ar * height for _, ar in row) + 6 * (len(row) - 1)
    assert abs(total_width - 564) < 0.01
    assert 130 <= height <= 260


def test_compute_row_height_clamps_to_max():
    # A single very wide (small aspect-sum) row would need a huge height to fill width;
    # clamp to row_max instead.
    row = [("a.jpg", 0.2)]
    height = compute_row_height(row, content_width=564, padding=6, row_min=130, row_max=260,
                                 target_height=200, stretch=True)
    assert height == 260


def test_compute_row_height_unstretched_uses_target():
    row = [("a.jpg", 4 / 3)]
    height = compute_row_height(row, content_width=564, padding=6, row_min=130, row_max=260,
                                 target_height=200, stretch=False)
    assert height == 200


def test_compute_row_height_raises_on_empty_row():
    with pytest.raises(ValueError, match="compute_row_height requires a non-empty row"):
        compute_row_height([], content_width=564, padding=6, row_min=130, row_max=260,
                           target_height=200, stretch=True)


import json
from PIL import Image
from dqg_newsletter.config import Config, TitleConfig, LayoutConfig, BurstConfig, SelectionConfig
from dqg_newsletter.layout import compute_layout, write_layout_json, run_layout


def _make_config(**layout_overrides):
    layout = LayoutConfig(
        page_width=612, page_height=792, margin=24, padding=6,
        row_height_min=130, row_height_target=200, row_height_max=260,
        embed_dpi=144,
    )
    for key, value in layout_overrides.items():
        setattr(layout, key, value)
    title = TitleConfig(reserved_box_width=380, reserved_box_height=220)
    return Config(title, layout, BurstConfig(), SelectionConfig(text_detection=False))


def test_compute_layout_places_every_image_exactly_once(tmp_path):
    # Create images with varied aspect ratios to catch reordering bugs.
    # If all images were identical, a reordering could accidentally pass the test.
    aspect_ratios = [
        (1920, 1080),  # 16:9 wide
        (1080, 1920),  # 9:16 tall
        (400, 400),    # 1:1 square
        (600, 400),    # 3:2 landscape
        (400, 600),    # 2:3 portrait
    ]
    paths = []
    for i, (width, height) in enumerate(aspect_ratios):
        p = tmp_path / f"img{i}.jpg"
        Image.new("RGB", (width, height)).save(p, format="JPEG")
        paths.append(p)

    pages = compute_layout(paths, _make_config())

    # Assert exact sequence order preservation, not just set equality.
    # The algorithm must place images in the same order as the input.
    placed_paths = [placed.path for page in pages for placed in page]
    assert placed_paths == [str(p) for p in paths]


def test_compute_layout_reserves_top_left_box_on_page_one(tmp_path):
    paths = []
    for i in range(3):
        p = tmp_path / f"img{i}.jpg"
        Image.new("RGB", (400, 300)).save(p, format="JPEG")
        paths.append(p)

    pages = compute_layout(paths, _make_config())

    first_row_images = [placed for placed in pages[0] if placed.y < 220]
    for placed in first_row_images:
        assert placed.x >= 380 - 0.01


def test_compute_layout_band_row_height_stays_within_reserved_band(tmp_path):
    # A tall (portrait) image next to the title box would naturally want a
    # row height near row_height_max, far taller than the reserved band --
    # it must be clamped to fit within the band instead of running past it
    # and leaving a gap in the title column below the text.
    paths = []
    for i in range(6):
        p = tmp_path / f"img{i}.jpg"
        Image.new("RGB", (300, 500)).save(p, format="JPEG")  # portrait, tall
        paths.append(p)

    layout = LayoutConfig(
        page_width=612, page_height=792, margin=24, padding=6,
        row_height_min=130, row_height_target=200, row_height_max=260,
        embed_dpi=96,
    )
    title = TitleConfig(reserved_box_width=180, reserved_box_height=150)
    config = Config(title, layout, BurstConfig(), SelectionConfig(text_detection=False))

    pages = compute_layout(paths, config)

    band_images = [placed for placed in pages[0] if placed.y < title.reserved_box_height]
    assert band_images
    for placed in band_images:
        assert placed.height <= title.reserved_box_height + 0.01


def test_compute_layout_overflows_to_new_page(tmp_path):
    # Enough images at a large min row height to force a second page.
    paths = []
    for i in range(20):
        p = tmp_path / f"img{i}.jpg"
        Image.new("RGB", (400, 300)).save(p, format="JPEG")
        paths.append(p)

    pages = compute_layout(paths, _make_config(row_height_min=200, row_height_target=200, row_height_max=200))

    assert len(pages) > 1


def test_compute_layout_shrinks_rows_to_reduce_bottom_whitespace(tmp_path):
    # Wide (2:1) images only fit one per row at target_height=200 (clamped to
    # row_max=260), so two rows leave ~28% of the page empty even though 18
    # more images are waiting. Shrinking toward row_height_min lets two such
    # images share a row, driving the natural (unclamped) row height down and
    # pulling several more rows onto the page.
    paths = []
    for i in range(20):
        p = tmp_path / f"img{i}.jpg"
        Image.new("RGB", (800, 400)).save(p, format="JPEG")
        paths.append(p)

    layout = LayoutConfig(
        page_width=612, page_height=792, margin=24, padding=6,
        row_height_min=130, row_height_target=200, row_height_max=260,
        embed_dpi=144, max_bottom_whitespace_fraction=0.25,
    )
    title = TitleConfig(reserved_box_width=0, reserved_box_height=0)
    config = Config(title, layout, BurstConfig(), SelectionConfig(text_detection=False))

    pages = compute_layout(paths, config)

    content_height = layout.page_height - 2 * layout.margin
    page_one_bottom = max(placed.y + placed.height for placed in pages[0])
    whitespace_fraction = (content_height - (page_one_bottom - layout.margin)) / content_height

    assert len(pages[0]) > 2
    assert whitespace_fraction <= layout.max_bottom_whitespace_fraction


def test_write_and_run_layout_round_trip(tmp_path):
    input_dir = tmp_path / "selected"
    input_dir.mkdir()
    for i in range(3):
        Image.new("RGB", (400, 300)).save(input_dir / f"img{i}.jpg", format="JPEG")

    out_path = tmp_path / "layout.json"
    pages = run_layout(input_dir, out_path, _make_config())

    assert out_path.exists()
    data = json.loads(out_path.read_text())
    assert len(data) == len(pages)
    assert "path" in data[0][0]
    assert "x" in data[0][0] and "width" in data[0][0]
