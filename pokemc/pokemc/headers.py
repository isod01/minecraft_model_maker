"""Map headers: one record per map, tying a matrix, events, scripts and a name together.

HGSS keeps them as a table of 24-byte records in ARM9 code. Its address differs by
region, so we find it by scanning for the longest run of records whose ids all fit
the archives in this ROM.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

RECORD = 24
_FMT = "<BBHHHHHHHHBBI"  # HGSS layout, 24 bytes


@dataclass
class MapHeader:
    index: int
    wild: int
    area_data: int
    coords: int
    matrix: int
    script: int
    level_script: int
    text: int
    music_day: int
    music_night: int
    events: int
    location_name: int
    area_props: int
    flags: int

    @classmethod
    def unpack(cls, index: int, data: bytes, offset: int) -> "MapHeader":
        return cls(index, *struct.unpack_from(_FMT, data, offset))


@dataclass
class Limits:
    matrices: int | None = None
    events: int | None = None
    scripts: int | None = None
    texts: int | None = None
    area_data: int | None = None
    names: int | None = None

    def ok(self, h: MapHeader) -> bool:
        checks = [
            (h.matrix, self.matrices), (h.events, self.events), (h.script, self.scripts),
            (h.level_script, self.scripts), (h.text, self.texts), (h.area_data, self.area_data),
            (h.location_name, self.names),
        ]
        if all(limit is None for _, limit in checks):
            return False
        return all(limit is None or value < limit for value, limit in checks)


def find_header_table(blob: bytes, limits: Limits, min_run: int = 50) -> tuple[int, int] | None:
    """Return (offset, count) of the longest valid header run in blob, or None."""
    n = len(blob)
    best = (0, 0)
    for phase in range(0, RECORD, 4):
        run = 0
        start = None
        off = phase
        while off + RECORD <= n:
            if limits.ok(MapHeader.unpack(0, blob, off)):
                if run == 0:
                    start = off
                run += 1
                if run > best[1]:
                    best = (start, run)
            else:
                run = 0
            off += RECORD
    return best if best[1] >= min_run else None


def read_headers(blob: bytes, offset: int, count: int) -> list[MapHeader]:
    return [MapHeader.unpack(i, blob, offset + i * RECORD) for i in range(count)]
