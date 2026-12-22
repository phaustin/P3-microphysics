# P3 meson and conda build: handoff to the Windows laptop

Written 2026-12-21, at the end of the Mac stage; updated the same day with the first Windows results, and on 2026-12-22 with the zarr converter and plotting notebook. Branch: `meson-build`.

## Status

| Step | State |
|---|---|
| Meson build of `execld` on osx-arm64 | Done; output byte-identical to the Makefile build in all four configurations |
| Conda package for osx-arm64 | Built (12 MB, 173 MB installed); passes the same test in a clean environment |
| Meson build of `execld` on win-64 | Done with gfortran 15.3; all four configurations run, and `pixi run test` passes with the Windows limits described below |
| Conda package for win-64 | Built (12 MB); passes the same test in a clean environment |
| Edited `check_kin1d.py` on the Mac | Rerun 2026-12-22: output still byte-identical, the `-O2` build passes, and the 2% deposition error is still rejected |
| Zarr converter and plotting notebook | Done and checked on the Mac; **not run on Windows** |
| Upload to the `eoas_ubc` channel | Not done when this was written |

## Do this on Windows

The build and package steps below have been done once. To pick up the zarr and notebook work, run `git push` on the Mac, then `git pull` on the laptop, and go to "Make a run and plot it".

For a new clone, install [pixi](https://pixi.sh) and git, and:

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

### Make a run and plot it

In PowerShell, from the repo root, after `pixi run test` has built `execld`:

```
mkdir work
copy kin1d\src\p3_config.txt work
cd work
$Env:P3_DATA_DIR = "$PWD\..\build\p3_microphysics\p3-microphysics"
pixi run ..\build\p3_microphysics\execld.exe
pixi run python ..\kin1d\plots\out_p3_to_zarr.py out_p3.dat ..\kin1d\out_p3.zarr
cd ..\kin1d\plots
pixi run jupyter lab
```

Then right-click `plot_kin1d_notebook.md` and choose Open With > Notebook. The run and conversion steps worked on the Mac, with Mac paths. `pixi run test` deletes its own output, so it leaves no `out_p3.dat` to plot. Git ignores `work` and `.zarr` folders. If `out_p3.zarr` already exists, add `--overwrite`.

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
- `kin1d/plots/`: `out_p3_to_zarr.py`, `plot_kin1d_notebook.md` and its `myst.yml` (see "Zarr converter and notebook").
- `pixi.toml`: `win-64` platform, build tools, the Python packages for the converter and notebook, and the `setup`, `build`, `test` and `package` tasks.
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

## Zarr converter and notebook

`out_p3_to_zarr.py` turns `out_p3.dat` into a zarr store with named variables, units, and time, height and ice category dimensions. It works out the numbers of levels, times and categories from the file. For all four configurations, every stored value was checked against its column to the five digits printed.

- Values are as the driver wrote them. Number fields are per kg, as P3 declares them; the "# m-3" labels in `plot_kin1d.py` are wrong.
- `ze` is -99 where there is no echo, so mask it before averaging.
- `frim`, `fliq` and `dmr` exist only for one-category runs; the driver writes zeros for the others.
- Read it with `xarray.open_zarr(path, consolidated=False)`.

`plot_kin1d_notebook.md` is a MyST notebook with the fields and contour levels of `plot_kin1d.py`; its introduction lists the differences. It ran on one-, two- and three-category output. `pixi run myst start --execute` shows it as a web page. To plot another run, change `zarr_path` in the second code cell.

`plot_kin1d.py` itself is unchanged. Two problems found in it: ice above 15 g/kg comes out white, which affects the two- and three-category runs, and diameters of 55-60 mm reuse the 0-1 mm grey.

## If it fails on Windows

- **Configure or compile error:** look at `build\meson-logs\meson-log.txt`. Check that meson found gfortran from the pixi environment and not another one on `PATH`, such as Strawberry Perl's. That problem affected the `climlab-sbm-convection` Windows CI.
- **`execld failed` in the check:** the program did not finish; its last output is printed. A missing-DLL failure would point to `PATH`. A stack overflow is also possible, since Windows gives programs a smaller default stack than macOS. Neither was seen in the first Windows runs.
- **`column N: ... exceeds ...`:** the program ran, but its numbers differ too much. Look at how many columns fail and by how much before changing any limit. Do not regenerate the reference files on Windows.

`build.bat` and the `.bat` activation script work in the package build and test. The `.ps1` activation scripts have not been tested.

## Flang, later

conda-forge's default Windows Fortran compiler is flang, so a feedstock may need it. `p3_microphysics/meson.build` already leaves out `-fbounds-check` for compilers other than gfortran, but flang is untested. `climlab-sbm-convection-feedstock/recipe/bld.bat` has working library-path and static-runtime settings for flang 21.
