import numpy as np
from PIL import Image
from dqg_newsletter.select import group_bursts

IMAGE_SIZE = (400, 300)  # (width, height)


def _random_array(seed):
    """A fully random RGB pixel array, giving dHash real internal structure."""
    rng = np.random.default_rng(seed)
    width, height = IMAGE_SIZE
    return rng.integers(0, 256, (height, width, 3), dtype=np.uint8)


def _perturb(arr, seed, fraction=0.01):
    """Copy arr and randomize a small fraction of pixels, simulating slight
    frame-to-frame variation between near-duplicate burst shots."""
    rng = np.random.default_rng(seed)
    out = arr.copy()
    height, width, _ = out.shape
    n = int(height * width * fraction)
    ys = rng.integers(0, height, n)
    xs = rng.integers(0, width, n)
    out[ys, xs] = rng.integers(0, 256, (n, 3), dtype=np.uint8)
    return out


def _save(tmp_path, name, arr):
    path = tmp_path / name
    Image.fromarray(arr, mode="RGB").save(path, format="JPEG", quality=95)
    return path


def test_group_bursts_splits_on_large_hash_distance(tmp_path):
    # Three near-identical textured frames (same base, lightly perturbed),
    # then one frame generated from a completely different random array.
    base = _random_array(seed=42)
    arr_a = base
    arr_b = _perturb(base, seed=100)
    arr_c = _perturb(base, seed=200)
    arr_d = _random_array(seed=999)

    a = _save(tmp_path, "IMG_0001.jpg", arr_a)
    b = _save(tmp_path, "IMG_0002.jpg", arr_b)
    c = _save(tmp_path, "IMG_0003.jpg", arr_c)
    d = _save(tmp_path, "IMG_0004.jpg", arr_d)

    bursts = group_bursts([a, b, c, d], hash_threshold=8)

    assert bursts == [[a, b, c], [d]]
