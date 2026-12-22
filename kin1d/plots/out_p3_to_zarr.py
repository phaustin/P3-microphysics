"""Convert kinematic driver output (out_p3.dat) to a zarr store.

    python out_p3_to_zarr.py [INFILE] [OUTFILE] [--overwrite]

INFILE defaults to out_p3.dat, and OUTFILE to INFILE with the suffix .zarr.
Read the result with xarray.open_zarr(OUTFILE).

The column layout is the one plot_kin1d.py uses, completed from the write
statements in cld1d.f90: 15 general columns, then 8 columns for each ice
category. Rows run over height, top first, within each output time. The numbers
of levels, times and ice categories are worked out from the file.

Values are stored as the driver wrote them, without plot_kin1d.py's conversions
to g kg-1, mm and log10. Units are those declared in microphy_p3.f90; note that
number fields are per kg, although plot_kin1d.py labels them "# m-3".
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import xarray as xr

# column: (name, units, long name)
SURFACE = {
    2: ("prt_liq", "mm h-1", "liquid precipitation rate"),
    3: ("prt_sol", "mm h-1", "solid precipitation rate"),
}
PROFILES = {
    1: ("w", "m s-1", "vertical air velocity"),
    4: ("ze", "dBZ", "equivalent reflectivity"),
    5: ("temp", "degC", "air temperature"),
    6: ("qc", "kg kg-1", "cloud mass mixing ratio"),
    7: ("qr", "kg kg-1", "rain mass mixing ratio"),
    8: ("nc", "kg-1", "cloud number mixing ratio"),
    9: ("nr", "kg-1", "rain number mixing ratio"),
    10: ("qitot_sum", "kg kg-1", "total ice mass mixing ratio, all categories"),
    11: ("nitot_sum", "kg-1", "total ice number mixing ratio, all categories"),
}
# The driver computes these only for one ice category, and otherwise writes zeros
ONE_CATEGORY_PROFILES = {
    12: ("frim", "1", "rime mass fraction of ice, excluding liquid"),
    13: ("fliq", "1", "liquid mass fraction of ice"),
    14: ("dmr", "m", "mean-mass diameter of rain"),
}
FIRST_ICE_COLUMN = 15
ICE = [
    ("qitot", "kg kg-1", "ice total mass mixing ratio"),
    ("qirim", "kg kg-1", "ice rime mass mixing ratio"),
    ("qiliq", "kg kg-1", "ice liquid mass mixing ratio"),
    ("nitot", "kg-1", "ice number mixing ratio"),
    ("birim", "m3 kg-1", "ice rime volume mixing ratio"),
    ("zitot", "m6 kg-1", "ice sixth-moment mixing ratio"),
    ("rhoi", "kg m-3", "bulk density of ice"),
    ("di", "m", "mean diameter of ice"),
]


def read(infile, output_interval=1.0):
    """Return the contents of an out_p3.dat file as an xarray Dataset."""
    data = np.loadtxt(infile, ndmin=2)
    nrows, ncols = data.shape

    ncat, extra = divmod(ncols - FIRST_ICE_COLUMN, len(ICE))
    if ncat < 1 or extra:
        raise ValueError(f"{infile}: {ncols} columns do not fit 15 + 8 per ice category")

    # Height falls from row to row until the next output time starts
    starts = np.flatnonzero(np.diff(data[:, 0]) > 0) + 1
    nk = int(starts[0]) if starts.size else nrows
    if nrows % nk:
        raise ValueError(f"{infile}: {nrows} rows is not a multiple of {nk} levels; is it truncated?")
    data = data.reshape(-1, nk, ncols)
    height = data[0, :, 0]
    if not (data[:, :, 0] == height).all():
        raise ValueError(f"{infile}: heights differ between output times")

    def variable(dims, values, units, long_name):
        # The driver works in single precision and prints five digits
        return dims, values.astype("float32"), {"units": units, "long_name": long_name}

    variables = {}
    for col, (name, units, long_name) in SURFACE.items():
        if not (data[:, :, col] == data[:, :1, col]).all():
            raise ValueError(f"{infile}: {name} (column {col}) varies with height")
        variables[name] = variable(("time",), data[:, 0, col], units, long_name)

    profiles = PROFILES | (ONE_CATEGORY_PROFILES if ncat == 1 else {})
    for col, (name, units, long_name) in profiles.items():
        variables[name] = variable(("time", "height"), data[:, :, col], units, long_name)

    ice = data[:, :, FIRST_ICE_COLUMN:].reshape(-1, nk, ncat, len(ICE))
    for i, (name, units, long_name) in enumerate(ICE):
        variables[name] = variable(("time", "height", "category"), ice[..., i], units, long_name)

    return xr.Dataset(
        variables,
        coords={
            # The first output is one interval into the run, not at time zero
            "time": ("time", output_interval * np.arange(1, data.shape[0] + 1),
                     {"long_name": "time since start of run, in minutes"}),
            "height": ("height", height, {"units": "m", "long_name": "height above ground"}),
            "category": ("category", np.arange(1, ncat + 1), {"long_name": "ice category"}),
        },
        attrs={"title": "P3 kinematic driver output", "source_file": Path(infile).name},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("infile", nargs="?", type=Path, default=Path("out_p3.dat"))
    parser.add_argument("outfile", nargs="?", type=Path)
    parser.add_argument("--overwrite", action="store_true", help="replace OUTFILE if it exists")
    parser.add_argument("--output-interval", type=float, default=1.0, metavar="MIN",
                        help="minutes between outputs, 'outfreq' in cld1d.f90 (default: 1)")
    args = parser.parse_args()
    outfile = args.outfile or args.infile.with_suffix(".zarr")

    if outfile.exists() and not args.overwrite:
        sys.exit(f"{outfile} already exists; use --overwrite to replace it")
    try:
        ds = read(args.infile, args.output_interval)
    except (OSError, ValueError) as err:
        sys.exit(str(err))
    ds.to_zarr(outfile, mode="w" if args.overwrite else "w-", consolidated=False)
    print(f"{outfile}: " + ", ".join(f"{n} {d}" for d, n in ds.sizes.items()))


if __name__ == "__main__":
    main()
