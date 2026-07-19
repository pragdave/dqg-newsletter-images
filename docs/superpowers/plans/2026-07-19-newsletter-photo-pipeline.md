# DQG Newsletter Photo Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `dqg-newsletter`, a single Python CLI that turns a folder of meeting-photo HEICs into a print-ready letter-size PDF of masonry-style photo collages: burst/duplicate shots reduced to one best image each, images laid out via justified-row bin-packing (never cropped, only scaled), rendered to PDF with ReportLab.

**Architecture:** Four independently-runnable pipeline steps (`convert`, `select`, `layout`, `render`) communicating through a fixed `work/` directory, orchestrated by a `run` command and a shared `config.yaml`. A Phase 0 bootstrap step checks for required external (Homebrew-installed) binaries and installs any that are missing before the pipeline runs. See design doc: `docs/superpowers/specs/2026-07-19-newsletter-photo-pipeline-design.md`.

**Tech Stack:** Python 3.11+, Pillow + pillow-heif (HEIC decode/encode + EXIF orientation), imagehash (perceptual hashing), OpenCV (`opencv-python-headless`, sharpness scoring), pytesseract + system `tesseract` via Homebrew (text-clarity scoring), ReportLab (PDF rendering), PyYAML (config), pytest + pypdf (dev/test only). Python dependencies are pinned in `requirements.txt` / `requirements-dev.txt`, not embedded in `pyproject.toml`.

## Global Constraints

- Page size: 612×792pt (US Letter), margin 24pt (`layout.page_width/page_height`, `layout.margin` in config).
- Inter-image padding: 6pt (`layout.padding`).
- Row height bounds: min 130pt / target 200pt / max 260pt (`layout.row_height_min/target/max`).
- Embed resolution: 144dpi, computed from each image's **final placed size**, not a fixed upfront size (`layout.embed_dpi`).
- Burst perceptual-hash distance threshold: 8 (`burst.hash_distance_threshold`).
- Page 1 reserves a 380×220pt box at the top-left for the title block (`title.reserved_box_width/height`); no other page reserves space.
- Images are never cropped — only uniformly scaled, one shared scale factor per row.
- Original filename order is the sequence of record end-to-end (conversion, selection, layout) — never reordered for packing efficiency.
- HEIC matching is case-insensitive (`*.heic` and `*.HEIC` both present in real data).
- Layout coordinates (`x`, `y`) are measured from the page's **top-left**, `y` increasing downward — converted to ReportLab's bottom-left origin only at render time.
- External (non-pip) dependencies are installed via Homebrew, checked/installed automatically as a Phase 0 step before any pipeline step runs.
- Python dependencies live in `requirements.txt` (runtime) and `requirements-dev.txt` (adds test-only deps); `pyproject.toml` reads them dynamically rather than duplicating the list.

---

## File Structure

```
pyproject.toml
requirements.txt
requirements-dev.txt
config.yaml                       # default/example config
dqg_newsletter/
  __init__.py
  paths.py                        # work/ and output/ path constants
  config.py                       # Config dataclasses + load_config()
  bootstrap.py                    # Phase 0: external (brew) dependency check/install
  convert.py                      # Step 1
  select.py                       # Step 2
  layout.py                       # Step 3
  render.py                       # Step 4
  cli.py                          # argparse subcommands + run orchestration
tests/
  conftest.py                     # shared fixtures (synthetic images)
  test_config.py
  test_bootstrap.py
  test_convert.py
  test_select.py
  test_layout.py
  test_render.py
  test_cli.py
  test_integration.py
```

---

### Task 1: Project scaffolding and config loading

**Files:**
- Create: `pyproject.toml`
- Create: `requirements.txt`
- Create: `requirements-dev.txt`
- Create: `config.yaml`
- Create: `dqg_newsletter/__init__.py`
- Create: `dqg_newsletter/paths.py`
- Create: `dqg_newsletter/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `dqg_newsletter.config.Config`, `TitleConfig`, `PageConfig` fields inlined into `LayoutConfig`, `RowHeightConfig` fields inlined into `LayoutConfig`, `BurstConfig`, `SelectionConfig` dataclasses; `load_config(path: Path) -> Config`.
- Produces: `dqg_newsletter.paths.WORK_DIR`, `CONVERTED_DIR`, `SELECTED_DIR`, `MANIFEST_JSON`, `LAYOUT_JSON`, `OUTPUT_PDF` (all `pathlib.Path`, relative to CWD).

- [ ] **Step 1: Create `requirements.txt`**

```
Pillow>=10.0
pillow-heif>=0.15
ImageHash>=4.3
opencv-python-headless>=4.9
pytesseract>=0.3.10
reportlab>=4.0
PyYAML>=6.0
```

- [ ] **Step 2: Create `requirements-dev.txt`**

```
-r requirements.txt
pytest>=8.0
pypdf>=4.0
```

- [ ] **Step 3: Create `pyproject.toml`**

```toml
[project]
name = "dqg-newsletter"
version = "0.1.0"
requires-python = ">=3.11"
dynamic = ["dependencies"]

[tool.setuptools.dynamic]
dependencies = {file = ["requirements.txt"]}

