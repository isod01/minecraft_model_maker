"""Land data files: one 32x32 tile chunk of a map."""
from __future__ import annotations

import struct
from dataclasses import dataclass

CHUNK = 32
PERMISSIONS_SIZE = CHUNK * CHUNK * 2
BLOCKED = 0x80


@dataclass
class LandData:
    index: int
    behavior: bytes       # 1024 behaviour bytes (grass, water, ledge, ...), row-major
    collision: bytes      # 1024 collision bytes, 0x80 = blocked
    buildings: bytes
    model: bytes          # NSBMD
    terrain: bytes        # BDHC
    sound: bytes          # BGS (HGSS only)
    layout: str           # which header layout matched

    def walkable(self, x: int, y: int) -> bool:
        return not (self.collision[y * CHUNK + x] & BLOCKED)

    @property
    def walkable_count(self) -> int:
        return sum(1 for c in self.collision if not c & BLOCKED)

    @property
    def building_count(self) -> int:
        return len(self.buildings) // 0x30


def _split(data, start, sizes):
    out, pos = [], start
    for s in sizes:
        out.append(data[pos:pos + s])
        pos += s
    return out, pos


def parse_land_data(data: bytes, index: int = 0) -> LandData:
    """Header: u32 sizes for permissions, buildings, model, terrain. HGSS adds
    u16 0x1234 + u16 bgs_size and the BGS block before the sections."""
    if len(data) < 0x10:
        raise ValueError(f"land data {index}: too short")
    perm, bld, mdl, bdhc = struct.unpack_from("<4I", data, 0)
    candidates = []
    if len(data) >= 0x14:
        sig, bgs = struct.unpack_from("<HH", data, 0x10)
        if sig == 0x1234:
            candidates.append(("hgss", 0x14, bgs))         # size excludes the 4-byte tag
            candidates.append(("hgss-tagged", 0x10, bgs))  # size includes it
    candidates.append(("dppt", 0x10, 0))
    for layout, start, bgs in candidates:
        sound = data[start:start + bgs]
        (p, b, m, t), end = _split(data, start + bgs, (perm, bld, mdl, bdhc))
        if end == len(data) and perm == PERMISSIONS_SIZE:
            return LandData(index, p[0::2], p[1::2], b, m, t, sound, layout)
    raise ValueError(
        f"land data {index}: section sizes perm={perm} bld={bld} model={mdl} bdhc={bdhc} "
        f"do not match file size {len(data)}"
    )
