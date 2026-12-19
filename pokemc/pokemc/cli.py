"""Command line: pokemc info|list <rom.nds>"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import Config
from .extract import extract
from .rom import HGSS_PATHS, Rom, RomError


def cmd_info(args, cfg: Config) -> int:
    rom = Rom.open(args.rom, allow_unknown=args.any_game)
    print(f"ROM:     {rom.path.name}")
    print(f"Game:    {rom.game} ({rom.code})")
    print(f"Scale:   {cfg.scale} block(s) per tile, {cfg.edition} edition")
    print("Archives:")
    for key, path in HGSS_PATHS.items():
        n = rom.count(key)
        print(f"  {key:10s} {path:8s} {'missing' if n is None else f'{n} files'}")
    return 0


def cmd_list(args, cfg: Config) -> int:
    rom = Rom.open(args.rom, allow_unknown=args.any_game)
    ex = extract(rom)
    maps = ex.maps()
    layouts = {}
    for ld in ex.land.values():
        layouts[ld.layout] = layouts.get(ld.layout, 0) + 1

    print(f"{rom.game} ({rom.code}): {len(ex.matrices)} matrices, "
          f"{len(ex.land)} land data chunks {layouts or ''}, {len(maps)} map headers")
    if ex.header_table:
        bi, off, count = ex.header_table
        print(f"Header table: ARM9 section {bi}, offset 0x{off:X}, {count} records")
    print()
    print(f"{'id':>4}  {'name':28s} {'matrix':>6} {'size':>7} {'chunks':>6} {'walk':>6}  type")
    for m in maps:
        size = "x".join(map(str, m.get("matrix_size", []))) or "?"
        kind = "outdoor?" if m.get("outdoor_guess") else "indoor?"
        print(f"{m['id']:>4}  {m['name'][:28]:28s} {m['matrix']:>6} {size:>7} "
              f"{len(m.get('cells', [])):>6} {m.get('walkable_tiles', 0):>6}  {kind}")

    if ex.problems:
        print(f"\n{len(ex.problems)} problem(s):", file=sys.stderr)
        for p in ex.problems[:20]:
            print(f"  - {p}", file=sys.stderr)
        if len(ex.problems) > 20:
            print(f"  ... and {len(ex.problems) - 20} more (see maps.json)", file=sys.stderr)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    report = {
        "game": rom.game, "code": rom.code, "scale": cfg.scale,
        "header_table": ex.header_table,
        "matrices": [{"id": m.index, "name": m.name, "size": [m.width, m.height],
                      "has_headers": m.headers is not None, "has_heights": m.heights is not None}
                     for m in ex.matrices],
        "land_data": {i: {"layout": ld.layout, "walkable": ld.walkable_count,
                          "buildings": ld.building_count} for i, ld in ex.land.items()},
        "maps": maps,
        "problems": ex.problems,
    }
    (out / "maps.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\nWrote {out / 'maps.json'}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="pokemc", description=__doc__)
    p.add_argument("--config", help="settings file (see pokemc.toml)")
    p.add_argument("--scale", type=int, help="blocks per tile; overrides the config file")
    p.add_argument("--any-game", action="store_true", help="skip the HGSS game code check")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("info", help="check the ROM and show which archives were found")
    s.add_argument("rom")
    s = sub.add_parser("list", help="list every map and write out/maps.json")
    s.add_argument("rom")
    s.add_argument("--out", default="out")
    args = p.parse_args(argv)
    try:
        cfg = Config.load(args.config)
        if args.scale is not None:
            cfg.scale = args.scale
            cfg.validate()
        return {"info": cmd_info, "list": cmd_list}[args.command](args, cfg)
    except (RomError, ValueError, OSError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
