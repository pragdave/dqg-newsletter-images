from pathlib import Path

import pillow_heif
from PIL import Image, ImageOps

from dqg_newsletter import progress

pillow_heif.register_heif_opener()


def convert_heic_dir(input_dir: Path, output_dir: Path) -> list[Path]:
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists():
        for f in output_dir.iterdir():
            if f.is_file():
                f.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    sources = sorted(
        [p for p in input_dir.iterdir() if p.suffix.lower() == ".heic"],
        key=lambda p: p.name.lower(),
    )

    outputs = []
    for src in sources:
        progress.item(src.name)
        img = Image.open(src)
        img = ImageOps.exif_transpose(img)
        img = img.convert("RGB")
        dest = output_dir / (src.stem + ".jpg")
        img.save(dest, format="JPEG", quality=95)
        outputs.append(dest)

    if sources:
        progress.done(len(outputs))

    return outputs
