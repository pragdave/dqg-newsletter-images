# DQG Newsletter Photo Pipeline — Design

## Purpose

Automate the production of the Denton Quilt Guild newsletter "meeting photos" pages
(see `images.pdf` for the target look): a folder of HEIC photos from the meeting
photographer becomes a print-ready, multi-page letter-size PDF of masonry-style photo
collages, with near-duplicate/burst shots reduced to a single best image each, and
no image ever cropped (only scaled).

Step 1 (HEIC → JPEG conversion) is trivial and out of scope for detailed design here —
it's a straightforward shell-out to an HEIC conversion tool. The design below covers
everything downstream: burst/duplicate selection, page layout, and PDF rendering.

## Architecture

A single Python CLI, `dqg-newsletter`, with a `run` command that executes the full
pipeline plus individual step subcommands (`convert`, `select`, `layout`, `render`)
that can each be run alone. Steps communicate via a fixed intermediate `work/`
directory so any step can be re-run without redoing earlier steps.

```
work/
  01_converted/              # full-res JPEGs, EXIF orientation applied, filename-sorted
  02_selected/                # one winning JPEG per burst, original order preserved
  02_selected/manifest.json   # burst groupings + per-image scores, for spot-checking
  03_layout.json              # per-page, per-image {path, x, y, width, height} in points
output/
  newsletter.pdf
```

```
dqg-newsletter run    --input <dir> --config config.yaml
dqg-newsletter convert --input <dir> --config config.yaml
dqg-newsletter select  --from work/01_converted --config config.yaml
dqg-newsletter layout  --from work/02_selected --config config.yaml
dqg-newsletter render  --from work/03_layout.json --config config.yaml --out output/newsletter.pdf
```

Each step reads its config values from a shared `config.yaml`, overridable by CLI
flags.

## Step 1: Convert (HEIC → JPEG)

- Shell out to an HEIC-capable converter (e.g. `heif-convert` / `magick`), matching
  `*.heic` and `*.HEIC` case-insensitively.
- Preserve EXIF orientation so portrait shots come out upright.
- Keep full resolution (source images are ~5712×4284 / 23MP in the validated sample
  set of 70 images, ~95MB total).
- Output sorted by original filename into `work/01_converted/` — validated against the
  real sample set (`IMG_2684, IMG_2685, IMG_2686, ...`), where filename order is a
  reliable proxy for capture sequence.

## Step 2: Select (burst detection + best-of-burst)

**Burst grouping**: walk `01_converted/` in filename order. Compute a perceptual hash
(e.g. dHash via `imagehash`) per image. A new image starts a new burst when its hash
distance from the previous image exceeds `burst.hash_distance_threshold` (config,
tuned against real data); otherwise it's added to the current burst. This is
sequence + similarity, not global pairwise comparison — matches how bursts are
actually shot (a run of consecutive frames of the same subject).

**Scoring within a burst**:
- Default metric: sharpness, via variance of the Laplacian (OpenCV).
- If an image contains meaningful text (e.g. a photographed presentation slide),
  switch to a text-focused metric instead: run text-region detection, then score by
  OCR confidence / text-region sharpness, so the clearest-text shot wins even if it
  isn't the sharpest frame overall.
- The single highest-scoring image per burst is the winner.

**Output**: winners copied to `work/02_selected/`, preserving original sequence order.
`manifest.json` records each burst's members, chosen winner, and scores, so a human
can spot-check or override by editing the manifest and re-running `layout` on a
hand-adjusted `02_selected/`.

## Step 3: Layout (justified-row bin-packing)

Images must stay in original sequence order and can never be cropped — only scaled —
so this uses a **justified-row layout** (the algorithm behind Flickr/Google-Photos-style
galleries), not a general 2D bin-packer that would need to reorder images to pack
tightly.

Algorithm, per page:

1. Walk selected images in sequence order, accumulating them into the current row.
2. After each image is added, compute the row height that would make the row's total
   width (images + inter-image padding) exactly equal the page's content width.
3. Keep adding images while that computed height stays within
   `layout.target_row_height.{min,max}`.
4. When the next image would force the row height outside that range, close the row
   at the best-fit height found, and start a new row with that image.
5. Each row's images are all scaled by one shared factor (relative to each image's own
   natural aspect ratio) to hit the row's target height — never scaled individually.
6. The last row on a page is not force-stretched to fill width (avoids blowing up a
   near-empty final row); it's left at target height, left-aligned.
7. Rows stack top-to-bottom until the page's content height is exhausted, then a new
   page starts.
8. **Page 1 only**: a rectangle in the top-left (`title.reserved_box`, from config) is
   treated as pre-occupied; the first row(s) route around it, offsetting their content
   width computation for any row that overlaps the reserved box's vertical extent.

Output: `work/03_layout.json` — list of pages, each a list of
`{image_path, x, y, width, height}` in points.

## Step 4: Render (PDF assembly)

Uses **ReportLab** to draw directly to a PDF at explicit coordinates — no HTML/CSS
layout engine involved, since exact placement is already computed in step 3.

For each image in `03_layout.json`:
- Convert its final placed `width`/`height` (points) to target pixel dimensions at
  144dpi: `px = points / 72 * 144`.
- Downsample from the full-resolution JPEG in `02_selected/` to that pixel size,
  immediately before embedding. Full resolution is kept through selection (for
  accurate sharpness/OCR scoring) and only reduced at final embed time, sized to each
  image's actual final placement — no more, no less.
- Draw the image at its `x`/`y`.

On page 1, draw the title block (heading, byline, link text) into the reserved box
using values from config — text content is not derived from image content.

Output: `output/newsletter.pdf`.

## Config (`config.yaml`)

```yaml
title:
  heading: "May Meeting Photos"
  byline: "Emanda Johnson"
  link_text: "May 2026 Meeting Photos"
  link_url: "https://..."
  reserved_box: {width: 380, height: 220}   # points, top-left, page 1 only

layout:
  page: {width: 612, height: 792, margin: 24}   # points (US Letter)
  padding: 6                                     # points, between images
  target_row_height: {min: 130, target: 200, max: 260}   # points
  embed_dpi: 144

burst:
  hash_distance_threshold: 8

selection:
  text_detection: true   # enable slide/text-aware scoring
```

CLI flags override individual config values for one-off runs without editing the
file.

## Validated against real data

Sample month's images at `~/tmp/dqg-june`: 70 HEIC files, ~5712×4284px, ~95MB total,
sequential `IMG_####` filenames with gaps (already lightly culled), mixed-case
`.heic`/`.HEIC` extensions — confirms the filename-sort and case-insensitive glob
assumptions above.

## Out of scope

- Step 1 (HEIC→JPEG conversion) implementation detail — trivial shell-out, not
  designed further here.
- Multi-page newsletter assembly beyond the photo-collage pages themselves (e.g.
  article text, other newsletter sections) — this tool produces the photo pages only.
- A GUI/web review interface for burst selection — selection is fully automatic per
  the scoring rules above; manual override happens by editing `manifest.json` and
  re-running `layout`.
