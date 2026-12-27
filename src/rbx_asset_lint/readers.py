"""Picks the reader for a file and turns every way a file can be broken into a ReadError."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

from .fbx import read_fbx
from .glb import read_glb
from .images import read_image
from .model import ReadError, Scene

__all__ = ["EXTENSIONS", "ReadError", "read"]

_IMAGES = {".png", ".jpg", ".jpeg", ".tga", ".bmp"}
EXTENSIONS = {".fbx", ".glb"} | _IMAGES


def read(path: Path) -> Scene:
    extension = path.suffix.lower()
    try:
        data = path.read_bytes()
        if data.startswith(b"version https://git-lfs"):
            raise ReadError("this is a Git LFS pointer, not the file itself; run: git lfs pull")
        if extension == ".fbx":
            return read_fbx(data)
        if extension == ".glb":
            return read_glb(data)
        image = read_image(data, path.stem, tga=extension == ".tga")
    except OSError as error:
        raise ReadError(error.strerror or str(error)) from error
    except (struct.error, zlib.error, ArithmeticError, AttributeError, LookupError, RecursionError, TypeError,
            ValueError) as error:
        raise ReadError("corrupt or truncated file (%s)" % type(error).__name__) from error
    if image is None:
        raise ReadError("not a valid %s image" % extension[1:].upper())
    return Scene(images=[image])
