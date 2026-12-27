"""What the readers produce and the rules inspect, whatever the file format."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


class ReadError(Exception):
    """The file cannot be read. The message is shown to the user as is."""


@dataclass
class Mesh:
    name: str
    positions: List[Tuple[float, float, float]]
    faces: List[Tuple[int, ...]]
    uv_sets: List[List[Tuple[float, float]]]
    materials: int  # materials used by at least one face
    influences: List[Dict[str, float]]  # one {bone: weight} per skinned vertex

    @property
    def triangles(self) -> int:
        return sum(len(face) - 2 for face in self.faces if len(face) > 2)


@dataclass
class Image:
    name: str
    width: int
    height: int
    channels: int
    depth: int  # bits per channel


@dataclass
class Scene:
    meshes: List[Mesh] = field(default_factory=list)
    images: List[Image] = field(default_factory=list)
    animations: List[str] = field(default_factory=list)
    bones: Dict[str, Optional[str]] = field(default_factory=dict)  # bone: its parent bone
