"""Pytest fixtures for gif-to-livephoto."""

from __future__ import annotations

import struct
from pathlib import Path

import pytest
from PIL import Image


@pytest.fixture
def fixtures_dir() -> Path:
    path = Path(__file__).parent / "fixtures"
    path.mkdir(exist_ok=True)
    return path


@pytest.fixture
def sample_gif_bytes(fixtures_dir: Path) -> bytes:
    """Build (and cache) a small 2-frame animated GIF."""
    gif_path = fixtures_dir / "sample.gif"
    if not gif_path.exists():
        frames = []
        for color in ((255, 0, 0), (0, 0, 255)):
            img = Image.new("RGB", (64, 64), color=color)
            frames.append(img)
        frames[0].save(
            gif_path,
            save_all=True,
            append_images=frames[1:],
            duration=100,
            loop=0,
            format="GIF",
        )
    return gif_path.read_bytes()


@pytest.fixture
def sample_gif_path(fixtures_dir: Path, sample_gif_bytes: bytes) -> Path:
    path = fixtures_dir / "sample.gif"
    if not path.exists():
        path.write_bytes(sample_gif_bytes)
    return path


@pytest.fixture
def sample_jpeg_bytes() -> bytes:
    """Minimal JPEG with APP0 + SOF0 so size can be parsed."""
    jpeg = bytearray()
    jpeg.extend(b"\xff\xd8")
    jpeg.extend(b"\xff\xe0")
    jpeg.extend(struct.pack(">H", 16))
    jpeg.extend(b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
    jpeg.extend(b"\xff\xc0")
    jpeg.extend(struct.pack(">H", 11))
    jpeg.extend(b"\x08")
    jpeg.extend(struct.pack(">HH", 100, 80))  # height, width
    jpeg.extend(b"\x01\x01\x11\x00")
    jpeg.extend(b"\xff\xda")
    jpeg.extend(struct.pack(">H", 8))
    jpeg.extend(b"\x01\x01\x00\x00?\x00")
    jpeg.extend(b"\x00" * 32)
    jpeg.extend(b"\xff\xd9")
    return bytes(jpeg)


@pytest.fixture
def sample_mov_bytes() -> bytes:
    """Minimal QuickTime with ftyp + moov(mvhd+trak/tkhd) + mdat."""

    def atom(atom_type: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body) + 8) + atom_type + body

    ftyp = atom(b"ftyp", b"qt  \x00\x00\x00\x00qt  ")
    mvhd = atom(
        b"mvhd",
        bytes(
            [
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x03,
                0xE8,
                0x00,
                0x00,
                0x00,
                0x64,
                0x00,
                0x01,
                0x00,
                0x00,
                0x01,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x01,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x01,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x40,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x02,
            ]
        ),
    )
    tkhd = atom(
        b"tkhd",
        bytes(
            [
                0x00,
                0x00,
                0x00,
                0x0F,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x01,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x64,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x01,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x01,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x40,
                0x00,
                0x00,
                0x00,
                0x00,
                0x64,
                0x00,
                0x00,
                0x00,
                0x64,
                0x00,
                0x00,
            ]
        ),
    )
    trak = atom(b"trak", tkhd)
    moov = atom(b"moov", mvhd + trak)
    mdat = atom(b"mdat", b"\x00" * 64)
    return ftyp + moov + mdat
