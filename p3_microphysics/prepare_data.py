"""Assemble the kinematic driver's data directory, unpacking the lookup tables.

usage: prepare_data.py OUTDIR CONFIG SOUNDING LEVELS TABLE.gz [TABLE.gz ...]
"""
import gzip
import shutil
import sys
from pathlib import Path

outdir, config, sounding, levels, *tables = map(Path, sys.argv[1:])

for name in ("soundings", "levels", "lookup_tables"):
    (outdir / name).mkdir(parents=True, exist_ok=True)

shutil.copyfile(config, outdir / config.name)
shutil.copyfile(sounding, outdir / "soundings" / sounding.name)
shutil.copyfile(levels, outdir / "levels" / levels.name)
for table in tables:
    with gzip.open(table) as src, open(outdir / "lookup_tables" / table.stem, "wb") as dst:
        shutil.copyfileobj(src, dst, 1 << 20)
