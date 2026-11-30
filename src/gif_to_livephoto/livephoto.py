"""Live Photo packaging and Apple metadata injection.

A Live Photo pairs a still image and a short H.264 movie that share the same
asset identifier. This module:

- embeds the asset id in JPEG Exif MakerNote (Apple iOS key 17)
- adds QuickTime ``content.identifier`` metadata and a ``still-image-time``
  track to the MOV
- packages both files as a stored ZIP with the ``.livp`` extension

Native iPhone Live Photos often use HEIC + MOV; this library (matching the
browser tool) produces JPEG + MOV inside ``.livp``, which Photos imports.
"""

from __future__ import annotations

import base64
import io
import re
import struct
import uuid
import zipfile
from typing import Dict, List, Tuple

_ASSET_ID_RE = re.compile(
    r"^[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}$"
)

# still-image-time track bytes matching AVFoundation output (see browser tool).
_STILL_IMAGE_TIME_TRAK = base64.b64decode(
    "AAACPHRyYWsAAABcdGtoZAAAAA/m/Stm5v0rZgAAAAIAAAAAAAAAAQAAAAAAAAAAAAAAAAAAAAAAAQ"
    "AAAAAAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAACRlZHRzAAAAHGVsc3QA"
    "AAAAAAAAAQAAAAEAAAAAAAEAAAAAAbRtZGlhAAAAIG1kaGQAAAAA5v0rZub9K2YAAAJYAAAAAVXEAAAA"
    "AAA0aGRscgAAAABtaGxybWV0YWFwcGwAAAABAAAAABNDb3JlIE1lZGlhIE1ldGFkYXRhAAABWG1pbmYA"
    "AAAgZ21oZAAAABhnbWluAAAAAABAgACAAIAAAAAAAAAAADhoZGxyAAAAAGRobHJhbGlzYXBwbAAAAAAA"
    "AAAAF0NvcmUgTWVkaWEgRGF0YSBIYW5kbGVyAAAAJGRpbmYAAAAcZHJlZgAAAAAAAAABAAAADGFsaXMA"
    "AAABAAAA1HN0YmwAAABwc3RzZAAAAAAAAAABAAAAYG1lYngAAAAAAAAAAQAAAFBrZXlzAAAASAAAAAEA"
    "AAAwa2V5ZG1kdGFjb20uYXBwbGUucXVpY2t0aW1lLnN0aWxsLWltYWdlLXRpbWUAAAAQZHR5cAAAAAAA"
    "AABBAAAAGHN0dHMAAAAAAAAAAQAAAAEAAAABAAAAHHN0c2MAAAAAAAAAAQAAAAEAAAABAAAAAQAAABRz"
    "dHN6AAAAAAAAAAkAAAABAAAAFHN0Y28AAAAAAAAAAQABhl8="
)

_STILL_SAMPLE = bytes([0x00, 0x00, 0x00, 0x09, 0x00, 0x00, 0x00, 0x01, 0xFF])


def create_asset_identifier() -> str:
    """Return a new uppercase UUID used to pair the still and the movie."""
    return str(uuid.uuid4()).upper()


def add_livephoto_still_metadata(jpeg_data: bytes, asset_id: str) -> bytes:
    """Inject Apple Live Photo MakerNote into a JPEG still.

    Args:
        jpeg_data: JPEG image bytes (SOI must be present).
        asset_id: Uppercase UUID shared with the movie.

    Returns:
        JPEG bytes with an Exif APP1 segment containing the MakerNote.

    Raises:
        ValueError: If the JPEG or asset id is invalid.
    """
    _assert_asset_id(asset_id)

    if len(jpeg_data) < 4 or jpeg_data[0] != 0xFF or jpeg_data[1] != 0xD8:
        raise ValueError("Could not build the Live Photo still image.")

    width, height = _jpeg_size(jpeg_data)
    exif = _create_exif_segment(asset_id, width, height)
    insert_at = _app0_end(jpeg_data)
    return jpeg_data[:insert_at] + exif + jpeg_data[insert_at:]


