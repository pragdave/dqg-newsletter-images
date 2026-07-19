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
