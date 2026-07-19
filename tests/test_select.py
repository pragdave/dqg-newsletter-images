import shutil

import numpy as np
import pytest
from PIL import Image, ImageFilter
from dqg_newsletter import select
from dqg_newsletter.config import SelectionConfig
from dqg_newsletter.select import (
    group_bursts,
    run_select,
    score_sharpness,
    score_image,
    select_winners,
)

IMAGE_SIZE = (400, 300)  # (width, height)


def _random_array(seed):
    """A fully random RGB pixel array, giving dHash real internal structure."""
    rng = np.random.default_rng(seed)
    width, height = IMAGE_SIZE
    return rng.integers(0, 256, (height, width, 3), dtype=np.uint8)


def _perturb(arr, seed, fraction=0.01):
    """Copy arr and randomize a small fraction of pixels, simulating slight
    frame-to-frame variation between near-duplicate burst shots."""
    rng = np.random.default_rng(seed)
    out = arr.copy()
    height, width, _ = out.shape
    n = int(height * width * fraction)
    ys = rng.integers(0, height, n)
    xs = rng.integers(0, width, n)
    out[ys, xs] = rng.integers(0, 256, (n, 3), dtype=np.uint8)
    return out


def _save(tmp_path, name, arr):
    path = tmp_path / name
    Image.fromarray(arr, mode="RGB").save(path, format="JPEG", quality=95)
    return path


def test_group_bursts_splits_on_large_hash_distance(tmp_path):
    # Three near-identical textured frames (same base, lightly perturbed),
    # then one frame generated from a completely different random array.
    base = _random_array(seed=42)
    arr_a = base
    arr_b = _perturb(base, seed=100)
    arr_c = _perturb(base, seed=200)
    arr_d = _random_array(seed=999)

    a = _save(tmp_path, "IMG_0001.jpg", arr_a)
    b = _save(tmp_path, "IMG_0002.jpg", arr_b)
    c = _save(tmp_path, "IMG_0003.jpg", arr_c)
    d = _save(tmp_path, "IMG_0004.jpg", arr_d)

    bursts = group_bursts([a, b, c, d], hash_threshold=8)

    assert bursts == [[a, b, c], [d]]


def _save_solid(tmp_path, name, size, color):
    """Save a solid-color image. Distinct from _save above, which takes a
    pixel array rather than a size/color pair."""
    img = Image.new("RGB", size, color)
    path = tmp_path / name
    img.save(path, format="JPEG")
    return path


def test_score_sharpness_prefers_sharper_image(tmp_path):
    sharp = tmp_path / "sharp.jpg"
    blurry = tmp_path / "blurry.jpg"

    img = Image.new("RGB", (400, 300))
    for x in range(0, 400, 10):
        for y in range(300):
            img.putpixel((x, y), (255, 255, 255))
    img.save(sharp, format="JPEG")
    img.filter(ImageFilter.GaussianBlur(8)).save(blurry, format="JPEG")

    assert score_sharpness(sharp) > score_sharpness(blurry)


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract not installed")
def test_score_image_uses_text_metric_when_text_present(tmp_path):
    from PIL import ImageDraw

    text_img = Image.new("RGB", (600, 200), (255, 255, 255))
    draw = ImageDraw.Draw(text_img)
    draw.text((10, 80), "Quilt Guild Meeting Notes Today", fill=(0, 0, 0))
    path = tmp_path / "slide.jpg"
    text_img.save(path, format="JPEG")

    config = SelectionConfig(text_detection=True, text_word_count_threshold=3)
    score, metric = score_image(path, config)

    assert metric == "text"


def test_select_winners_picks_highest_score_per_burst(tmp_path):
    a = _save_solid(tmp_path, "a.jpg", (400, 300), (10, 10, 10))
    b = _save_solid(tmp_path, "b.jpg", (400, 300), (10, 10, 10))
    c = _save_solid(tmp_path, "c.jpg", (400, 300), (10, 10, 10))

    winners, manifest = select_winners([[a, b], [c]], SelectionConfig(text_detection=False))

    assert len(winners) == 2  # one winner from burst [a, b], plus c
    assert manifest["bursts"][0]["members"] == [str(a), str(b)]
    assert manifest["bursts"][0]["winner"] in (str(a), str(b))
    assert manifest["bursts"][1]["winner"] == str(c)


def test_run_select_copies_winners_and_writes_manifest(tmp_path):
    input_dir = tmp_path / "in"
    input_dir.mkdir()
    _save_solid(input_dir, "IMG_0001.jpg", (400, 300), (10, 10, 10))
    _save_solid(input_dir, "IMG_0002.jpg", (400, 300), (10, 10, 10))
    output_dir = tmp_path / "out"
    manifest_path = output_dir / "manifest.json"

    from dqg_newsletter.config import Config, TitleConfig, LayoutConfig, BurstConfig
    config = Config(TitleConfig(), LayoutConfig(), BurstConfig(hash_distance_threshold=8),
                     SelectionConfig(text_detection=False))

    winners = run_select(input_dir, output_dir, manifest_path, config)

    assert len(winners) == 1
    assert winners[0].parent == output_dir
    assert manifest_path.exists()