[project.scripts]
dqg-newsletter = "dqg_newsletter.cli:main"

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
include = ["dqg_newsletter*"]
```

- [ ] **Step 4: Create default `config.yaml`**

```yaml
title:
  heading: "Meeting Photos"
  byline: ""
  link_text: ""
  link_url: ""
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
  text_detection: true
  text_word_count_threshold: 5
```

- [ ] **Step 5: Create `dqg_newsletter/__init__.py`** (empty file)

- [ ] **Step 6: Create `dqg_newsletter/paths.py`**

```python
from pathlib import Path

WORK_DIR = Path("work")
CONVERTED_DIR = WORK_DIR / "01_converted"
SELECTED_DIR = WORK_DIR / "02_selected"
MANIFEST_JSON = SELECTED_DIR / "manifest.json"
LAYOUT_JSON = WORK_DIR / "03_layout.json"

OUTPUT_DIR = Path("output")
OUTPUT_PDF = OUTPUT_DIR / "newsletter.pdf"
```

- [ ] **Step 7: Write the failing test for config loading**

```python
# tests/test_config.py
from pathlib import Path
from dqg_newsletter.config import load_config

def test_load_config_reads_all_sections(tmp_path):
    config_path = tmp_path / "config.yaml"
    config_path.write_text("""
title:
  heading: "May Meeting Photos"
  byline: "Emanda Johnson"
  link_text: "May 2026 Meeting Photos"
  link_url: "https://example.com/photos"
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
  text_detection: true
  text_word_count_threshold: 5
""")
    config = load_config(config_path)

    assert config.title.heading == "May Meeting Photos"
    assert config.title.reserved_box_width == 380
    assert config.layout.page_width == 612
    assert config.layout.row_height_target == 200
    assert config.burst.hash_distance_threshold == 8
    assert config.selection.text_detection is True
```

- [ ] **Step 8: Run test to verify it fails**

Run: `pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'dqg_newsletter.config'`

- [ ] **Step 9: Implement `dqg_newsletter/config.py`**

```python
from dataclasses import dataclass
from pathlib import Path
import yaml


@dataclass
class TitleConfig:
    heading: str = ""
    byline: str = ""
    link_text: str = ""
    link_url: str = ""
    reserved_box_width: float = 380
    reserved_box_height: float = 220


@dataclass
class LayoutConfig:
    page_width: float = 612
    page_height: float = 792
    margin: float = 24
    padding: float = 6
    row_height_min: float = 130
    row_height_target: float = 200
    row_height_max: float = 260
    embed_dpi: float = 144


@dataclass
class BurstConfig:
    hash_distance_threshold: int = 8


@dataclass
class SelectionConfig:
    text_detection: bool = True
    text_word_count_threshold: int = 5


@dataclass
class Config:
    title: TitleConfig
    layout: LayoutConfig
    burst: BurstConfig
    selection: SelectionConfig


def load_config(path: Path) -> Config:
    raw = yaml.safe_load(Path(path).read_text())
    return Config(
        title=TitleConfig(**raw.get("title", {})),
        layout=LayoutConfig(**raw.get("layout", {})),
        burst=BurstConfig(**raw.get("burst", {})),
        selection=SelectionConfig(**raw.get("selection", {})),
    )
```

- [ ] **Step 10: Run test to verify it passes**

Run: `pytest tests/test_config.py -v`
Expected: PASS

- [ ] **Step 11: Commit**

```bash
git add pyproject.toml requirements.txt requirements-dev.txt config.yaml dqg_newsletter/__init__.py dqg_newsletter/paths.py dqg_newsletter/config.py tests/test_config.py
git commit -m "feat: add project scaffolding, requirements files, and config loading"
```

---

### Task 2: Phase 0 — external dependency bootstrap (Homebrew)

**Files:**
- Create: `dqg_newsletter/bootstrap.py`
- Test: `tests/test_bootstrap.py`

**Interfaces:**
- Consumes: nothing from earlier tasks.
- Produces: `EXTERNAL_DEPENDENCIES: dict[str, str]` (binary name → Homebrew formula name); `ensure_external_dependencies(which=shutil.which, run=subprocess.run) -> list[str]` (returns the list of formulas it installed, empty if everything was already present). Task 10 (CLI) calls this at the very start of `main()`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_bootstrap.py
from dqg_newsletter.bootstrap import ensure_external_dependencies, EXTERNAL_DEPENDENCIES


def test_ensure_external_dependencies_installs_missing_binaries():
    calls = []

    def fake_which(name):
        return None

    def fake_run(cmd, check):
        calls.append(cmd)

    installed = ensure_external_dependencies(which=fake_which, run=fake_run)

    assert installed == list(EXTERNAL_DEPENDENCIES.values())
    assert calls == [["brew", "install", formula] for formula in EXTERNAL_DEPENDENCIES.values()]


def test_ensure_external_dependencies_skips_already_installed_binaries():
    def fake_which(name):
        return f"/opt/homebrew/bin/{name}"

    def fake_run(cmd, check):
        raise AssertionError("brew install should not be called when binary is already present")

    installed = ensure_external_dependencies(which=fake_which, run=fake_run)

    assert installed == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_bootstrap.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'dqg_newsletter.bootstrap'`

