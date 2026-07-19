from pathlib import Path

WORK_DIR = Path("work")
CONVERTED_DIR = WORK_DIR / "01_converted"
SELECTED_DIR = WORK_DIR / "02_selected"
MANIFEST_JSON = SELECTED_DIR / "manifest.json"
LAYOUT_JSON = WORK_DIR / "03_layout.json"

OUTPUT_DIR = Path("output")
OUTPUT_PDF = OUTPUT_DIR / "newsletter.pdf"
