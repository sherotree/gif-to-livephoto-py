"""Integration tests for GIF → Live Photo conversion (requires ffmpeg)."""

from __future__ import annotations

import io
import zipfile
import pytest

from gif_to_livephoto import (
    FFmpegNotFoundError,
    GifToLivePhoto,
    convert_gif_to_livephoto,
)
from gif_to_livephoto.ffmpeg_utils import check_ffmpeg, require_ffmpeg


pytestmark = pytest.mark.skipif(
    not check_ffmpeg(),
    reason="ffmpeg is not installed",
)


def _assert_valid_livp(data: bytes) -> None:
    assert data[:2] == b"PK"
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = sorted(zf.namelist())
        assert names == ["IMG_0001.JPG", "IMG_0001.MOV"]
        jpeg = zf.read("IMG_0001.JPG")
        mov = zf.read("IMG_0001.MOV")
        assert jpeg.startswith(b"\xff\xd8")
        assert b"Apple iOS" in jpeg
        assert b"moov" in mov
        assert b"com.apple.quicktime.content.identifier" in mov
        assert b"still-image-time" in mov


def test_convert_gif_path_to_bytes(sample_gif_path):
    result = convert_gif_to_livephoto(sample_gif_path)
    assert result is not None
    _assert_valid_livp(result)


def test_convert_gif_bytes_to_file(sample_gif_bytes, tmp_path):
    output = tmp_path / "out.livp"
    returned = convert_gif_to_livephoto(sample_gif_bytes, output)
    assert returned is None
    assert output.is_file()
    _assert_valid_livp(output.read_bytes())


def test_convert_gif_fileobj(sample_gif_bytes, tmp_path):
    output = tmp_path / "from_io.livp"
    convert_gif_to_livephoto(io.BytesIO(sample_gif_bytes), output)
    _assert_valid_livp(output.read_bytes())


def test_class_api_exposes_previews(sample_gif_path):
    converter = GifToLivePhoto(sample_gif_path)
    assert converter.get_asset_id() is None

    livp = converter.to_bytes(max_duration=1.0, quality=28)
    _assert_valid_livp(livp)

    asset_id = converter.get_asset_id()
    assert asset_id is not None
    assert converter.get_video_preview() is not None
    assert converter.get_still_preview() is not None
    assert asset_id.encode("ascii") in zipfile.ZipFile(io.BytesIO(livp)).read(
        "IMG_0001.JPG"
    )


def test_convert_writes_nested_output_dir(sample_gif_path, tmp_path):
    output = tmp_path / "nested" / "live" / "out.livp"
    GifToLivePhoto(sample_gif_path).convert(output, max_duration=1.0)
    assert output.is_file()


def test_require_ffmpeg_missing(monkeypatch):
    monkeypatch.setattr(
        "gif_to_livephoto.ffmpeg_utils.shutil.which",
        lambda _name: None,
    )
    with pytest.raises(FFmpegNotFoundError, match="ffmpeg is required"):
        require_ffmpeg()


def test_convert_raises_when_ffmpeg_missing(sample_gif_bytes, monkeypatch):
    monkeypatch.setattr(
        "gif_to_livephoto.ffmpeg_utils.shutil.which",
        lambda _name: None,
    )
    with pytest.raises(FFmpegNotFoundError, match="ffmpeg is required"):
        convert_gif_to_livephoto(sample_gif_bytes)


def test_invalid_gif_source_type():
    with pytest.raises(TypeError):
        GifToLivePhoto(123)  # type: ignore[arg-type]
