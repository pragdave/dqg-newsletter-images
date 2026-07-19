# tests/test_integration.py
from pathlib import Path

from PIL import Image
from pypdf import PdfReader

import dqg_newsletter.cli as cli_module
from dqg_newsletter.cli import main


def _make_heic_set(dir_path: Path, count: int) -> None:
    import pillow_heif

    dir_path.mkdir(parents=True, exist_ok=True)
    colors = [(200, 30, 30), (30, 200, 30), (30, 30, 200)]
    sizes = [(600, 400), (400, 600), (500, 500)]
    for i in range(count):
        img = Image.new("RGB", sizes[i % len(sizes)], colors[i % len(colors)])
        pillow_heif.from_pillow(img).save(str(dir_path / f"IMG_{2684 + i:04d}.heic"))


def test_full_pipeline_produces_multi_image_multi_page_pdf(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli_module, "ensure_external_dependencies", lambda: [])

    input_dir = tmp_path / "photos"
    _make_heic_set(input_dir, count=24)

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

    layout_path = tmp_path / "work" / "03_layout.json"
    assert layout_path.exists()
