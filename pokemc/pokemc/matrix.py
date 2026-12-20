"""Map matrix files: a grid of land data chunk ids (plus optional headers and heights)."""
from __future__ import annotations

import struct
from dataclasses import dataclass

EMPTY = 0xFFFF


@dataclass
class Matrix:
    index: int
    width: int
    height: int
    name: str
    headers: list[list[int]] | None   # map header id per cell
    heights: list[list[int]] | None   # altitude per cell
    land: list[list[int]]             # land data id per cell, EMPTY = nothing

    def cells(self):
        for y in range(self.height):
            for x in range(self.width):
                yield x, y


def _grid(values, width, height):
    return [list(values[y * width:(y + 1) * width]) for y in range(height)]


def parse_matrix(data: bytes, index: int = 0) -> Matrix:
    """Layout: u8 width, u8 height, u8 has_headers, u8 has_heights, u8 name_len, name,
    [u16 headers w*h], [u8 heights w*h], u16 land ids w*h. Little-endian."""
    if len(data) < 5:
        raise ValueError(f"matrix {index}: too short ({len(data)} bytes)")
    width, height, has_headers, has_heights, name_len = data[:5]
    if width == 0 or height == 0:
        raise ValueError(f"matrix {index}: zero size {width}x{height}")
    name = data[5:5 + name_len].decode("ascii", "replace").rstrip("\x00")
    pos = 5 + name_len
    cells = width * height
    expected = pos + (2 * cells if has_headers else 0) + (cells if has_heights else 0) + 2 * cells
    if len(data) < expected:
        raise ValueError(
            f"matrix {index}: {len(data)} bytes, expected {expected} for {width}x{height} "
            f"(headers={has_headers}, heights={has_heights})"
        )
    headers = heights = None
    if has_headers:
        headers = _grid(struct.unpack_from(f"<{cells}H", data, pos), width, height)
        pos += 2 * cells
    if has_heights:
        heights = _grid(data[pos:pos + cells], width, height)
        pos += cells
    land = _grid(struct.unpack_from(f"<{cells}H", data, pos), width, height)
    return Matrix(index, width, height, name, headers, heights, land)
