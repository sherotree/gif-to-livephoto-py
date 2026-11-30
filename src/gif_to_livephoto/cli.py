"""Command-line interface for gif-to-livephoto."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from gif_to_livephoto import __version__, convert_gif_to_livephoto
from gif_to_livephoto.ffmpeg_utils import FFmpegError, FFmpegNotFoundError, check_ffmpeg


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gif-to-livephoto",
        description="Convert an animated GIF into an iPhone Live Photo (.livp).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  gif-to-livephoto input.gif output.livp
  gif-to-livephoto animation.gif -d 5.0 -q 20
  gif-to-livephoto --check

System requirements:
  ffmpeg must be installed and available on PATH.
  libheif is not required (output still is JPEG, not HEIC).
""",
    )
    parser.add_argument("input", nargs="?", help="Input GIF file")
    parser.add_argument(
        "output",
        nargs="?",
        help="Output .livp file (default: input name with .livp extension)",
    )
    parser.add_argument(
        "-d",
        "--duration",
        type=float,
        default=3.0,
        metavar="SECONDS",
        help="Maximum video duration in seconds (default: 3.0)",
    )
    parser.add_argument(
        "-q",
        "--quality",
        type=int,
        default=23,
        metavar="CRF",
        help="Video quality CRF 0-51, lower is better (default: 23)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check whether ffmpeg is installed and exit",
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version="%(prog)s {0}".format(__version__),
    )
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.check:
        if check_ffmpeg():
            print("ffmpeg is installed and available")
            return 0
        print("ffmpeg is not installed", file=sys.stderr)
        print("Install ffmpeg:", file=sys.stderr)
        print("  - macOS: brew install ffmpeg", file=sys.stderr)
        print("  - Ubuntu/Debian: sudo apt-get install ffmpeg", file=sys.stderr)
        print("  - Windows: download from https://ffmpeg.org/", file=sys.stderr)
        return 1

    if not args.input:
        parser.error("the following arguments are required: input")

    input_path = Path(args.input)
    if not input_path.is_file():
        print("Error: input file not found: {0}".format(input_path), file=sys.stderr)
        return 1

    output_path = Path(args.output) if args.output else input_path.with_suffix(".livp")

    try:
        convert_gif_to_livephoto(
            input_path,
            output_path,
            max_duration=args.duration,
            quality=args.quality,
        )
    except (FFmpegNotFoundError, FFmpegError, ValueError, OSError) as exc:
        print("Error: {0}".format(exc), file=sys.stderr)
        return 1

    size_mb = output_path.stat().st_size / (1024 * 1024)
    print("Created: {0} ({1:.2f} MB)".format(output_path, size_mb))
    return 0


if __name__ == "__main__":
    sys.exit(main())