def add_livephoto_video_metadata(mov_data: bytes, asset_id: str) -> bytes:
    """Add content-identifier meta and still-image-time track to a MOV.

    Args:
        mov_data: H.264 QuickTime / MOV bytes.
        asset_id: Uppercase UUID shared with the still.

    Returns:
        Modified MOV bytes Photos can pair with the still.

    Raises:
        ValueError: If the MOV structure or asset id is invalid.
    """
    _assert_asset_id(asset_id)

    atoms = _top_level_atoms(mov_data)
    moov = next((atom for atom in atoms if atom["type"] == "moov"), None)
    if moov is None:
        raise ValueError("Encoded video is missing a movie header.")

    sample_offset = moov["offset"] + 8
    sample_mdat = _atom(b"mdat", _STILL_SAMPLE)

    moov_bytes = bytearray(mov_data[moov["offset"] : moov["offset"] + moov["size"]])
    track_id = _max_track_id(moov_bytes) + 1
    _update_next_track_id(moov_bytes, track_id + 1)

    trak = _still_image_time_track(track_id, sample_offset)
    meta = _content_identifier_meta(asset_id)

    grown = bytes(moov_bytes) + trak + meta
    grown = struct.pack(">I", len(grown)) + grown[4:]

    return (
        mov_data[: moov["offset"]]
        + sample_mdat
        + grown
        + mov_data[moov["offset"] + moov["size"] :]
    )


def package_livp(jpeg_data: bytes, mov_data: bytes) -> bytes:
    """Package a paired JPEG + MOV into a ``.livp`` ZIP archive.

    The archive uses store (no compression) and the conventional names
    ``IMG_0001.JPG`` and ``IMG_0001.MOV``.
    """
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.writestr("IMG_0001.JPG", jpeg_data)
        zf.writestr("IMG_0001.MOV", mov_data)
    return output.getvalue()


def _assert_asset_id(asset_id: str) -> None:
    if not _ASSET_ID_RE.match(asset_id):
        raise ValueError("Live Photo asset id is invalid.")


def _jpeg_size(jpeg_data: bytes) -> Tuple[int, int]:
    offset = 2
    while offset + 9 < len(jpeg_data):
        if jpeg_data[offset] != 0xFF:
            break
        marker = jpeg_data[offset + 1]

        if marker in (0xC0, 0xC2):
            height = (jpeg_data[offset + 5] << 8) | jpeg_data[offset + 6]
            width = (jpeg_data[offset + 7] << 8) | jpeg_data[offset + 8]
            if width > 0 and height > 0:
                return width, height

        if marker in (0xDA, 0xD9):
            break

        length = (jpeg_data[offset + 2] << 8) | jpeg_data[offset + 3]
        if length < 2:
            break
        offset += 2 + length

    raise ValueError("Could not read the still image size.")


def _app0_end(jpeg_data: bytes) -> int:
    if len(jpeg_data) >= 6 and jpeg_data[2] == 0xFF and jpeg_data[3] == 0xE0:
        length = (jpeg_data[4] << 8) | jpeg_data[5]
        return 4 + length
    return 2


