"""Reads the size and channels of an image from its header, without decoding the pixels."""

from __future__ import annotations

import struct
from typing import Optional

from .model import Image

_PNG_CHANNELS = {0: 1, 2: 3, 3: 3, 4: 2, 6: 4}  # a palette (3) holds RGB colors
_JPEG_FRAMES = set(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}


def read_image(data: bytes, name: str, tga: bool = False) -> Optional[Image]:
    """None when the format is not recognized. TGA has no signature, so the caller must announce it."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        width, height, depth, color = struct.unpack_from(">IIBB", data, 16)
        return Image(name, width, height, _PNG_CHANNELS[color], depth)
    if data.startswith(b"\xff\xd8"):
        return _jpeg(data, name)
    if data.startswith(b"BM"):
        if struct.unpack_from("<I", data, 14)[0] == 12:
            width, height, _, bits = struct.unpack_from("<HHHH", data, 18)
        else:
            width, height, _, bits = struct.unpack_from("<iiHH", data, 18)
        return Image(name, width, abs(height), 4 if bits == 32 else 3, 8)
    if tga:
        kind = data[2]
        width, height, bits = struct.unpack_from("<HHB", data, 12)
        if kind in (1, 2, 3, 9, 10, 11) and data[1] < 2 and width and height:
            channels = 1 if kind in (3, 11) else 4 if bits == 32 else 3
            return Image(name, width, height, channels, 8)
    return None


def _jpeg(data: bytes, name: str) -> Optional[Image]:
    offset = 2
    while offset + 4 <= len(data) and data[offset] == 0xFF:
        marker = data[offset + 1]
        if marker == 0xFF:  # fill byte
            offset += 1
            continue
        if marker in _JPEG_FRAMES:
            depth, height, width, channels = struct.unpack_from(">BHHB", data, offset + 4)
            return Image(name, width, height, channels, depth)
        offset += 2 + struct.unpack_from(">H", data, offset + 2)[0]
    return None
