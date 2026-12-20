# pokemc

Turns the maps in **your own** Pokémon HeartGold or SoulSilver ROM into pixel maps, and then into a Minecraft world.

This is step 1 of the plan: read the ROM and list every map. Your ROM never goes into this repo, and the tool never uploads it anywhere.

## Install

Needs Python 3.11 or newer.

```
cd pokemc
pip install -e .        # or: pip install ndspy
```

## Use

```
pokemc info  path/to/soulsilver.nds    # checks the game and the map archives
pokemc list  path/to/soulsilver.nds    # lists every map, writes out/maps.json
```

Without installing, run `python -m pokemc.cli ...` from this folder instead.

`list` prints a table with one row per map:

- **id:** the map header number.
- **name:** the location name.
- **matrix:** the grid the map belongs to (matrix 0 is the outdoor Johto/Kanto grid).
- **chunks:** how many 32×32 tile chunks the map uses.
- **walk:** the number of walkable tiles.
- **type:** a first guess at outdoor or indoor.

`out/maps.json` holds the same data, plus every matrix and land data chunk.

## The scale dial

`pokemc.toml` sets how many Minecraft blocks one tile becomes per side. The default is `scale = 1`. You can override it with `--scale 2` or `--config my.toml`. The generator (step 5) uses it, and every step records it in its output.

## What is not checked yet

The readers were built from public format notes and tested against a synthetic ROM, not a real cartridge dump yet. If `list` reports problems, or the names look wrong, paste the output into the project thread.

- The map header table is found by scanning ARM9 code. Its address differs between regions.
- Location names use a partial character table and are tuned for English ROMs.

## Tests

```
pip install pytest && python -m pytest tests
```
