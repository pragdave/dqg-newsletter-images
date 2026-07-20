from pathlib import Path

import pillow_heif
from PIL import Image, ImageOps

from dqg_newsletter import progress

pillow_heif.register_heif_opener()


def convert_heic_dir(input_dir: Path, output_dir: Path) -> list[Path]:
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    sources = sorted(
        [p for p in input_dir.iterdir() if p.suffix.lower() == ".heic"],
        key=lambda p: p.name.lower(),
    )

    # Clear only files that no longer correspond to a source .heic (leftovers
    # from a previous run over a different input folder) -- files matching a
    # current source are left alone so the up-to-date check below can reuse
    # them.
    expected_names = {src.stem + ".jpg" for src in sources}
    for f in output_dir.iterdir():
        if f.is_file() and f.name not in expected_names:
            f.unlink()

    outputs = []
    for src in sources:
        dest = output_dir / (src.stem + ".jpg")
        if dest.exists() and dest.stat().st_mtime > src.stat().st_mtime:
            outputs.append(dest)
            continue

        progress.item(src.name)
        img = Image.open(src)
        img = ImageOps.exif_transpose(img)
        img = img.convert("RGB")
        img.save(dest, format="JPEG", quality=95)
        outputs.append(dest)

    if sources:
        progress.done(len(outputs))

    return outputs
