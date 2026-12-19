import json
import struct

import pytest

from pokemc import gen4text
from pokemc.cli import main
from pokemc.config import Config
from pokemc.extract import extract
from pokemc.headers import Limits, find_header_table
from pokemc.landdata import parse_land_data
from pokemc.matrix import parse_matrix
from pokemc.rom import Rom, RomError

from synth import build_rom, header_bytes, land_bytes, matrix_bytes


def test_matrix_with_headers_and_heights():
    m = parse_matrix(matrix_bytes(2, 2, [1, 2, 3, 0xFFFF], name="johto",
                                  headers=[5, 5, 6, 6], heights=[0, 1, 2, 3]))
    assert (m.width, m.height, m.name) == (2, 2, "johto")
    assert m.land == [[1, 2], [3, 0xFFFF]]
    assert m.headers == [[5, 5], [6, 6]]
    assert m.heights == [[0, 1], [2, 3]]


def test_matrix_too_short():
    with pytest.raises(ValueError):
        parse_matrix(matrix_bytes(2, 2, [1, 2, 3, 4])[:-2])


@pytest.mark.parametrize("hgss", [True, False])
def test_land_data_layouts(hgss):
    ld = parse_land_data(land_bytes(blocked=range(32), hgss=hgss))
    assert ld.layout == ("hgss" if hgss else "dppt")
    assert ld.walkable_count == 1024 - 32
    assert not ld.walkable(0, 0) and ld.walkable(0, 1)
    assert ld.building_count == 2


def test_land_data_bad_sizes():
    data = bytearray(land_bytes())
    data[0] = 0x10  # wrong permissions size
    with pytest.raises(ValueError):
        parse_land_data(bytes(data))


def test_text_roundtrip():
    names = ["New Bark Town", "Route 29", "Ilex Forest", "Mt. Mortar"]
    assert gen4text.decode_archive(gen4text.encode_archive(names, seed=0xBEEF)) == names


def test_header_scan_finds_longest_run():
    table = b"".join(header_bytes(i % 3, i % 4, i) for i in range(80))
    blob = b"\xff" * 100 + table + b"\xff" * 50
    assert find_header_table(blob, Limits(matrices=3, events=4)) == (100, 80)
    import random
    noise = random.Random(1).randbytes(24 * 200)
    assert find_header_table(noise, Limits(matrices=3, events=4, scripts=10, texts=10)) is None


def test_config_scale_dial(tmp_path):
    cfg_file = tmp_path / "c.toml"
    cfg_file.write_text("[minecraft]\nscale = 3\n")
    assert Config.load(cfg_file).scale == 3
    assert Config.load(None).scale == 1
    cfg_file.write_text("[minecraft]\nscale = 0\n")
    with pytest.raises(ValueError):
        Config.load(cfg_file)


def test_rejects_other_games(tmp_path):
    path = build_rom(tmp_path / "x.nds")
    data = bytearray(path.read_bytes())
    data[0x0C:0x10] = b"ADAE"  # Diamond
    path.write_bytes(bytes(data))
    with pytest.raises(RomError):
        Rom.open(path)


def test_extract_synthetic_rom(tmp_path):
    rom = Rom.open(build_rom(tmp_path / "hg.nds"))
    assert rom.game == "HeartGold"
    ex = extract(rom)
    assert ex.problems == []
    assert ex.header_table[2] == 60
    maps = ex.maps()
    town, route, house = maps[0], maps[1], maps[2]
    assert town["name"] == "New Bark Town" and town["outdoor_guess"]
    assert town["cells"] == [{"x": 0, "y": 0, "land": 0}]
    assert town["walkable_tiles"] == 1024 - 32
    assert route["cells"] == [{"x": 1, "y": 0, "land": 1}]
    assert house["name"] == "Player's House" and not house["outdoor_guess"]
    assert house["walkable_tiles"] == 64


def test_cli_list_writes_json(tmp_path, capsys):
    rom = build_rom(tmp_path / "hg.nds")
    assert main(["--scale", "2", "list", str(rom), "--out", str(tmp_path / "out")]) == 0
    report = json.loads((tmp_path / "out" / "maps.json").read_text())
    assert report["scale"] == 2
    assert report["maps"][1]["name"] == "Route 29"
    assert "New Bark Town" in capsys.readouterr().out
    assert main(["info", str(rom)]) == 0


def test_cli_missing_file(capsys):
    assert main(["info", "/nope.nds"]) == 1
