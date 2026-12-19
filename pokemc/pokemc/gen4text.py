"""Best-effort decoder for Gen IV message archives (used for map names).

Only the Latin letters, digits and common punctuation are mapped; anything else
becomes '?'. That is enough for English location names.
"""
from __future__ import annotations

import struct

_CHARS: dict[int, str] = {0x01DE: " "}
for i in range(10):
    _CHARS[0x0121 + i] = chr(ord("0") + i)
for i in range(26):
    _CHARS[0x012B + i] = chr(ord("A") + i)
    _CHARS[0x0145 + i] = chr(ord("a") + i)
_CHARS.update({
    0x01AB: "!", 0x01AC: "?", 0x01AD: ",", 0x01AE: ".", 0x01AF: "…", 0x01B1: "/",
    0x01B2: "‘", 0x01B3: "'", 0x01B4: "“", 0x01B5: "”", 0x01B9: "(", 0x01BA: ")",
    0x01BB: "♂", 0x01BC: "♀", 0x01BD: "+", 0x01BE: "-", 0x01BF: "*", 0x01C0: "#",
    0x01C1: "=", 0x01C2: "&", 0x01C3: "~", 0x01C4: ":", 0x01C5: ";",
    0x0188: "é", 0xE000: "\n",
})
_REVERSE = {v: k for k, v in _CHARS.items()}


def _entry_key(seed: int, i: int) -> int:
    key = (seed * 0x2FD * (i + 1)) & 0xFFFF
    return key | (key << 16)


def decode_archive(data: bytes) -> list[str]:
    count, seed = struct.unpack_from("<HH", data, 0)
    out = []
    for i in range(count):
        key = _entry_key(seed, i)
        off, length = struct.unpack_from("<II", data, 4 + 8 * i)
        off ^= key
        length ^= key
        if off + 2 * length > len(data):
            raise ValueError(f"entry {i} points outside the archive")
        ckey = (0x91BD3 * (i + 1)) & 0xFFFF
        chars = []
        for j in range(length):
            (c,) = struct.unpack_from("<H", data, off + 2 * j)
            c ^= ckey
            ckey = (ckey + 0x493D) & 0xFFFF
            if c == 0xFFFF:
                break
            chars.append(_CHARS.get(c, "?"))
        out.append("".join(chars))
    return out


def encode_archive(strings: list[str], seed: int = 0x1234) -> bytes:
    """Inverse of decode_archive, for tests."""
    count = len(strings)
    table = bytearray()
    body = bytearray()
    base = 4 + 8 * count
    for i, s in enumerate(strings):
        codes = [_REVERSE.get(ch, 0x01AC) for ch in s] + [0xFFFF]
        ckey = (0x91BD3 * (i + 1)) & 0xFFFF
        enc = []
        for c in codes:
            enc.append(c ^ ckey)
            ckey = (ckey + 0x493D) & 0xFFFF
        key = _entry_key(seed, i)
        table += struct.pack("<II", (base + len(body)) ^ key, len(codes) ^ key)
        body += struct.pack(f"<{len(enc)}H", *enc)
    return struct.pack("<HH", count, seed) + bytes(table) + bytes(body)
