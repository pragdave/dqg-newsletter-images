# dqg-newsletter

Turns a folder of meeting-photo HEICs from the Denton Quilt Guild newsletter into a
print-ready, letter-size PDF of masonry-style photo collages — matching the layout
style in `images.pdf`.

Given a folder of HEIC photos, the pipeline:

1. **Converts** them to full-resolution JPEGs (EXIF orientation applied). If any
   images were converted, it opens a Finder window on that folder and prompts you to
   upload them to a Google Drive folder and paste back the share link — that link
   becomes the "all photos" link in the title block (step 4).
2. **Selects** the best shot out of each run of near-duplicate/burst photos —
   automatically, by sharpness, or by OCR clarity when the photo captures a
   presentation slide.
3. **Lays out** the survivors on US Letter pages using a justified-row (masonry)
   packing algorithm — images are only ever scaled, never cropped, and stay in their
   original capture order. Page 1 reserves space in the top-left for a title block.
4. **Renders** the final multi-page PDF.

See `docs/superpowers/specs/2026-07-19-newsletter-photo-pipeline-design.md` for the
full design rationale.

## Install

On a fresh machine, `run.sh` creates the virtualenv (if it doesn't exist yet),
installs/updates dependencies, and runs the CLI in one step:

```bash
./run.sh run --input /path/to/heic/photos --config config.yaml
```

Any `dqg-newsletter` subcommand works the same way, e.g. `./run.sh convert --input
... --config config.yaml`. External dependencies (currently just `tesseract`, for
OCR-based slide-photo scoring) are installed automatically via Homebrew the first
time you run the CLI — no manual setup needed on a Mac with `brew` on PATH.

For development (running tests, etc.) set up the environment manually instead:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pip install -e .
```

## Usage

Run the full pipeline directly (once the environment above is set up):

```bash
dqg-newsletter run --input /path/to/heic/photos --config config.yaml
```

This produces `output/newsletter.pdf`, using `work/` as scratch space for
intermediate artifacts:

```
work/
  01_converted/       # full-res JPEGs
  02_selected/        # one winning JPEG per burst + manifest.json
  03_layout.json      # computed page/position/scale plan
output/
  newsletter.pdf
```

Each step can also be run on its own, picking up where the previous step left off:

```bash
dqg-newsletter convert --input /path/to/heic/photos --config config.yaml
dqg-newsletter select  --config config.yaml
dqg-newsletter layout  --config config.yaml
dqg-newsletter render  --config config.yaml
```

This is useful for spot-checking `work/02_selected/manifest.json` (which records
every burst's members, scores, and chosen winner) before re-running `layout`/`render`
with manual overrides.

## Configuration

All tunables live in `config.yaml` (page size, padding, row-height bounds, burst
similarity threshold, title-block text and reserved space):

```yaml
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
  embed_dpi: 96
  max_bottom_whitespace_fraction: 0.25

burst:
  hash_distance_threshold: 14

selection:
  text_detection: true
  text_word_count_threshold: 5
```

CLI flags override individual values for one-off runs without editing the file.

## Development

```bash
pytest -v
```

The implementation plan and per-task history live in
`docs/superpowers/plans/2026-07-19-newsletter-photo-pipeline.md`.
