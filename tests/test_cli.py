from pathlib import Path
from PIL import Image
from pypdf import PdfReader

import dqg_newsletter.cli as cli_module
from dqg_newsletter.cli import main


def test_run_executes_full_pipeline(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli_module, "ensure_external_dependencies", lambda: [])

    input_dir = tmp_path / "photos"
    input_dir.mkdir()
    for i in range(3):
        img = Image.new("RGB", (400, 300), (10 * i, 50, 50))
        heif_file = __import__("pillow_heif").from_pillow(img)
        heif_file.save(str(input_dir / f"IMG_{i:04d}.heic"))

    config_path = tmp_path / "config.yaml"
    config_path.write_text("""
title:
  heading: "Test Meeting Photos"
  byline: "Tester"
  link_text: "link"
  link_url: "https://example.com"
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
    assert out_pdf.exists()
    reader = PdfReader(str(out_pdf))
    assert len(reader.pages) >= 1
    assert "Test Meeting Photos" in reader.pages[0].extract_text()


def test_individual_steps_can_run_independently(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli_module, "ensure_external_dependencies", lambda: [])

    input_dir = tmp_path / "photos"
    input_dir.mkdir()
    img = Image.new("RGB", (400, 300), (10, 50, 50))
    heif_file = __import__("pillow_heif").from_pillow(img)
    heif_file.save(str(input_dir / "IMG_0000.heic"))

    config_path = tmp_path / "config.yaml"
    config_path.write_text("""
title: {heading: "T", byline: "", link_text: "", link_url: "", reserved_box_width: 380, reserved_box_height: 220}
layout: {page_width: 612, page_height: 792, margin: 24, padding: 6, row_height_min: 130, row_height_target: 200, row_height_max: 260, embed_dpi: 144}
burst: {hash_distance_threshold: 8}
selection: {text_detection: false, text_word_count_threshold: 5}
""")

    assert main(["convert", "--input", str(input_dir), "--config", str(config_path)]) == 0
    assert (tmp_path / "work" / "01_converted" / "IMG_0000.jpg").exists()

    assert main(["select", "--config", str(config_path)]) == 0
    assert (tmp_path / "work" / "02_selected" / "manifest.json").exists()

    assert main(["layout", "--config", str(config_path)]) == 0
    assert (tmp_path / "work" / "03_layout.json").exists()

    assert main(["render", "--config", str(config_path)]) == 0
    assert (tmp_path / "output" / "newsletter.pdf").exists()
