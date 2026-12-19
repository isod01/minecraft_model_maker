"""Step 1: read every map from the ROM into plain Python data."""
from __future__ import annotations

from dataclasses import dataclass, field

from . import gen4text
from .headers import Limits, MapHeader, find_header_table, read_headers
from .landdata import LandData, parse_land_data
from .matrix import EMPTY, Matrix, parse_matrix
from .rom import HGSS_LOCATION_NAMES_TEXT, Rom


@dataclass
class Extraction:
    rom: Rom
    matrices: list[Matrix] = field(default_factory=list)
    land: dict[int, LandData] = field(default_factory=dict)
    headers: list[MapHeader] = field(default_factory=list)
    header_table: tuple[int, int, int] | None = None  # (blob index, offset, count)
    location_names: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    def name_of(self, h: MapHeader) -> str:
        if 0 <= h.location_name < len(self.location_names):
            return self.location_names[h.location_name]
        return f"location {h.location_name}"

    def maps(self) -> list[dict]:
        out = []
        for h in self.headers:
            entry = {
                "id": h.index,
                "name": self.name_of(h),
                "matrix": h.matrix,
                "events": h.events,
                "script": h.script,
                "wild": None if h.wild == 0xFF else h.wild,
                "area_data": h.area_data,
            }
            if h.matrix < len(self.matrices):
                m = self.matrices[h.matrix]
                cells = []
                for x, y in m.cells():
                    land = m.land[y][x]
                    if land == EMPTY:
                        continue
                    if m.headers is not None and m.headers[y][x] != h.index:
                        continue
                    cells.append({"x": x, "y": y, "land": land})
                entry["matrix_name"] = m.name
                entry["matrix_size"] = [m.width, m.height]
                entry["outdoor_guess"] = h.matrix == 0
                entry["cells"] = cells
                entry["walkable_tiles"] = sum(
                    self.land[c["land"]].walkable_count for c in cells if c["land"] in self.land
                )
            out.append(entry)
        return out


def extract(rom: Rom) -> Extraction:
    ex = Extraction(rom)

    for i, data in enumerate(rom.narc("matrix").files):
        try:
            ex.matrices.append(parse_matrix(data, i))
        except ValueError as err:
            ex.problems.append(str(err))
            ex.matrices.append(Matrix(i, 1, 1, "?", None, None, [[EMPTY]]))

    for i, data in enumerate(rom.narc("land_data").files):
        try:
            ex.land[i] = parse_land_data(data, i)
        except ValueError as err:
            ex.problems.append(str(err))

    try:
        texts = rom.narc("text").files
        ex.location_names = gen4text.decode_archive(texts[HGSS_LOCATION_NAMES_TEXT])
    except Exception as err:  # names are nice to have, never fatal
        ex.problems.append(f"location names not decoded: {err}")

    limits = Limits(
        matrices=len(ex.matrices), events=rom.count("events"), scripts=rom.count("scripts"),
        texts=rom.count("text"), area_data=rom.count("area_data"),
        names=len(ex.location_names) or None,
    )
    best = None
    for bi, blob in enumerate(rom.arm9_blobs()):
        found = find_header_table(blob, limits)
        if found and (best is None or found[1] > best[2]):
            best = (bi, found[0], found[1], blob)
    if best:
        bi, off, count, blob = best
        ex.header_table = (bi, off, count)
        ex.headers = read_headers(blob, off, count)
    else:
        ex.problems.append("map header table not found in ARM9")
    return ex
