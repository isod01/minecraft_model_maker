"""Open a HeartGold/SoulSilver ROM and reach the archives that hold map data."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import ndspy.narc
import ndspy.rom

# Game codes: 4th char is the region (E USA, P Europe, J Japan, K Korea, D/F/I/S Europe langs).
GAMES = {"IPK": "HeartGold", "IPG": "SoulSilver"}

# Archive paths inside HGSS ROMs (same for every region).
HGSS_PATHS = {
    "matrix": "a/0/4/1",      # map matrices: which land data chunk sits where
    "area_data": "a/0/4/2",   # area data (texture sets per area)
    "land_data": "a/0/6/5",   # per-chunk permissions, buildings, 3D model, terrain
    "events": "a/0/3/2",      # warps, NPCs, signs, triggers
    "scripts": "a/0/1/2",
    "text": "a/0/2/7",        # message archives (map names live in one of these)
}
# Message archive that holds location names in HGSS.
HGSS_LOCATION_NAMES_TEXT = 279


class RomError(Exception):
    pass


@dataclass
class Rom:
    path: Path
    nds: ndspy.rom.NintendoDSRom
    game: str
    code: str
    _narcs: dict = field(default_factory=dict)

    @classmethod
    def open(cls, path: str | Path, allow_unknown: bool = False) -> "Rom":
        path = Path(path)
        if not path.is_file():
            raise RomError(f"no such file: {path}")
        nds = ndspy.rom.NintendoDSRom.fromFile(str(path))
        code = nds.idCode.decode("ascii", "replace")
        game = GAMES.get(code[:3])
        if game is None and not allow_unknown:
            raise RomError(
                f"game code {code!r} is not HeartGold (IPK*) or SoulSilver (IPG*). "
                "Only HGSS is supported for now."
            )
        return cls(path=path, nds=nds, game=game or "unknown", code=code)

    def has(self, rom_path: str) -> bool:
        try:
            return self.nds.filenames.idOf(rom_path) is not None
        except Exception:
            return False

    def narc(self, key: str) -> ndspy.narc.NARC:
        if key not in self._narcs:
            rom_path = HGSS_PATHS[key]
            if not self.has(rom_path):
                raise RomError(f"archive {rom_path} ({key}) not found in ROM")
            data = self.nds.getFileByName(rom_path)
            self._narcs[key] = ndspy.narc.NARC(data)
        return self._narcs[key]

    def count(self, key: str) -> int | None:
        try:
            return len(self.narc(key).files)
        except RomError:
            return None

    def arm9_blobs(self) -> list[bytes]:
        """Decompressed ARM9 code sections (falls back to the raw ARM9 bytes)."""
        blobs = []
        try:
            main = self.nds.loadArm9()
            blobs = [bytes(s.data) for s in main.sections]
        except Exception:
            pass
        raw = bytes(self.nds.arm9)
        if raw not in blobs:
            blobs.append(raw)
        return blobs
