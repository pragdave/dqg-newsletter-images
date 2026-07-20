from pathlib import Path
from PIL import Image
from dqg_newsletter.convert import convert_heic_dir
from unittest.mock import patch, MagicMock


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


def test_convert_heic_dir_clears_stale_output_files_before_writing(tmp_path, make_heic):
    input_dir = tmp_path / "in"
    input_dir.mkdir()
    make_heic("IMG_0001.heic", size=(300, 200))
    for f in list(tmp_path.glob("*.heic")) + list(tmp_path.glob("*.HEIC")):
        f.rename(input_dir / f.name)

    output_dir = tmp_path / "out"
    output_dir.mkdir()
    stale = output_dir / "stale.jpg"
    stale.write_bytes(b"leftover from a previous run")

    result = convert_heic_dir(input_dir, output_dir)

    assert not stale.exists()
    assert [p.name for p in result] == ["IMG_0001.jpg"]
    assert {p.name for p in output_dir.iterdir()} == {"IMG_0001.jpg"}


def test_convert_heic_dir_skips_conversion_when_jpeg_is_up_to_date(tmp_path, make_heic):
    input_dir = tmp_path / "in"
    input_dir.mkdir()
    make_heic("IMG_0001.heic", size=(300, 200))
    for f in list(tmp_path.glob("*.heic")) + list(tmp_path.glob("*.HEIC")):
        f.rename(input_dir / f.name)

    output_dir = tmp_path / "out"
    first_result = convert_heic_dir(input_dir, output_dir)
    assert len(first_result) == 1
    dest = first_result[0]
    first_mtime = dest.stat().st_mtime

    with patch("dqg_newsletter.convert.Image.open") as mock_open:
        second_result = convert_heic_dir(input_dir, output_dir)

    mock_open.assert_not_called()
    assert second_result == first_result
    assert dest.stat().st_mtime == first_mtime


def test_convert_heic_dir_reconverts_when_heic_is_newer_than_jpeg(tmp_path, make_heic):
    import os

    input_dir = tmp_path / "in"
    input_dir.mkdir()
    make_heic("IMG_0001.heic", size=(300, 200))
    for f in list(tmp_path.glob("*.heic")) + list(tmp_path.glob("*.HEIC")):
        f.rename(input_dir / f.name)
    src = input_dir / "IMG_0001.heic"

    output_dir = tmp_path / "out"
    first_result = convert_heic_dir(input_dir, output_dir)
    dest = first_result[0]

    # Simulate the source HEIC being replaced/re-shot after the first conversion.
    newer = dest.stat().st_mtime + 5
    os.utime(src, (newer, newer))

    with patch("dqg_newsletter.convert.Image.open", wraps=Image.open) as mock_open:
        second_result = convert_heic_dir(input_dir, output_dir)

    mock_open.assert_called_once()
    assert second_result == first_result


def test_convert_heic_dir_applies_exif_orientation(tmp_path, make_heic):
    """Test that convert_heic_dir correctly applies EXIF orientation correction.

    Creates a HEIC image with EXIF orientation tag 6 (rotate 90° CW).
    Verifies that convert_heic_dir applies ImageOps.exif_transpose, which should
    swap dimensions: 300x400 input with orientation 6 -> 400x300 output.
    """
    input_dir = tmp_path / "in"
    input_dir.mkdir()

    # Create a HEIC file with EXIF orientation data
    # We'll use mocking to inject the EXIF data
    make_heic("rotated.heic", size=(300, 400))

    # Move to input_dir
    for f in list(tmp_path.glob("*.heic")):
        f.rename(input_dir / f.name)

    # Mock Image.open to return an image with EXIF orientation 6
    def mock_image_open(path, *args, **kwargs):
        # Create an image with the orientation 6 EXIF data
        img = Image.new("RGB", (300, 400), color=(255, 0, 0))
        exif = Image.Exif()
        exif[0x0112] = 6  # Orientation tag 6 = rotate 90° CW
        img.info['exif'] = exif.tobytes()
        img.format = "HEIC"
        return img

    output_dir = tmp_path / "out"

    # Patch Image.open during the convert_heic_dir call
    with patch('dqg_newsletter.convert.Image.open', side_effect=mock_image_open):
        result = convert_heic_dir(input_dir, output_dir)

    assert len(result) == 1
    assert result[0].name == "rotated.jpg"
    assert result[0].exists()

    # Load the output JPEG and verify dimensions
    # After exif_transpose is applied to a 300x400 image with orientation 6,
    # the result should be 400x300 (90° rotation swaps width and height)
    output_img = Image.open(result[0])
    assert output_img.format == "JPEG"
    assert output_img.size == (400, 300), (
        f"Expected 400x300 after exif_transpose, but got {output_img.size}"
    )
