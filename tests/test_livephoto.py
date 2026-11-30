"""Unit tests for Live Photo metadata and packaging (no ffmpeg)."""

from __future__ import annotations

import re
import zipfile
from io import BytesIO

import pytest

from gif_to_livephoto.livephoto import (
    add_livephoto_still_metadata,
    add_livephoto_video_metadata,
    create_asset_identifier,
    package_livp,
)


def test_create_asset_identifier_format():
    asset_id = create_asset_identifier()
    assert re.match(
        r"^[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}$",
        asset_id,
    )


def test_add_still_metadata_inserts_exif_and_asset_id(sample_jpeg_bytes):
    asset_id = create_asset_identifier()
    result = add_livephoto_still_metadata(sample_jpeg_bytes, asset_id)

    assert result.startswith(b"\xff\xd8")
    assert b"Exif" in result
    assert b"Apple iOS" in result
    assert asset_id.encode("ascii") in result
    assert len(result) > len(sample_jpeg_bytes)


def test_add_still_metadata_rejects_invalid_jpeg():
    with pytest.raises(ValueError, match="still image"):
        add_livephoto_still_metadata(b"not-a-jpeg", create_asset_identifier())


def test_add_still_metadata_rejects_invalid_asset_id(sample_jpeg_bytes):
    with pytest.raises(ValueError, match="asset id"):
        add_livephoto_still_metadata(sample_jpeg_bytes, "not-a-uuid")


def test_add_video_metadata_embeds_identifier(sample_mov_bytes):
    asset_id = create_asset_identifier()
    result = add_livephoto_video_metadata(sample_mov_bytes, asset_id)

    assert b"moov" in result
    assert b"com.apple.quicktime.content.identifier" in result
    assert asset_id.encode("ascii") in result
    assert b"still-image-time" in result
    assert len(result) > len(sample_mov_bytes)


def test_add_video_metadata_rejects_missing_moov():
    # Valid ftyp-only QuickTime (no moov)
    data = b"\x00\x00\x00\x14ftypqt  \x00\x00\x00\x00qt  "
    with pytest.raises(ValueError, match="movie header"):
        add_livephoto_video_metadata(data, create_asset_identifier())


def test_package_livp_contains_jpeg_and_mov(sample_jpeg_bytes, sample_mov_bytes):
    livp = package_livp(sample_jpeg_bytes, sample_mov_bytes)
    with zipfile.ZipFile(BytesIO(livp)) as zf:
        names = sorted(zf.namelist())
        assert names == ["IMG_0001.JPG", "IMG_0001.MOV"]
        assert zf.read("IMG_0001.JPG") == sample_jpeg_bytes
        assert zf.read("IMG_0001.MOV") == sample_mov_bytes
        for info in zf.infolist():
            assert info.compress_type == zipfile.ZIP_STORED