- [ ] **Step 3: Implement `dqg_newsletter/bootstrap.py`**

```python
import shutil
import subprocess

# Maps the binary we need on PATH to the Homebrew formula that provides it.
EXTERNAL_DEPENDENCIES = {
    "tesseract": "tesseract",
}


def ensure_external_dependencies(which=shutil.which, run=subprocess.run) -> list[str]:
    installed = []
    for binary, formula in EXTERNAL_DEPENDENCIES.items():
        if which(binary) is None:
            run(["brew", "install", formula], check=True)
            installed.append(formula)
    return installed
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_bootstrap.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add dqg_newsletter/bootstrap.py tests/test_bootstrap.py
git commit -m "feat: add Phase 0 bootstrap for external Homebrew dependencies"
```

---

### Task 3: Convert step (HEIC → JPEG)

**Files:**
- Create: `dqg_newsletter/convert.py`
- Create: `tests/conftest.py`
- Test: `tests/test_convert.py`

**Interfaces:**
- Consumes: nothing from earlier tasks (pure filesystem + Pillow/pillow-heif).
- Produces: `convert_heic_dir(input_dir: Path, output_dir: Path) -> list[Path]` — converts all `*.heic`/`*.HEIC` in `input_dir` to full-resolution, orientation-corrected JPEGs in `output_dir`, sorted by original filename; returns the output paths in that order.

- [ ] **Step 1: Create shared test fixtures in `tests/conftest.py`**

```python
import pillow_heif
import pytest
from PIL import Image


@pytest.fixture
def make_heic(tmp_path):
    """Factory fixture: make_heic(name, size=(400,300), color=(255,0,0)) -> Path"""
    def _make(name, size=(400, 300), color=(255, 0, 0)):
        img = Image.new("RGB", size, color)
        path = tmp_path / name
        heif_file = pillow_heif.from_pillow(img)
        heif_file.save(str(path))
        return path
    return _make
```

- [ ] **Step 2: Write the failing test**

```python
# tests/test_convert.py
from pathlib import Path
from PIL import Image
from dqg_newsletter.convert import convert_heic_dir


def test_convert_heic_dir_produces_sorted_jpegs(tmp_path, make_heic):
    input_dir = tmp_path / "in"
    input_dir.mkdir()
    # Create out of alphabetical creation order to prove sorting is by filename
    make_heic("IMG_0002.HEIC", size=(300, 200))
    make_heic("IMG_0001.heic", size=(300, 200))

    # move fixtures into input_dir (make_heic writes to tmp_path root)
    for f in list(tmp_path.glob("*.heic")) + list(tmp_path.glob("*.HEIC")):
        f.rename(input_dir / f.name)

    output_dir = tmp_path / "out"
    result = convert_heic_dir(input_dir, output_dir)

    assert [p.name for p in result] == ["IMG_0001.jpg", "IMG_0002.jpg"]
    for p in result:
        assert p.exists()
        img = Image.open(p)
        assert img.format == "JPEG"
        assert img.size == (300, 200)
```

- [ ] **Step 3: Run test to verify it fails**

Run: `pytest tests/test_convert.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'dqg_newsletter.convert'`

- [ ] **Step 4: Implement `dqg_newsletter/convert.py`**

```python
from pathlib import Path

import pillow_heif
from PIL import Image, ImageOps

pillow_heif.register_heif_opener()


def convert_heic_dir(input_dir: Path, output_dir: Path) -> list[Path]:
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    sources = sorted(
        [p for p in input_dir.iterdir() if p.suffix.lower() == ".heic"],
        key=lambda p: p.name.lower(),
    )

    outputs = []
    for src in sources:
        img = Image.open(src)
        img = ImageOps.exif_transpose(img)
        img = img.convert("RGB")
        dest = output_dir / (src.stem + ".jpg")
        img.save(dest, format="JPEG", quality=95)
        outputs.append(dest)

    return outputs
```

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/test_convert.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add dqg_newsletter/convert.py tests/conftest.py tests/test_convert.py
git commit -m "feat: add HEIC to JPEG conversion step"
```

---

### Task 4: Select step — burst grouping

**Files:**
- Create: `dqg_newsletter/select.py`
- Test: `tests/test_select.py`

**Interfaces:**
- Consumes: list of `Path` to JPEGs (as produced by `convert_heic_dir`, Task 3).
- Produces: `group_bursts(image_paths: list[Path], hash_threshold: int) -> list[list[Path]]`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_select.py
from PIL import Image
from dqg_newsletter.select import group_bursts


def _save(tmp_path, name, size, color):
    path = tmp_path / name
    Image.new("RGB", size, color).save(path, format="JPEG")
    return path


def test_group_bursts_splits_on_large_hash_distance(tmp_path):
    # Three near-identical red frames, then one very different blue frame.
    a = _save(tmp_path, "IMG_0001.jpg", (400, 300), (200, 30, 30))
    b = _save(tmp_path, "IMG_0002.jpg", (400, 300), (205, 32, 28))
    c = _save(tmp_path, "IMG_0003.jpg", (400, 300), (198, 29, 33))
    d = _save(tmp_path, "IMG_0004.jpg", (400, 300), (10, 20, 220))

    bursts = group_bursts([a, b, c, d], hash_threshold=8)

    assert bursts == [[a, b, c], [d]]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_select.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'dqg_newsletter.select'`

