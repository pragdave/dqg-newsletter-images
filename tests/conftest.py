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
