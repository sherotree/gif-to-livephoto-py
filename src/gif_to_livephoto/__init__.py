"""
gif-to-livephoto: convert an animated GIF into an iPhone Live Photo (.livp).

Produces a ZIP package containing a JPEG still and an H.264 MOV that share
an Apple Live Photo asset identifier. Requires the system ``ffmpeg`` binary.
"""

from gif_to_livephoto.core import GifToLivePhoto, convert_gif_to_livephoto
from gif_to_livephoto.ffmpeg_utils import FFmpegError, FFmpegNotFoundError

__version__ = "0.1.0"
__all__ = [
    "GifToLivePhoto",
    "convert_gif_to_livephoto",
    "FFmpegError",
    "FFmpegNotFoundError",
]
