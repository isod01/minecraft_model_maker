"""Build a tiny fake HGSS ROM in memory, so tests never need a real game file."""
from __future__ import annotations

import struct

import ndspy.fnt
import ndspy.narc
import ndspy.rom

from pokemc import gen4text
from pokemc.headers import _FMT


def matrix_bytes(width, height, land, name="test", headers=None, heights=None):
    out = bytes([width, height, int(headers is not None), int(heights is not None), len(name)])
    out += name.encode()
    if headers is not None:
        out += struct.pack(f"<{len(headers)}H", *headers)
    if heights is not None:
        out += bytes(heights)
    return out + struct.pack(f"<{len(land)}H", *land)


def land_bytes(blocked=(), hgss=True, behavior=0x00):
    perms = bytearray()
    for i in range(1024):
        perms += bytes([behavior, 0x80 if i in blocked else 0x00])
    buildings = bytes(0x30 * 2)
    model = b"BMD0" + bytes(12)
    terrain = b"BDHC" + bytes(8)
    head = struct.pack("<4I", len(perms), len(buildings), len(model), len(terrain))
    if hgss:
        bgs = bytes(6)
        head += struct.pack("<HH", 0x1234, len(bgs)) + bgs
    return head + bytes(perms) + buildings + model + terrain


def header_bytes(matrix, events, location, script=0, text=0, wild=0xFF, area=0):
    return struct.pack(_FMT, wild, area, 0, matrix, script, script, text, 1000, 1000,
                       events, location, 0, 0)


def build_rom(path, n_headers=60, names=("New Bark Town", "Route 29", "Player's House")):
    # Matrix 0: 2x1 overworld, two headers. Matrix 1: 1x1 house.
    matrices = [
        matrix_bytes(2, 1, [0, 1], name="johto", headers=[0, 1], heights=[0, 0]),
        matrix_bytes(1, 1, [2], name="house"),
    ]
    lands = [land_bytes(blocked=range(32)), land_bytes(), land_bytes(blocked=range(1024 - 64), hgss=False)]
    texts = [b""] * 280
    texts[279] = gen4text.encode_archive(list(names))
    headers = [header_bytes(0, 0, 0), header_bytes(0, 1, 1), header_bytes(1, 2, 2)]
    headers += [header_bytes(1, 2, 2) for _ in range(n_headers - 3)]
    arm9 = bytes(range(256)) * 4 + b"".join(headers) + b"\xff" * 64

    archives = {  # path -> list of files
        ("0", "4", "1"): matrices,
        ("0", "4", "2"): [b"area"] * 5,
        ("0", "6", "5"): lands,
        ("0", "3", "2"): [b"ev"] * 5,
        ("0", "1", "2"): [b"sc"] * 5,
        ("0", "2", "7"): texts,
    }
    files, leaf = [], {}
    for (d0, d1, f), content in archives.items():
        leaf.setdefault(d1, []).append((f, len(files)))
        files.append(ndspy.narc.NARC.fromFilesAndNames(content).save())
    sub = []
    for d1, entries in leaf.items():
        entries.sort()
        # ids within a folder must be consecutive, so re-order the file list to match
        sub.append((d1, entries))
    ordered, folders = [], []
    for d1, entries in sorted(sub):
        first = len(ordered)
        for name, idx in entries:
            ordered.append(files[idx])
        folders.append((d1, ndspy.fnt.Folder(files=[n for n, _ in entries], firstID=first)))
    root = ndspy.fnt.Folder(folders=[("a", ndspy.fnt.Folder(folders=[("0", ndspy.fnt.Folder(folders=folders))]))])

    rom = ndspy.rom.NintendoDSRom()
    rom.idCode = b"IPKE"
    rom.filenames = root
    rom.files = ordered
    rom.arm9 = arm9
    rom.saveToFile(str(path))
    return path
