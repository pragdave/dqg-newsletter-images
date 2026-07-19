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