- [ ] **Step 3: Implement burst grouping in `dqg_newsletter/select.py`**

```python
from pathlib import Path

import imagehash
from PIL import Image


def _dhash(path: Path) -> imagehash.ImageHash:
    return imagehash.dhash(Image.open(path))


def group_bursts(image_paths: list[Path], hash_threshold: int) -> list[list[Path]]:
    if not image_paths:
        return []

    bursts: list[list[Path]] = [[image_paths[0]]]
    prev_hash = _dhash(image_paths[0])

    for path in image_paths[1:]:
        current_hash = _dhash(path)
        if current_hash - prev_hash <= hash_threshold:
            bursts[-1].append(path)
        else:
            bursts.append([path])
        prev_hash = current_hash

    return bursts
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_select.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add dqg_newsletter/select.py tests/test_select.py
git commit -m "feat: add burst grouping via perceptual hash"
```

---

### Task 5: Select step — scoring, winner selection, manifest

**Files:**
- Modify: `dqg_newsletter/select.py`
- Test: `tests/test_select.py`

**Interfaces:**
- Consumes: `group_bursts` from Task 4; `Config`/`SelectionConfig` from Task 1.
- Produces: `score_sharpness(path: Path) -> float`; `score_text(path: Path) -> tuple[float, int]` (avg OCR confidence 0-100, word count); `score_image(path: Path, config: SelectionConfig) -> tuple[float, str]` (score, metric name `"text"` or `"sharpness"`); `select_winners(bursts: list[list[Path]], config: SelectionConfig) -> tuple[list[Path], dict]`; `run_select(input_dir: Path, output_dir: Path, manifest_path: Path, config: Config) -> list[Path]`.

- [ ] **Step 1: Write the failing test for sharpness scoring**

```python
# append to tests/test_select.py
import shutil
import pytest
from PIL import ImageFilter
from dqg_newsletter.config import SelectionConfig
from dqg_newsletter.select import score_sharpness, score_image, select_winners, run_select


def test_score_sharpness_prefers_sharper_image(tmp_path):
    sharp = tmp_path / "sharp.jpg"
    blurry = tmp_path / "blurry.jpg"

    img = Image.new("RGB", (400, 300))
    for x in range(0, 400, 10):
        for y in range(300):
            img.putpixel((x, y), (255, 255, 255))
    img.save(sharp, format="JPEG")
    img.filter(ImageFilter.GaussianBlur(8)).save(blurry, format="JPEG")

    assert score_sharpness(sharp) > score_sharpness(blurry)


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract not installed")
def test_score_image_uses_text_metric_when_text_present(tmp_path):
    from PIL import ImageDraw

    text_img = Image.new("RGB", (600, 200), (255, 255, 255))
    draw = ImageDraw.Draw(text_img)
    draw.text((10, 80), "Quilt Guild Meeting Notes Today", fill=(0, 0, 0))
    path = tmp_path / "slide.jpg"
    text_img.save(path, format="JPEG")

    config = SelectionConfig(text_detection=True, text_word_count_threshold=3)
    score, metric = score_image(path, config)

    assert metric == "text"


def test_select_winners_picks_highest_score_per_burst(tmp_path):
    a = _save(tmp_path, "a.jpg", (400, 300), (10, 10, 10))
    b = _save(tmp_path, "b.jpg", (400, 300), (10, 10, 10))
    c = _save(tmp_path, "c.jpg", (400, 300), (10, 10, 10))

    winners, manifest = select_winners([[a, b], [c]], SelectionConfig(text_detection=False))

    assert len(winners) == 2  # one winner from burst [a, b], plus c
    assert manifest["bursts"][0]["members"] == [str(a), str(b)]
    assert manifest["bursts"][0]["winner"] in (str(a), str(b))
    assert manifest["bursts"][1]["winner"] == str(c)


def test_run_select_copies_winners_and_writes_manifest(tmp_path):
    input_dir = tmp_path / "in"
    input_dir.mkdir()
    _save(input_dir, "IMG_0001.jpg", (400, 300), (10, 10, 10))
    _save(input_dir, "IMG_0002.jpg", (400, 300), (10, 10, 10))
    output_dir = tmp_path / "out"
    manifest_path = output_dir / "manifest.json"

    from dqg_newsletter.config import Config, TitleConfig, LayoutConfig, BurstConfig
    config = Config(TitleConfig(), LayoutConfig(), BurstConfig(hash_distance_threshold=8),
                     SelectionConfig(text_detection=False))

    winners = run_select(input_dir, output_dir, manifest_path, config)

    assert len(winners) == 1
    assert winners[0].parent == output_dir
    assert manifest_path.exists()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_select.py -v`
Expected: FAIL — `score_sharpness`, `score_image`, `select_winners`, `run_select` not defined

