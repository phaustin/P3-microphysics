"""Assemble the kinematic driver's data directory: unpack the lookup tables, and run
SAVE_TABLES (built from src/p3_save_tables.f90) to make the binary copies that P3 reads.

usage: prepare_data.py SAVE_TABLES OUTDIR CONFIG SOUNDING LEVELS TABLE.gz [TABLE.gz ...]
"""
import gzip
import shutil
import subprocess
import sys
from pathlib import Path

save_tables, outdir, config, sounding, levels, *tables = map(Path, sys.argv[1:])

for name in ("soundings", "levels", "lookup_tables"):
    (outdir / name).mkdir(parents=True, exist_ok=True)

shutil.copyfile(config, outdir / config.name)
shutil.copyfile(sounding, outdir / "soundings" / sounding.name)
shutil.copyfile(levels, outdir / "levels" / levels.name)
for table in tables:
    with gzip.open(table) as src, open(outdir / "lookup_tables" / table.stem, "wb") as dst:
        shutil.copyfileobj(src, dst, 1 << 20)

# Old binary files would be read, and copied, by save_tables
for old in (outdir / "lookup_tables").glob("*.bin"):
    old.unlink()
runs = [subprocess.Popen([save_tables.resolve(), outdir / "lookup_tables", moments]) for moments in ("2mom", "3mom")]
if any([run.wait() for run in runs]):
    sys.exit("p3_save_tables failed")
