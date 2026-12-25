"""P3 microphysics and its kinematic driver, wrapped with f2py.

The Fortran subroutines are described in p3_kin1d.f90, and their Python
signatures in their docstrings, for example print(p3_microphysics.advect.__doc__).
"""
import os
import sys
from pathlib import Path

from ._p3_kin1d import (
    advect,
    init_p3,
    limit_drying,
    microphysics,
    saturation_mixing_ratio,
    sounding_profiles,
    updraft,
)

__version__ = "5.5.2"


def data_dir():
    """Directory of the lookup tables, sounding and levels.

    This is $P3_DATA_DIR if that is set. Otherwise it is the copy installed with this
    package by pip, or the one that the p3-microphysics conda package installs. The latter
    is found without $P3_DATA_DIR because Jupyter may start Python without activating the
    environment.
    """
    if os.environ.get("P3_DATA_DIR"):
        places = [Path(os.environ["P3_DATA_DIR"])]
    else:
        prefix = Path(sys.prefix, "Library") if sys.platform == "win32" else Path(sys.prefix)
        places = [Path(__file__).with_name("p3-microphysics"), prefix / "share/p3-microphysics"]
    for path in places:
        if (path / "lookup_tables").is_dir():
            return path
    raise FileNotFoundError(f"no P3 lookup tables under {' or '.join(map(str, places))}; set P3_DATA_DIR")
