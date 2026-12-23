# Switching between gfortran and flang on macOS

Written 2026-12-23, for the `f2py` branch. Tested on osx-arm64 with Homebrew's flang 23.1.8, meson 1.13 and the pixi environment's gfortran 15.3. Flang has not been tested on Windows. See also "Flang" in `claude_windows_handoff_2026_12_21.md`.

The `FC` environment variable chooses the compiler when a build is first set up. If it is not set, the pixi environment uses its own gfortran, so `pixi run test`, `pixi run install` and `pixi run test-python` use gfortran.

Run all the commands below from the root of the repository.

## Set up flang, once

conda-forge has no flang for osx-arm64, so install it with Homebrew. It brings LLVM with it, which is large.

```
brew install flang
```

Meson 1.13 cannot set up flang 23 directly: its compiler check passes clang-only `-Werror` options that flang rejects. Save this wrapper as `~/bin/flang-meson`:

```bash
#!/bin/bash
# drop the clang-only options that meson's compiler check passes
args=()
for x in "$@"; do
  case "$x" in
    -Werror=implicit-function-declaration|-Werror=unknown-warning-option|-Werror=unused-command-line-argument|-Werror=ignored-optimization-argument) ;;
    *) args+=("$x") ;;
  esac
done
exec /opt/homebrew/bin/flang "${args[@]}"
```

and make it executable:

```
chmod +x ~/bin/flang-meson
```

## `execld`

Meson remembers the compiler of each build folder, so changing `FC` has no effect on an existing one. Give flang its own folder; git ignores names that start with `work`.

```bash
# gfortran, in build/
pixi run test

# flang, in work-flang/
FC=~/bin/flang-meson pixi run meson setup work-flang
pixi run meson compile -C work-flang
pixi run meson test -C work-flang --print-errorlogs
```

Only the `setup` line needs `FC`. The two builds can exist side by side. The test requires an exact match with the reference output for gfortran, and applies `limits.json` for flang.

## Python package

Only one version can be installed at a time, so switch by installing again.

```bash
# flang
FC=~/bin/flang-meson LDFLAGS=-L/opt/homebrew/opt/flang/lib pixi run install
pixi run python p3_microphysics/tests/check_python.py --limits

# back to gfortran
pixi run install
```

- `LDFLAGS` tells the linker where Homebrew keeps flang's runtime library.
- Do not use `pixi run test-python` for flang. It installs the package again, with gfortran if `FC` is not set, and requires an exact match, which flang does not give for 3TT.
- Restart any open notebook kernel after switching.
- Set `FC` on the command line, as above, not with `export`. Otherwise later installs use flang without saying so.

To see which compiler the installed package was built with:

```
otool -L .pixi/envs/default/lib/python3.15/site-packages/p3_microphysics/_p3_kin1d*.so
```

This lists `libgfortran` for gfortran, or `libflang_rt` for flang.

## Results with flang

`execld` and the Python package give the same results, compared here with the gfortran reference output to the digits `execld` prints:

| Configuration | Result |
|---|---|
| 1FF, 1TT, 2TT | Identical |
| 3TT | 5% of values differ, by at most 7% of a column's maximum; within `limits.json` |

## What was tested

The `execld` commands were run as above, but with the wrapper and build folder in a temporary directory. The Python package was installed with the same `FC`, `LDFLAGS` and pip options as `pixi run install`, but into a temporary folder, not the pixi environment.
