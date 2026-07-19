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
