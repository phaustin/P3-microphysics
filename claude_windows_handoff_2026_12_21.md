# P3 meson and conda build: handoff to the Windows laptop

Written 2026-12-21, at the end of the Mac stage; updated the same day with the first Windows results. Branch: `meson-build`.

## Status

| Step | State |
|---|---|
| Meson build of `execld` on osx-arm64 | Done; output byte-identical to the Makefile build in all four configurations |
| Conda package for osx-arm64 | Built (12 MB, 173 MB installed); passes the same test in a clean environment |
| Meson build of `execld` on win-64 | Done with gfortran 15.3; all four configurations run, and `pixi run test` passes with the Windows limits described below |
| Conda package for win-64 | Built (12 MB); passes the same test in a clean environment |
| Edited `check_kin1d.py` on the Mac | **Not rerun yet**; do this before merging |
| Upload to the `eoas_ubc` channel | Not done when this was written |

## Do this on Windows

First, on the Mac: `git push -u origin meson-build`.

Then, on the laptop, install [pixi](https://pixi.sh) and git, and:

```
git clone https://github.com/phaustin/P3-microphysics.git
cd P3-microphysics
git switch meson-build
pixi run test
```

`pixi run test` installs the compiler, builds `execld`, runs the four configurations and checks the output. If it passes:

```
pixi run package
pixi exec -s anaconda-client anaconda login
pixi exec -s anaconda-client anaconda upload -u eoas_ubc output\win-64\<package>.conda
```

There is no need to unzip the lookup tables or create any links: the build unpacks the committed `.gz` files itself.

## Decisions

1. Meson builds only `execld`, the 1D kinematic driver. A Python (f2py) extension for climlab is a later, separate stage and needs a hand-written wrapper around `p3_main`.
2. The layout follows `climlab-sbm-convection`, but the Fortran is compiled where it already is, so upstream P3 merges stay simple.
3. `kin1d/Makefile` stays unchanged, as the reference build.
4. On Windows, gfortran comes first (`gfortran_win-64`, pinned to 15.x like the Mac); flang is the second target.
5. The package uses the Makefile's flags: `-cpp -DTIMING_P3 -g -fbounds-check`, unoptimized. `-O0` is stated explicitly, and conda's `FFLAGS` are cleared.
6. The recipe is a rattler-build `recipe.yaml` in this repo. The package is `p3-microphysics` 5.5.2 and includes all the lookup tables.
7. Packages are built by hand on each laptop and uploaded to `eoas_ubc`; no CI yet.
8. P3 states no license, and the recipe says so. Ask the authors for one before any move to conda-forge.

## What changed in the repo

- `kin1d/src/cld1d.f90`: reads its tables, sounding and levels from `P3_DATA_DIR` if that is set, otherwise from the working directory as before. This is the only Fortran change; its output was confirmed identical to the unedited driver's.
- `meson.build`, `p3_microphysics/`: the build, the script that assembles the data directory, and the output check with its reference files.
- `recipe/`: the conda recipe, with `build.bat` and `.bat`/`.ps1` activation scripts for Windows. The activation scripts set `P3_DATA_DIR`.
- `pixi.toml`: `win-64` platform, build tools, and the `setup`, `build`, `test` and `package` tasks.
- `pyproject.toml`: allows a pip wheel build. One was built on the Mac, but not installed or tested.
- `README.md`, `GLOSSARY.md`: build instructions and project terms.

## How the output check works

`p3_microphysics/tests/check_kin1d.py` requires a byte-identical match on osx-arm64. Elsewhere, for each output column it takes the median, 99th percentile and time-height mean of the differences from the reference, scaled by the column maximum. Each must be no larger than the difference that adding `-O2` causes on the Mac, or 0.01% where that is larger, because the output prints only five digits.

The worst single point is reported but does not fail the check. With `-O2` on the Mac, single points differ by up to 99% of a column's maximum while the median column's largest difference is 0.02-0.03%.

The check passes the Mac `-O2` build and rejects a deliberate 2% error in ice deposition, in 165 places.

### Windows limits

The first Windows run finished but exceeded the Mac limits in 19 places, all 99th percentiles, by factors of 1.04 to 4. All medians and means passed. Rounding is the likely cause:

- On Windows, `-O2` output is byte-identical to `-O0`, and so is a build that fills uninitialized variables with junk (`-finit-real=snan`; this does not cover allocated arrays).
- On Windows, allowing fused multiply-add (`-O2 -mfma`) changes the output by similar amounts, and also exceeds the Mac limits in all four configurations.
- The rest may come from the different math library. That is a guess and was not tested.

`limits.json` therefore has a `windows` section: 1.5 times the differences of the Windows `-O0` build, and never below the Mac limits, which are unchanged. With it, the check still rejects a 2% error in ice deposition, in 164 places.

These limits come from the build they check, so a pass shows consistency, not independent proof that the Windows results are right. A P3 expert should confirm that differences this size are acceptable. Another CPU, compiler or math library version could exceed them.

## If it fails on Windows

- **Configure or compile error:** look at `build\meson-logs\meson-log.txt`. Check that meson found gfortran from the pixi environment and not another one on `PATH`, such as Strawberry Perl's. That problem affected the `climlab-sbm-convection` Windows CI.
- **`execld failed` in the check:** the program did not finish; its last output is printed. A missing-DLL failure would point to `PATH`. A stack overflow is also possible, since Windows gives programs a smaller default stack than macOS. Neither was seen in the first Windows runs.
- **`column N: ... exceeds ...`:** the program ran, but its numbers differ too much. Look at how many columns fail and by how much before changing any limit. Do not regenerate the reference files on Windows.

`build.bat` and the `.bat` activation script work in the package build and test. The `.ps1` activation scripts have not been tested.

## Flang, later

conda-forge's default Windows Fortran compiler is flang, so a feedstock may need it. `p3_microphysics/meson.build` already leaves out `-fbounds-check` for compilers other than gfortran, but flang is untested. `climlab-sbm-convection-feedstock/recipe/bld.bat` has working library-path and static-runtime settings for flang 21.