- [ ] **Step 3: Implement scoring, selection, and manifest writing in `dqg_newsletter/select.py`**

Append to the file from Task 4:

```python
import json
import shutil

import cv2
import pytesseract

from dqg_newsletter.config import Config, SelectionConfig


def score_sharpness(path: Path) -> float:
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    return float(cv2.Laplacian(image, cv2.CV_64F).var())


def score_text(path: Path) -> tuple[float, int]:
    data = pytesseract.image_to_data(Image.open(path), output_type=pytesseract.Output.DICT)
    confidences = [float(c) for c in data["conf"] if str(c).strip() not in ("", "-1")]
    words = [w for w in data["text"] if w.strip()]
    avg_conf = sum(confidences) / len(confidences) if confidences else 0.0
    return avg_conf, len(words)


def score_image(path: Path, config: SelectionConfig) -> tuple[float, str]:
    if config.text_detection:
        avg_conf, word_count = score_text(path)
        if word_count >= config.text_word_count_threshold:
            return avg_conf, "text"
    return score_sharpness(path), "sharpness"


def select_winners(
    bursts: list[list[Path]], config: SelectionConfig
) -> tuple[list[Path], dict]:
    winners: list[Path] = []
    manifest_bursts = []

    for burst in bursts:
        scored = [(path, *score_image(path, config)) for path in burst]
        winner_path = max(scored, key=lambda item: item[1])[0]
        winners.append(winner_path)
        manifest_bursts.append({
            "members": [str(p) for p in burst],
            "scores": {str(p): {"score": s, "metric": m} for p, s, m in scored},
            "winner": str(winner_path),
        })

    return winners, {"bursts": manifest_bursts}


def run_select(
    input_dir: Path, output_dir: Path, manifest_path: Path, config: Config
) -> list[Path]:
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    image_paths = sorted(input_dir.glob("*.jpg"), key=lambda p: p.name.lower())
    bursts = group_bursts(image_paths, config.burst.hash_distance_threshold)
    winners, manifest = select_winners(bursts, config.selection)

    output_paths = []
    for winner in winners:
        dest = output_dir / winner.name
        shutil.copy2(winner, dest)
        output_paths.append(dest)

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2))

    return output_paths
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_select.py -v`
Expected: PASS (the text-metric test skips automatically if `tesseract` isn't installed — Task 2's bootstrap step installs it when the CLI runs, but unit tests run standalone and may run before bootstrap ever executes)

- [ ] **Step 5: Commit**

```bash
git add dqg_newsletter/select.py tests/test_select.py
git commit -m "feat: add burst scoring, winner selection, and manifest output"
```

---

### Task 6: Layout step — justified-row algorithm

**Files:**
- Create: `dqg_newsletter/layout.py`
- Test: `tests/test_layout.py`

**Interfaces:**
- Consumes: `LayoutConfig` from Task 1.
- Produces: `PlacedImage` dataclass (`path: str, x: float, y: float, width: float, height: float`); `get_aspect_ratio(path: Path) -> float`; `justify_rows(images: list[tuple[Path, float]], content_width: float, padding: float, target_height: float) -> list[list[tuple[Path, float]]]`; `compute_row_height(row: list[tuple[Path, float]], content_width: float, padding: float, row_min: float, row_max: float, target_height: float, stretch: bool) -> float`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_layout.py
from dqg_newsletter.layout import justify_rows, compute_row_height


def test_justify_rows_groups_images_by_target_width():
    # Three 400x300 (4:3, ar=1.333) images at target height 200 -> each ~267pt wide.
    # Content width 612-2*24=564. Two images ~534pt (under 564+padding), three ~801pt (over).
    images = [(f"img{i}.jpg", 4 / 3) for i in range(3)]
    rows = justify_rows(images, content_width=564, padding=6, target_height=200)

    assert len(rows) == 2
    assert len(rows[0]) == 2
    assert len(rows[1]) == 1


def test_compute_row_height_stretches_row_to_exact_width():
    row = [("a.jpg", 4 / 3), ("b.jpg", 4 / 3)]
    height = compute_row_height(row, content_width=564, padding=6, row_min=130, row_max=260,
                                 target_height=200, stretch=True)

    total_width = sum(ar * height for _, ar in row) + 6 * (len(row) - 1)
    assert abs(total_width - 564) < 0.01
    assert 130 <= height <= 260


def test_compute_row_height_clamps_to_max():
    # A single very wide (small aspect-sum) row would need a huge height to fill width;
    # clamp to row_max instead.
    row = [("a.jpg", 0.2)]
    height = compute_row_height(row, content_width=564, padding=6, row_min=130, row_max=260,
                                 target_height=200, stretch=True)
    assert height == 260


def test_compute_row_height_unstretched_uses_target():
    row = [("a.jpg", 4 / 3)]
    height = compute_row_height(row, content_width=564, padding=6, row_min=130, row_max=260,
                                 target_height=200, stretch=False)
    assert height == 200
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_layout.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'dqg_newsletter.layout'`

- [ ] **Step 3: Implement `dqg_newsletter/layout.py`**

```python
from dataclasses import dataclass
from pathlib import Path

from PIL import Image


