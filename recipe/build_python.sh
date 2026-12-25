#!/bin/bash
set -euxo pipefail

# Use only the flags in p3_microphysics/meson.build, not conda's optimized ones
unset FFLAGS FORTRANFLAGS DEBUG_FFLAGS

# pyproject.toml turns on the Python module; execld and the data are in the other package
$PYTHON -m pip install . -v --no-build-isolation --no-deps -Csetup-args=-Ddriver=false