def _create_exif_segment(asset_id: str, width: int, height: int) -> bytes:
    note = bytearray(69)
    note[0:9] = b"Apple iOS"
    note[11] = 1
    note[12:14] = b"MM"
    note[15] = 1
    note[17] = 0x11
    note[19] = 2
    note[23] = 37
    note[27] = 0x20
    note[32:69] = asset_id.encode("ascii")

    maker_offset = 0x50
    tiff = bytearray(maker_offset + len(note))
    tiff[0:2] = b"MM"
    struct.pack_into(">H", tiff, 2, 42)
    struct.pack_into(">I", tiff, 4, 8)
    struct.pack_into(">H", tiff, 8, 1)
    struct.pack_into(">H", tiff, 10, 0x8769)  # Exif IFD pointer
    struct.pack_into(">H", tiff, 12, 4)
    struct.pack_into(">I", tiff, 14, 1)
    struct.pack_into(">I", tiff, 18, 26)
    struct.pack_into(">H", tiff, 26, 4)
    _write_tiff_entry(tiff, 28, 0x927C, 7, len(note), maker_offset)
    _write_tiff_entry(tiff, 40, 0xA001, 3, 1, 1 << 16)
    _write_tiff_entry(tiff, 52, 0xA002, 4, 1, width)
    _write_tiff_entry(tiff, 64, 0xA003, 4, 1, height)
    tiff[maker_offset:] = note

    payload = b"Exif\x00\x00" + bytes(tiff)
    segment = bytearray(4 + len(payload))
    segment[0] = 0xFF
    segment[1] = 0xE1
    struct.pack_into(">H", segment, 2, len(payload) + 2)
    segment[4:] = payload
    return bytes(segment)


def _write_tiff_entry(
    buffer: bytearray, offset: int, tag: int, entry_type: int, count: int, value: int
) -> None:
    struct.pack_into(">HHII", buffer, offset, tag, entry_type, count, value)


def _atom(atom_type: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body) + 8) + atom_type + body


def _top_level_atoms(data: bytes) -> List[Dict[str, object]]:
    atoms: List[Dict[str, object]] = []
    offset = 0

    while offset + 8 <= len(data):
        size = struct.unpack_from(">I", data, offset)[0]
        header = 8

        if size == 1:
            if offset + 16 > len(data):
                break
            size = struct.unpack_from(">Q", data, offset + 8)[0]
            header = 16

        if size < header or offset + size > len(data):
            raise ValueError("Encoded video structure is invalid.")

        atom_type = data[offset + 4 : offset + 8].decode("ascii", errors="replace")
        atoms.append({"type": atom_type, "offset": offset, "size": size})
        offset += size

    return atoms


def _max_track_id(moov: bytes) -> int:
    max_id = 0
    for index in range(len(moov) - 20):
        if moov[index : index + 4] != b"tkhd":
            continue
        version = moov[index + 4]
        id_offset = index + (24 if version == 1 else 16)
        if id_offset + 4 <= len(moov):
            track_id = struct.unpack_from(">I", moov, id_offset)[0]
            max_id = max(max_id, track_id)
    return max_id


def _update_next_track_id(moov: bytearray, next_id: int) -> None:
    offset = 8
    while offset + 8 <= len(moov):
        size = struct.unpack_from(">I", moov, offset)[0]
        if size < 8 or offset + size > len(moov):
            break
        if moov[offset + 4 : offset + 8] == b"mvhd":
            next_at = offset + size - 4
            current = struct.unpack_from(">I", moov, next_at)[0]
            struct.pack_into(">I", moov, next_at, max(current, next_id))
            return
        offset += size
    raise ValueError("Encoded video is missing a movie header.")


def _still_image_time_track(track_id: int, sample_offset: int) -> bytes:
    trak = bytearray(_STILL_IMAGE_TIME_TRAK)
    struct.pack_into(">I", trak, 28, track_id)
    struct.pack_into(">I", trak, len(trak) - 4, sample_offset)
    return bytes(trak)


def _content_identifier_meta(asset_id: str) -> bytes:
    key = b"com.apple.quicktime.content.identifier"
    hdlr = _atom(
        b"hdlr",
        struct.pack(">II", 0, 0) + b"mdta" + bytes(12) + struct.pack(">H", 0),
    )
    key_entry = struct.pack(">I", 8 + len(key)) + b"mdta" + key
    keys = _atom(b"keys", struct.pack(">II", 0, 1) + key_entry)
    value = _atom(b"data", struct.pack(">II", 1, 0) + asset_id.encode("ascii"))
    item = struct.pack(">II", 8 + len(value), 1) + value
    ilst = _atom(b"ilst", item)
    return _atom(b"meta", hdlr + keys + ilst)