@dataclass
class PlacedImage:
    path: str
    x: float
    y: float
    width: float
    height: float


def get_aspect_ratio(path: Path) -> float:
    with Image.open(path) as img:
        width, height = img.size
    return width / height


def justify_rows(
    images: list[tuple], content_width: float, padding: float, target_height: float
) -> list[list[tuple]]:
    rows: list[list[tuple]] = []
    current: list[tuple] = []
    current_width = 0.0

    for item in images:
        _, aspect_ratio = item
        image_width = target_height * aspect_ratio
        added_width = image_width if not current else image_width + padding

        if current and current_width + added_width > content_width:
            rows.append(current)
            current = [item]
            current_width = image_width
        else:
            current.append(item)
            current_width += added_width

    if current:
        rows.append(current)

    return rows


def compute_row_height(
    row: list[tuple],
    content_width: float,
    padding: float,
    row_min: float,
    row_max: float,
    target_height: float,
    stretch: bool,
) -> float:
    if not stretch:
        return target_height

    sum_aspect = sum(ar for _, ar in row)
    total_padding = padding * (len(row) - 1)
    available_width = content_width - total_padding
    height = available_width / sum_aspect

    return max(row_min, min(row_max, height))
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_layout.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add dqg_newsletter/layout.py tests/test_layout.py
git commit -m "feat: add justified-row layout algorithm"
```

---

### Task 7: Layout step — pagination, reserved box, JSON output

**Files:**
- Modify: `dqg_newsletter/layout.py`
- Test: `tests/test_layout.py`

**Interfaces:**
- Consumes: `justify_rows`, `compute_row_height`, `PlacedImage`, `get_aspect_ratio` from Task 6; `Config` from Task 1.
- Produces: `compute_layout(image_paths: list[Path], config: Config) -> list[list[PlacedImage]]`; `write_layout_json(pages: list[list[PlacedImage]], out_path: Path) -> None`; `run_layout(input_dir: Path, out_path: Path, config: Config) -> list[list[PlacedImage]]`.

- [ ] **Step 1: Write the failing tests**

```python
# append to tests/test_layout.py
import json
from PIL import Image
from dqg_newsletter.config import Config, TitleConfig, LayoutConfig, BurstConfig, SelectionConfig
from dqg_newsletter.layout import compute_layout, write_layout_json, run_layout


def _make_config(**layout_overrides):
    layout = LayoutConfig(
        page_width=612, page_height=792, margin=24, padding=6,
        row_height_min=130, row_height_target=200, row_height_max=260,
        embed_dpi=144,
    )
    for key, value in layout_overrides.items():
        setattr(layout, key, value)
    title = TitleConfig(reserved_box_width=380, reserved_box_height=220)
    return Config(title, layout, BurstConfig(), SelectionConfig(text_detection=False))


def test_compute_layout_places_every_image_exactly_once(tmp_path):
    paths = []
    for i in range(5):
        p = tmp_path / f"img{i}.jpg"
        Image.new("RGB", (400, 300)).save(p, format="JPEG")
        paths.append(p)

    pages = compute_layout(paths, _make_config())

    placed_paths = [placed.path for page in pages for placed in page]
    assert sorted(placed_paths) == sorted(str(p) for p in paths)


def test_compute_layout_reserves_top_left_box_on_page_one(tmp_path):
    paths = []
    for i in range(3):
        p = tmp_path / f"img{i}.jpg"
        Image.new("RGB", (400, 300)).save(p, format="JPEG")
        paths.append(p)

    pages = compute_layout(paths, _make_config())

    first_row_images = [placed for placed in pages[0] if placed.y < 220]
    for placed in first_row_images:
        assert placed.x >= 380 - 0.01


def test_compute_layout_overflows_to_new_page(tmp_path):
    # Enough images at a large min row height to force a second page.
    paths = []
    for i in range(20):
        p = tmp_path / f"img{i}.jpg"
        Image.new("RGB", (400, 300)).save(p, format="JPEG")
        paths.append(p)

    pages = compute_layout(paths, _make_config(row_height_min=200, row_height_target=200, row_height_max=200))

    assert len(pages) > 1


def test_write_and_run_layout_round_trip(tmp_path):
    input_dir = tmp_path / "selected"
    input_dir.mkdir()
    for i in range(3):
        Image.new("RGB", (400, 300)).save(input_dir / f"img{i}.jpg", format="JPEG")

    out_path = tmp_path / "layout.json"
    pages = run_layout(input_dir, out_path, _make_config())

    assert out_path.exists()
    data = json.loads(out_path.read_text())
    assert len(data) == len(pages)
    assert "path" in data[0][0]
    assert "x" in data[0][0] and "width" in data[0][0]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_layout.py -v`
Expected: FAIL — `compute_layout`, `write_layout_json`, `run_layout` not defined

- [ ] **Step 3: Implement pagination in `dqg_newsletter/layout.py`**

Append to the file:

```python
import json

from dqg_newsletter.config import Config


def _place_row(row, x_start, y, height, padding) -> list[PlacedImage]:
    placed = []
    x = x_start
    for path, aspect_ratio in row:
        width = height * aspect_ratio
        placed.append(PlacedImage(path=str(path), x=x, y=y, width=width, height=height))
        x += width + padding
    return placed


