import io
import json
from pathlib import Path

from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from dqg_newsletter import progress
from dqg_newsletter.config import Config, TitleConfig


def load_layout_json(path: Path) -> list[list[dict]]:
    return json.loads(Path(path).read_text())


def embed_image(c: canvas.Canvas, placed: dict, source_dir: Path, dpi: float, page_height: float) -> None:
    source_path = Path(source_dir) / Path(placed["path"]).name
    target_px_width = max(1, round(placed["width"] / 72 * dpi))
    target_px_height = max(1, round(placed["height"] / 72 * dpi))

    with Image.open(source_path) as img:
        resized = img.resize((target_px_width, target_px_height), Image.LANCZOS)
        buffer = io.BytesIO()
        resized.convert("RGB").save(buffer, format="JPEG", quality=90)
        buffer.seek(0)
        reader = ImageReader(buffer)

    pdf_y = page_height - placed["y"] - placed["height"]
    c.drawImage(reader, placed["x"], pdf_y, width=placed["width"], height=placed["height"])


def draw_title_block(c: canvas.Canvas, title: TitleConfig, page_height: float) -> None:
    margin = 24
    top_y = page_height - margin

    c.setFont("Helvetica-Bold", 20)
    c.drawString(margin, top_y - 24, title.heading)

    c.setFont("Helvetica", 12)
    c.drawString(margin, top_y - 44, title.byline)

    link_font = "Helvetica"
    link_size = 10
    c.setFont(link_font, link_size)
    c.drawString(margin, top_y - 70, "All photos can be found here:")

    if title.link_text:
        c.setFillColorRGB(0, 0, 1)
        c.drawString(margin, top_y - 86, title.link_text)
        if title.link_url:
            text_width = c.stringWidth(title.link_text, link_font, link_size)
            c.linkURL(
                title.link_url,
                (margin, top_y - 90, margin + text_width, top_y - 78),
                relative=0,
                thickness=0,
            )
        c.setFillColorRGB(0, 0, 0)


def render_pdf(layout_path: Path, source_dir: Path, config: Config, out_path: Path) -> None:
    pages = load_layout_json(layout_path)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    page_width = config.layout.page_width
    page_height = config.layout.page_height
    c = canvas.Canvas(str(out_path), pagesize=(page_width, page_height))

    total_images = sum(len(page) for page in pages)
    progress.stage(f"Rendering {len(pages)} page(s), {total_images} image(s)")

    embedded = 0
    for page_index, page in enumerate(pages):
        if page_index == 0:
            draw_title_block(c, config.title, page_height)
        for placed in page:
            progress.item(Path(placed["path"]).name)
            embed_image(c, placed, source_dir, config.layout.embed_dpi, page_height)
            embedded += 1
        c.showPage()

    if total_images:
        progress.done(embedded)

    c.save()
