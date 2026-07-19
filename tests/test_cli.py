from pathlib import Path
from PIL import Image
from pypdf import PdfReader

import dqg_newsletter.cli as cli_module
from dqg_newsletter.cli import main


def test_run_executes_full_pipeline(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli_module, "ensure_external_dependencies", lambda: [])
    monkeypatch.setattr(cli_module, "prompt_for_drive_link", lambda folder: None)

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
    monkeypatch.setattr(cli_module, "prompt_for_drive_link", lambda folder: None)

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


def test_do_convert_saves_prompted_drive_link(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli_module, "ensure_external_dependencies", lambda: [])

    prompted_folders = []

    def fake_prompt(folder):
        prompted_folders.append(folder)
        return "https://drive.google.com/drive/folders/example"

    monkeypatch.setattr(cli_module, "prompt_for_drive_link", fake_prompt)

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

    assert prompted_folders == [Path("work") / "01_converted"]
    link_file = tmp_path / "work" / "drive_link_url.txt"
    assert link_file.read_text() == "https://drive.google.com/drive/folders/example"


def test_do_convert_skips_prompt_when_no_images_converted(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli_module, "ensure_external_dependencies", lambda: [])

    prompted = []
    monkeypatch.setattr(cli_module, "prompt_for_drive_link", lambda folder: prompted.append(folder))

    input_dir = tmp_path / "photos"
    input_dir.mkdir()  # no HEIC files inside

    config_path = tmp_path / "config.yaml"
    config_path.write_text("""
title: {heading: "T", byline: "", link_text: "", link_url: "", reserved_box_width: 380, reserved_box_height: 220}
layout: {page_width: 612, page_height: 792, margin: 24, padding: 6, row_height_min: 130, row_height_target: 200, row_height_max: 260, embed_dpi: 144}
burst: {hash_distance_threshold: 8}
selection: {text_detection: false, text_word_count_threshold: 5}
""")

    assert main(["convert", "--input", str(input_dir), "--config", str(config_path)]) == 0

    assert prompted == []
    assert not (tmp_path / "work" / "drive_link_url.txt").exists()


def test_do_render_uses_saved_drive_link_over_config_default(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    from dqg_newsletter import paths
    from dqg_newsletter.config import BurstConfig, Config, LayoutConfig, SelectionConfig, TitleConfig

    selected_dir = paths.SELECTED_DIR
    selected_dir.mkdir(parents=True)
    Image.new("RGB", (400, 300), (10, 50, 50)).save(selected_dir / "a.jpg", format="JPEG")

    paths.LAYOUT_JSON.write_text(
        '[[{"path": "a.jpg", "x": 24, "y": 24, "width": 200, "height": 150}]]'
    )
    paths.WORK_DIR.mkdir(parents=True, exist_ok=True)
    paths.LINK_URL_FILE.write_text("https://drive.google.com/drive/folders/saved")

    config = Config(
        TitleConfig(heading="T", link_url="https://example.com/should-be-overridden",
                    reserved_box_width=380, reserved_box_height=220),
        LayoutConfig(page_width=612, page_height=792, margin=24, padding=6,
                     row_height_min=130, row_height_target=200, row_height_max=260, embed_dpi=144),
        BurstConfig(),
        SelectionConfig(text_detection=False),
    )

    cli_module._do_render(config)

    assert config.title.link_url == "https://drive.google.com/drive/folders/saved"
    assert (tmp_path / "output" / "newsletter.pdf").exists()