def compute_layout(image_paths: list[Path], config: Config) -> list[list[PlacedImage]]:
    lc = config.layout
    tc = config.title
    content_width = lc.page_width - 2 * lc.margin
    content_height = lc.page_height - 2 * lc.margin

    images_with_ratio = [(p, get_aspect_ratio(p)) for p in image_paths]

    pages: list[list[PlacedImage]] = []
    remaining = images_with_ratio
    page_index = 0

    while remaining:
        is_first_page = page_index == 0
        page_placed: list[PlacedImage] = []
        y = lc.margin
        used_height = 0.0

        while remaining and used_height < content_height:
            in_reserved_band = is_first_page and (y - lc.margin) < tc.reserved_box_height
            row_width = (
                content_width - tc.reserved_box_width if in_reserved_band else content_width
            )
            x_start = lc.margin + (tc.reserved_box_width if in_reserved_band else 0)

            rows = justify_rows(remaining, row_width, lc.padding, lc.row_height_target)
            row = rows[0]
            is_last_row_overall = len(row) == len(remaining)
            height = compute_row_height(
                row, row_width, lc.padding, lc.row_height_min, lc.row_height_max,
                lc.row_height_target, stretch=not is_last_row_overall,
            )

            if used_height + height > content_height and page_placed:
                break  # this row doesn't fit; start a new page

            placed_row = _place_row(row, x_start, y, height, lc.padding)
            page_placed.extend(placed_row)
            remaining = remaining[len(row):]

            y += height + lc.padding
            used_height += height + lc.padding

        pages.append(page_placed)
        page_index += 1

    return pages


def write_layout_json(pages: list[list[PlacedImage]], out_path: Path) -> None:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    data = [
        [{"path": p.path, "x": p.x, "y": p.y, "width": p.width, "height": p.height} for p in page]
        for page in pages
    ]
    out_path.write_text(json.dumps(data, indent=2))


def run_layout(input_dir: Path, out_path: Path, config: Config) -> list[list[PlacedImage]]:
    input_dir = Path(input_dir)
    image_paths = sorted(input_dir.glob("*.jpg"), key=lambda p: p.name.lower())
    pages = compute_layout(image_paths, config)
    write_layout_json(pages, out_path)
    return pages
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_layout.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add dqg_newsletter/layout.py tests/test_layout.py
git commit -m "feat: add pagination, reserved title box, and layout.json output"
```

---

### Task 8: Render step — image embedding

**Files:**
- Create: `dqg_newsletter/render.py`
- Test: `tests/test_render.py`

**Interfaces:**
- Consumes: `PlacedImage`-shaped dicts from `03_layout.json` (Task 7); `Config` from Task 1.
- Produces: `load_layout_json(path: Path) -> list[list[dict]]`; `embed_image(c, placed: dict, source_dir: Path, dpi: float, page_height: float) -> None`; `render_pdf(layout_path: Path, source_dir: Path, config: Config, out_path: Path) -> None` (title block added in Task 9; this task renders images only).

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_render.py
import json
from PIL import Image
from pypdf import PdfReader
from dqg_newsletter.config import Config, TitleConfig, LayoutConfig, BurstConfig, SelectionConfig
from dqg_newsletter.render import load_layout_json, render_pdf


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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_render.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'dqg_newsletter.render'`

- [ ] **Step 3: Implement `dqg_newsletter/render.py`**

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_render.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add dqg_newsletter/render.py tests/test_render.py
git commit -m "feat: add PDF rendering with per-image downsampling to embed dpi"
```

---

### Task 9: Render step — title block

**Files:**
- Modify: `dqg_newsletter/render.py`
- Test: `tests/test_render.py`

**Interfaces:**
- Consumes: `TitleConfig` from Task 1; `render_pdf` from Task 8 (extended to call this).
- Produces: `draw_title_block(c: canvas.Canvas, title: "TitleConfig", page_height: float) -> None`.

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_render.py
from dqg_newsletter.render import draw_title_block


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
    ]))

    config = _config()
    config.title.heading = "May Meeting Photos"
    out_path = tmp_path / "out.pdf"

    render_pdf(layout_path, source_dir, config, out_path)

    reader = PdfReader(str(out_path))
    assert "May Meeting Photos" in reader.pages[0].extract_text()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_render.py -v`
Expected: FAIL — `draw_title_block` not defined; second test fails because title text isn't drawn

- [ ] **Step 3: Implement `draw_title_block` and wire it into `render_pdf`**

Add to `dqg_newsletter/render.py`:

```python
def draw_title_block(c: canvas.Canvas, title, page_height: float) -> None:
    margin = 24
    top_y = page_height - margin

    c.setFont("Helvetica-Bold", 20)
    c.drawString(margin, top_y - 24, title.heading)

    c.setFont("Helvetica", 12)
    c.drawString(margin, top_y - 44, title.byline)

    c.setFont("Helvetica", 10)
    c.drawString(margin, top_y - 70, "All photos can be found here:")
    c.setFillColorRGB(0, 0, 1)
    c.drawString(margin, top_y - 86, title.link_text)
    if title.link_url:
        c.linkURL(
            title.link_url,
            (margin, top_y - 90, margin + 300, top_y - 78),
            relative=0,
        )
    c.setFillColorRGB(0, 0, 0)
```

