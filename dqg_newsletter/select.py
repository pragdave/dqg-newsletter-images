import json
import shutil
from pathlib import Path

import cv2
import imagehash
import pytesseract
from PIL import Image

from dqg_newsletter import progress
from dqg_newsletter.config import Config, SelectionConfig


def _image_hash(path: Path) -> imagehash.ImageHash:
    # Average hash, not the gradient-based dhash: on real handheld conference
    # photos (camera angle/position shifts between shots, unlike tripod-fixed
    # burst-mode frames) dhash gave no usable separation between genuine
    # near-duplicates and unrelated photos. ahash cleanly separated them when
    # checked against a real 70-photo month (see git history for the
    # investigation) -- a confirmed same-moment pair landed at distance 12,
    # while the closest unrelated pair in the whole set was 16.
    return imagehash.average_hash(Image.open(path))


def group_bursts(image_paths: list[Path], hash_threshold: int) -> list[list[Path]]:
    if not image_paths:
        return []

    progress.item(image_paths[0].name)
    bursts: list[list[Path]] = [[image_paths[0]]]
    prev_hash = _image_hash(image_paths[0])

    for path in image_paths[1:]:
        progress.item(path.name)
        current_hash = _image_hash(path)
        if current_hash - prev_hash <= hash_threshold:
            bursts[-1].append(path)
        else:
            bursts.append([path])
        prev_hash = current_hash

    return bursts


def score_sharpness(path: Path) -> float:
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    return float(cv2.Laplacian(image, cv2.CV_64F).var())


def score_text(path: Path) -> tuple[float, int]:
    with Image.open(path) as img:
        ocr_img = img.copy()
    ocr_img.thumbnail((2000, 2000))
    data = pytesseract.image_to_data(ocr_img, output_type=pytesseract.Output.DICT)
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
        if len(burst) == 1:
            winner_path = burst[0]
            winners.append(winner_path)
            manifest_bursts.append({
                "members": [str(winner_path)],
                "scores": {str(winner_path): {"score": None, "metric": "unscored"}},
                "winner": str(winner_path),
            })
            continue

        burst_is_text = False
        text_scores: dict[Path, tuple[float, int]] = {}
        if config.text_detection:
            for path in burst:
                progress.item(path.name)
                text_scores[path] = score_text(path)
            burst_is_text = any(
                word_count >= config.text_word_count_threshold
                for _, word_count in text_scores.values()
            )

        if burst_is_text:
            scored = [(path, text_scores[path][0], "text") for path in burst]
        else:
            scored = []
            for path in burst:
                progress.item(path.name)
                scored.append((path, score_sharpness(path), "sharpness"))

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
    if output_dir.exists():
        for f in output_dir.iterdir():
            if f.is_file():
                f.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    image_paths = sorted(input_dir.glob("*.jpg"), key=lambda p: p.name.lower())

    progress.stage(f"Grouping {len(image_paths)} images into bursts")
    bursts = group_bursts(image_paths, config.burst.hash_distance_threshold)
    if image_paths:
        progress.done(len(bursts))

    scorable_bursts = [b for b in bursts if len(b) > 1]
    progress.stage(
        f"Scoring {len(scorable_bursts)} multi-image burst(s) "
        f"({len(bursts) - len(scorable_bursts)} single-image burst(s) need no scoring)"
    )
    winners, manifest = select_winners(bursts, config.selection)
    if bursts:
        progress.done(len(winners))

    output_paths = []
    for winner in winners:
        dest = output_dir / winner.name
        shutil.copy2(winner, dest)
        output_paths.append(dest)

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2))

    return output_paths
