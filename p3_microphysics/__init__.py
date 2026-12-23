"""P3 microphysics and its kinematic driver, wrapped with f2py.

The Fortran subroutines are described in p3_kin1d.f90, and their Python
signatures in their docstrings, for example print(p3_microphysics.advect.__doc__).
"""
import os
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

    This is $P3_DATA_DIR if that is set, otherwise the copy installed with the package.
    """
    path = Path(os.environ.get("P3_DATA_DIR") or Path(__file__).with_name("p3-microphysics"))
    if not (path / "lookup_tables").is_dir():
        raise FileNotFoundError(f"no P3 lookup tables under {path}; set P3_DATA_DIR")
    return path