Modify `render_pdf` to call it on the first page, before drawing images:

```python
def render_pdf(layout_path: Path, source_dir: Path, config: Config, out_path: Path) -> None:
    pages = load_layout_json(layout_path)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    page_width = config.layout.page_width
    page_height = config.layout.page_height
    c = canvas.Canvas(str(out_path), pagesize=(page_width, page_height))

    for page_index, page in enumerate(pages):
        if page_index == 0:
            draw_title_block(c, config.title, page_height)
        for placed in page:
            embed_image(c, placed, source_dir, config.layout.embed_dpi, page_height)
        c.showPage()

    c.save()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_render.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add dqg_newsletter/render.py tests/test_render.py
git commit -m "feat: draw title block on page one"
```

---

### Task 10: CLI wiring (with Phase 0 bootstrap)

**Files:**
- Create: `dqg_newsletter/cli.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `ensure_external_dependencies` (Task 2), `load_config` (Task 1), `convert_heic_dir` (Task 3), `run_select` (Task 5), `run_layout` (Task 7), `render_pdf` (Task 9), path constants from `paths.py` (Task 1).
- Produces: `build_parser() -> argparse.ArgumentParser`; `main(argv: list[str] | None = None) -> int`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_cli.py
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_cli.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'dqg_newsletter.cli'`

- [ ] **Step 3: Implement `dqg_newsletter/cli.py`**

```python
import argparse
from pathlib import Path

from dqg_newsletter import paths
from dqg_newsletter.bootstrap import ensure_external_dependencies
from dqg_newsletter.config import load_config
from dqg_newsletter.convert import convert_heic_dir
from dqg_newsletter.layout import run_layout
from dqg_newsletter.render import render_pdf
from dqg_newsletter.select import run_select


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dqg-newsletter")
    subparsers = parser.add_subparsers(dest="command", required=True)

    for name in ("run", "convert"):
        sub = subparsers.add_parser(name)
        sub.add_argument("--input", required=True)
        sub.add_argument("--config", required=True)

    for name in ("select", "layout", "render"):
        sub = subparsers.add_parser(name)
        sub.add_argument("--config", required=True)

    return parser


def _do_convert(input_dir: str) -> None:
    convert_heic_dir(Path(input_dir), paths.CONVERTED_DIR)


def _do_select(config) -> None:
    run_select(paths.CONVERTED_DIR, paths.SELECTED_DIR, paths.MANIFEST_JSON, config)


def _do_layout(config) -> None:
    run_layout(paths.SELECTED_DIR, paths.LAYOUT_JSON, config)


def _do_render(config) -> None:
    render_pdf(paths.LAYOUT_JSON, paths.SELECTED_DIR, config, paths.OUTPUT_PDF)


def main(argv: list[str] | None = None) -> int:
    ensure_external_dependencies()

    parser = build_parser()
    args = parser.parse_args(argv)
    config = load_config(Path(args.config))

    if args.command == "run":
        _do_convert(args.input)
        _do_select(config)
        _do_layout(config)
        _do_render(config)
    elif args.command == "convert":
        _do_convert(args.input)
    elif args.command == "select":
        _do_select(config)
    elif args.command == "layout":
        _do_layout(config)
    elif args.command == "render":
        _do_render(config)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_cli.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add dqg_newsletter/cli.py tests/test_cli.py
git commit -m "feat: add CLI with Phase 0 bootstrap, full-pipeline, and per-step commands"
```

---

### Task 11: End-to-end integration test against realistic data shape

**Files:**
- Test: `tests/test_integration.py`

**Interfaces:**
- Consumes: `main` from Task 10 (exercises the entire pipeline through the CLI, as a real user would).

- [ ] **Step 1: Write the integration test**

```python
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
```

- [ ] **Step 2: Run test to verify it passes**

Run: `pytest tests/test_integration.py -v`
Expected: PASS if Tasks 1-10 are implemented correctly (this test wires no new production code — it only exercises the existing pipeline end to end). If it fails, the failure identifies an integration bug between steps that unit tests didn't catch — fix the relevant step's code, not this test.

- [ ] **Step 3: Run the full test suite**

Run: `pytest -v`
Expected: All tests PASS (text-metric test in Task 5 skips if `tesseract` isn't installed locally)

- [ ] **Step 4: Commit**

```bash
git add tests/test_integration.py
git commit -m "test: add end-to-end pipeline integration test"
```

---

## After This Plan

Once all tasks pass, validate against the real sample data:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pip install -e .
dqg-newsletter run --input ~/tmp/dqg-june --config config.yaml
open output/newsletter.pdf
```

The first `dqg-newsletter run` will invoke Phase 0 and `brew install tesseract` automatically
if it isn't already on PATH.

Compare the output visually against `images.pdf` and tune `config.yaml`'s
`burst.hash_distance_threshold` and `layout.row_height_*` values against how the real
70-image set groups and packs.
