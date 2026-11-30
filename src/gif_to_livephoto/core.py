"""Core GIF → Live Photo conversion API."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import BinaryIO, Optional, Union

from gif_to_livephoto.ffmpeg_utils import convert_gif_to_mov, extract_gif_frame
from gif_to_livephoto.livephoto import (
    add_livephoto_still_metadata,
    add_livephoto_video_metadata,
    create_asset_identifier,
    package_livp,
)

PathLike = Union[str, Path]
GifSource = Union[str, Path, bytes, BinaryIO]


class GifToLivePhoto:
    """Convert an animated GIF into an iPhone-importable ``.livp`` Live Photo.

    Example:
        >>> converter = GifToLivePhoto("animation.gif")
        >>> converter.convert("output.livp")
    """

    def __init__(self, gif_source: GifSource):
        """Load GIF bytes from a path, ``bytes``, or file-like object."""
        self.gif_data = self._load_gif(gif_source)
        self._asset_id: Optional[str] = None
        self._mov_data: Optional[bytes] = None
        self._jpeg_data: Optional[bytes] = None

    @staticmethod
    def _load_gif(source: GifSource) -> bytes:
        if isinstance(source, (str, Path)):
            return Path(source).read_bytes()
        if isinstance(source, bytes):
            return source
        if hasattr(source, "read"):
            data = source.read()
            if not isinstance(data, (bytes, bytearray)):
                raise TypeError("file-like gif_source must yield bytes")
            return bytes(data)
        raise TypeError("gif_source must be a path, bytes, or file-like object")

    def convert(
        self,
        output_path: Optional[PathLike] = None,
        max_duration: float = 3.0,
        quality: int = 23,
    ) -> Optional[bytes]:
        """Convert the GIF to a ``.livp`` file or return bytes.

        Args:
            output_path: Destination path. When ``None``, return ``.livp`` bytes.
            max_duration: Cap the movie length in seconds (default 3.0).
            quality: ffmpeg x264 CRF (lower is higher quality; default 23).

        Returns:
            ``.livp`` bytes when ``output_path`` is ``None``, otherwise ``None``.
        """
        livp_data = self.to_bytes(max_duration=max_duration, quality=quality)

        if output_path is None:
            return livp_data

        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(livp_data)
        return None

    def to_bytes(self, max_duration: float = 3.0, quality: int = 23) -> bytes:
        """Convert and return ``.livp`` archive bytes."""
        with tempfile.TemporaryDirectory(prefix="gif-to-livephoto-") as tmpdir:
            tmp = Path(tmpdir)
            gif_path = tmp / "input.gif"
            mov_path = tmp / "video.mov"
            jpeg_path = tmp / "still.jpg"

            gif_path.write_bytes(self.gif_data)
            convert_gif_to_mov(gif_path, mov_path, max_duration=max_duration, quality=quality)
            extract_gif_frame(gif_path, jpeg_path)

            self._mov_data = mov_path.read_bytes()
            self._jpeg_data = jpeg_path.read_bytes()
            self._asset_id = create_asset_identifier()

            mov_with_meta = add_livephoto_video_metadata(self._mov_data, self._asset_id)
            jpeg_with_meta = add_livephoto_still_metadata(self._jpeg_data, self._asset_id)
            return package_livp(jpeg_with_meta, mov_with_meta)

    def get_asset_id(self) -> Optional[str]:
        """UUID that pairs the still and movie after a successful convert."""
        return self._asset_id

    def get_video_preview(self) -> Optional[bytes]:
        """Raw MOV bytes before Live Photo metadata injection."""
        return self._mov_data

    def get_still_preview(self) -> Optional[bytes]:
        """Raw JPEG bytes before Live Photo metadata injection."""
        return self._jpeg_data


def convert_gif_to_livephoto(
    gif_source: GifSource,
    output_path: Optional[PathLike] = None,
    max_duration: float = 3.0,
    quality: int = 23,
) -> Optional[bytes]:
    """Convert a GIF to a Live Photo in one call.

    Args:
        gif_source: GIF path, bytes, or file-like object.
        output_path: Output ``.livp`` path; ``None`` returns bytes.
        max_duration: Maximum movie duration in seconds.
        quality: ffmpeg x264 CRF (0–51, lower is better).

    Returns:
        ``.livp`` bytes when ``output_path`` is ``None``, otherwise ``None``.
    """
    return GifToLivePhoto(gif_source).convert(
        output_path=output_path,
        max_duration=max_duration,
        quality=quality,
    )
