import json
from PIL import Image
from pypdf import PdfReader
from dqg_newsletter.config import Config, TitleConfig, LayoutConfig, BurstConfig, SelectionConfig
from dqg_newsletter.render import load_layout_json, render_pdf, draw_title_block


def _config():
    return Config(
        TitleConfig(heading="", byline="", link_text="", link_url="",
                    reserved_box_width=380, reserved_box_height=220),
        LayoutConfig(page_width=612, page_height=792, margin=24, padding=6,
                     row_height_min=130, row_height_target=200, row_height_max=260, embed_dpi=144),
        BurstConfig(),
        SelectionConfig(text_detection=False),
    )


def test_load_layout_json_round_trips(tmp_path):
    layout_path = tmp_path / "layout.json"
    data = [[{"path": "a.jpg", "x": 24, "y": 24, "width": 100, "height": 75}]]
    layout_path.write_text(json.dumps(data))

    loaded = load_layout_json(layout_path)

    assert loaded == data


def test_render_pdf_creates_page_per_layout_page(tmp_path):
    source_dir = tmp_path / "selected"
    source_dir.mkdir()
    Image.new("RGB", (400, 300), (200, 50, 50)).save(source_dir / "a.jpg", format="JPEG")
    Image.new("RGB", (400, 300), (50, 200, 50)).save(source_dir / "b.jpg", format="JPEG")

    layout_path = tmp_path / "layout.json"
    layout_path.write_text(json.dumps([
        [{"path": "a.jpg", "x": 24, "y": 24, "width": 200, "height": 150}],
        [{"path": "b.jpg", "x": 24, "y": 24, "width": 200, "height": 150}],
    ]))

    out_path = tmp_path / "out.pdf"
    render_pdf(layout_path, source_dir, _config(), out_path)

    assert out_path.exists()
    reader = PdfReader(str(out_path))
    assert len(reader.pages) == 2


def test_draw_title_block_does_not_raise(tmp_path):
    from reportlab.pdfgen import canvas as rl_canvas

    out_path = tmp_path / "title.pdf"
    c = rl_canvas.Canvas(str(out_path), pagesize=(612, 792))
    title = TitleConfig(heading="May Meeting Photos", byline="Emanda Johnson",
                         link_text="May 2026 Meeting Photos", link_url="https://example.com",
                         reserved_box_width=380, reserved_box_height=220)

    draw_title_block(c, title, page_height=792)
    c.showPage()
    c.save()

    assert out_path.exists() and out_path.stat().st_size > 0


def test_render_pdf_draws_title_block_on_page_one_only(tmp_path):
    source_dir = tmp_path / "selected"
    source_dir.mkdir()
    Image.new("RGB", (400, 300), (200, 50, 50)).save(source_dir / "a.jpg", format="JPEG")

    layout_path = tmp_path / "layout.json"
    layout_path.write_text(json.dumps([
        [{"path": "a.jpg", "x": 24, "y": 250, "width": 200, "height": 150}],
        [{"path": "a.jpg", "x": 24, "y": 24, "width": 200, "height": 150}],
    ]))

    config = _config()
    config.title.heading = "May Meeting Photos"
    out_path = tmp_path / "out.pdf"

    render_pdf(layout_path, source_dir, config, out_path)

    reader = PdfReader(str(out_path))
    assert "May Meeting Photos" in reader.pages[0].extract_text()
    assert "May Meeting Photos" not in reader.pages[1].extract_text()
