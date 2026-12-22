#!/bin/bash
set -euxo pipefail

# Use only the flags in p3_microphysics/meson.build, not conda's optimized ones
unset FFLAGS FORTRANFLAGS DEBUG_FFLAGS

meson setup builddir --prefix="$PREFIX" --libdir=lib
meson compile -C builddir -v
meson install -C builddir

for action in activate deactivate; do
  mkdir -p "$PREFIX/etc/conda/$action.d"
  cp "recipe/$action.sh" "$PREFIX/etc/conda/$action.d/p3-microphysics.sh"
done
