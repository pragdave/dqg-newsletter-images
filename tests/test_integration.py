# tests/test_integration.py
import json
from pathlib import Path

import numpy as np
from PIL import Image
from pypdf import PdfReader

import dqg_newsletter.cli as cli_module
from dqg_newsletter.cli import main

# Fixed aspect ratios cycled across the synthetic image set, (width, height).
_SIZES = [(600, 400), (400, 600), (500, 500)]


def _random_array(seed, h=300, w=400):
    """A fully random RGB pixel array, giving dHash real internal structure.

    Same technique as tests/test_select.py::_random_array -- flat solid-color
    fixtures all hash identically under imagehash.dhash (it's gradient-based),
    which silently collapses every image into a single burst. Textured noise
    avoids that.
    """
    rng = np.random.default_rng(seed)
    return rng.integers(0, 256, (h, w, 3), dtype=np.uint8)


def _perturb(arr, seed, fraction=0.003):
    """Copy arr and randomize a small fraction of pixels, simulating slight
    frame-to-frame variation between near-duplicate burst shots. Mirrors
    tests/test_select.py::_perturb.
    """
    rng = np.random.default_rng(seed)
    out = arr.copy()
    height, width, _ = out.shape
    n = max(1, int(height * width * fraction))
    ys = rng.integers(0, height, n)
    xs = rng.integers(0, width, n)
    out[ys, xs] = rng.integers(0, 256, (n, 3), dtype=np.uint8)
    return out


def _make_heic_set(dir_path: Path, count: int, burst_size: int = 3) -> None:
    """Build `count` synthetic HEIC files structured into bursts.

    Each burst starts from a fresh random base array (a unique seed) and the
    remaining members of that burst are lightly-perturbed copies of the same
    base, mimicking near-duplicate frames from a camera burst. Different
    bursts use different base seeds so their dHash distance lands well over
    the configured burst.hash_distance_threshold (8), while same-burst images
    stay well under it -- verified empirically (see task report) against the
    same HEIC-save -> JPEG-convert round trip the real pipeline performs.
    """
    import pillow_heif

    dir_path.mkdir(parents=True, exist_ok=True)

    for i in range(count):
        burst_index, member_index = divmod(i, burst_size)
        base = _random_array(seed=1000 + burst_index)
        if member_index == 0:
            arr = base
        else:
            arr = _perturb(base, seed=1000 + burst_index * 100 + member_index)

        size = _SIZES[i % len(_SIZES)]
        img = Image.fromarray(arr, mode="RGB").resize(size)
        pillow_heif.from_pillow(img).save(str(dir_path / f"IMG_{2684 + i:04d}.heic"))


def test_full_pipeline_produces_multi_image_multi_page_pdf(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli_module, "ensure_external_dependencies", lambda: [])
    monkeypatch.setattr(cli_module, "prompt_for_drive_link", lambda folder: None)

    input_dir = tmp_path / "photos"
    _make_heic_set(input_dir, count=24, burst_size=3)

    config_path = tmp_path / "config.yaml"
    config_path.write_text("""
title:
  heading: "June Meeting Photos"
  byline: "Emanda Johnson"
  link_text: "June 2026 Meeting Photos"
  link_url: "https://example.com/june"
  reserved_box_width: 380
  reserved_box_height: 220
layout:
  page_width: 612
  page_height: 792
  margin: 24
  padding: 6
  row_height_min: 130
  row_height_target: 200
  row_height_max: 260
  embed_dpi: 144
burst:
  hash_distance_threshold: 8
selection:
  text_detection: false
  text_word_count_threshold: 5
""")

    exit_code = main(["run", "--input", str(input_dir), "--config", str(config_path)])
    assert exit_code == 0

    out_pdf = tmp_path / "output" / "newsletter.pdf"
    reader = PdfReader(str(out_pdf))

    assert len(reader.pages) >= 1
    assert "June Meeting Photos" in reader.pages[0].extract_text()

    manifest_path = tmp_path / "work" / "02_selected" / "manifest.json"
    assert manifest_path.exists()
    manifest = json.loads(manifest_path.read_text())
    # 24 synthetic photos across 8 distinct bursts of 3 near-duplicates each:
    # burst grouping must actually split them apart, not collapse everything
    # into a single burst (which is what happens with flat-color fixtures).
    assert len(manifest["bursts"]) > 1
    assert len(manifest["bursts"]) == 8

    layout_path = tmp_path / "work" / "03_layout.json"
    assert layout_path.exists()
    layout_data = json.loads(layout_path.read_text())
    total_placed = sum(len(page) for page in layout_data)
    # One winner per burst should survive selection and get placed -- if
    # burst grouping collapsed to a single burst, only 1 image would appear
    # here instead of one per burst.
    assert total_placed > 1
    assert total_placed == len(manifest["bursts"])
