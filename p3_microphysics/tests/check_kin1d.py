"""Run the kinematic driver in all four configurations and check its output.

    check_kin1d.py EXECLD [--data-dir DIR] [--exact]

Without --exact, each output column passes if the median, the 99th percentile
and the time-height mean of its differences from the reference output, scaled by
the column's largest reference value, are within reference/limits.json. The worst
single point is reported but never fails: P3 has internal thresholds, so a correct
build can differ a lot at isolated points.

To regenerate the reference files, on the reference platform:

    check_kin1d.py EXECLD_FROM_MAKEFILE --write-reference
    check_kin1d.py EXECLD_BUILT_WITH_O2 --write-limits

Windows has its own limits, under "windows" in limits.json, because its rounding
differs from the Mac's by more than -O2 does there. They are WINDOWS_MARGIN times
the differences of a trusted Windows build, and never below the Mac limits. To
regenerate them, on Windows, after any change to the Mac limits:

    check_kin1d.py EXECLD --write-limits
"""
import argparse
import gzip
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

REFERENCE = Path(__file__).resolve().parent / "reference"
CONFIGURATIONS = {
    "1FF": (1, False, False),
    "1TT": (1, True, True),
    "2TT": (2, True, True),
    "3TT": (3, True, True),
}
# The driver prints five significant digits, so rounding alone can reach this.
ROUNDING = 1e-4
WINDOWS = sys.platform == "win32"
WINDOWS_MARGIN = 1.5


def run(execld, name, data_dir):
    ncat, triple_moment, liquid_fraction = CONFIGURATIONS[name]
    env = dict(os.environ)
    if data_dir:
        env["P3_DATA_DIR"] = str(data_dir)
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "p3_config.txt").write_text(
            f"# P3 configuration for kin1D\n\n{ncat}\n"
            f".{str(triple_moment).lower()}.\n.{str(liquid_fraction).lower()}.\n"
        )
        proc = subprocess.run([str(execld)], cwd=tmp, env=env, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        output = Path(tmp, "out_p3.dat")
        # execld can stop on an error and still exit with status 0
        if proc.returncode or "DONE" not in proc.stdout or not output.exists():
            sys.exit(f"{name}: execld failed (status {proc.returncode})\n{proc.stdout[-3000:]}")
        return output.read_bytes().replace(b"\r\n", b"\n")


def table(raw):
    return np.array([line.split() for line in raw.decode().splitlines()], dtype=float)


def differences(raw, reference_raw):
    new, ref = table(raw), table(reference_raw)
    if new.shape != ref.shape:
        sys.exit(f"output has shape {new.shape}, reference has {ref.shape}")
    if not np.isfinite(new).all():
        sys.exit("output contains NaN or infinity")
    scale = np.abs(ref).max(axis=0)
    scale[scale == 0] = 1
    diff = np.abs(new - ref) / scale
    return {
        "median": np.median(diff, axis=0),
        "p99": np.percentile(diff, 99, axis=0),
        "mean": np.abs(new.mean(axis=0) - ref.mean(axis=0)) / scale,
    }, diff


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("execld", type=Path)
    parser.add_argument("--data-dir", type=Path, help="default: $P3_DATA_DIR")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--exact", action="store_true", help="require byte-identical output")
    mode.add_argument("--write-reference", action="store_true")
    mode.add_argument("--write-limits", action="store_true")
    args = parser.parse_args()
    execld = args.execld.resolve()
    data_dir = args.data_dir.resolve() if args.data_dir else None

    with ThreadPoolExecutor() as pool:
        runs = pool.map(lambda name: run(execld, name, data_dir), CONFIGURATIONS)
        outputs = dict(zip(CONFIGURATIONS, runs))

    def reference_path(name):
        return REFERENCE / f"out_p3_{name}.dat.gz"

    if args.write_reference:
        for name, raw in outputs.items():
            reference_path(name).write_bytes(gzip.compress(raw, 9, mtime=0))
        return 0

    limits_path = REFERENCE / "limits.json"
    all_limits = json.loads(limits_path.read_text())
    limits = all_limits["windows"] if WINDOWS and not args.write_limits else all_limits
    failed = False
    for name, raw in outputs.items():
        ref = gzip.decompress(reference_path(name).read_bytes())
        if raw == ref:
            print(f"{name}: identical")
            if not args.write_limits:
                continue
        stats, diff = differences(raw, ref)
        if args.write_limits:
            if WINDOWS:
                new = {k: np.maximum(v * WINDOWS_MARGIN, limits[name][k]) for k, v in stats.items()}
                limits.setdefault("windows", {})[name] = {
                    k: [float(f"{x:.3e}") for x in v] for k, v in new.items()}
                continue
            # 0.1% headroom, so that rounding here never tightens a limit
            limits[name] = {k: [float(f"{x * 1.001:.3e}") for x in v] for k, v in stats.items()}
            continue
        row, col = np.unravel_index(diff.argmax(), diff.shape)
        print(f"{name}: {np.count_nonzero(diff)} of {diff.size} values differ; "
              f"worst point {diff.max():.2e} of column maximum (row {row}, column {col})")
        failed |= args.exact
        for stat, values in stats.items():
            allowed = np.maximum(limits[name][stat], ROUNDING)
            for c in np.flatnonzero(values > allowed):
                print(f"  column {c}: {stat} {values[c]:.2e} exceeds {allowed[c]:.2e}")
                failed = True
    if args.write_limits:
        limits_path.write_text(json.dumps(limits, indent=1) + "\n", newline="\n")
        return 0
    print("FAILED" if failed else "passed")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
