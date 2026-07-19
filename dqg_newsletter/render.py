import io
import json
from pathlib import Path

from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from dqg_newsletter.config import Config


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


def render_pdf(layout_path: Path, source_dir: Path, config: Config, out_path: Path) -> None:
    pages = load_layout_json(layout_path)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    page_width = config.layout.page_width
    page_height = config.layout.page_height
    c = canvas.Canvas(str(out_path), pagesize=(page_width, page_height))

    for page in pages:
        for placed in page:
            embed_image(c, placed, source_dir, config.layout.embed_dpi, page_height)
        c.showPage()

    c.save()
