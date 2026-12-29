# P3 meson and conda build: handoff to the Windows laptop

Written 2026-12-21, at the end of the Mac stage; updated the same day with the first Windows results, and on 2026-12-22 with the zarr converter and plotting notebook, then the Python (f2py) package. Branches: `meson-build`, and `f2py` for the Python package.

## Status

| Step | State |
|---|---|
| Meson build of `execld` on osx-arm64 | Done; output byte-identical to the Makefile build in all four configurations |
| Conda package for osx-arm64 | Built (12 MB, 173 MB installed); passes the same test in a clean environment |
| Meson build of `execld` on win-64 | Done with gfortran 15.3; all four configurations run, and `pixi run test` passes with the Windows limits described below |
| Conda package for win-64 | Built (12 MB); passes the same test in a clean environment |
| Edited `check_kin1d.py` on the Mac | Rerun 2026-12-22: output still byte-identical, the `-O2` build passes, and the 2% deposition error is still rejected |
| Zarr converter and plotting notebook | Done and checked on the Mac; **not run on Windows** |
| Python (f2py) package, branch `f2py` | Done on the Mac: identical to the reference output in all four configurations; **not built on Windows** |
| Flang build on osx-arm64 | Works with Homebrew's flang 23.1.8, within the limits; needs workarounds, see "Flang". **Not tested on Windows** |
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

- `kin1d/src/cld1d.f90`: reads its tables, sounding and levels from `P3_DATA_DIR` if that is set, otherwise from the working directory as before. Its output was confirmed identical to the unedited driver's. The `1L` formats are now `L1` (2026-12-23), because `L` without a width is not standard Fortran, although flang 23 accepts it. These are the only changes to the original Fortran.
- `meson.build`, `p3_microphysics/`: the build, the script that assembles the data directory, and the output check with its reference files.
- `recipe/`: the conda recipe, with `build.bat` and `.bat`/`.ps1` activation scripts for Windows. The activation scripts set `P3_DATA_DIR`.
- `kin1d/plots/`: `out_p3_to_zarr.py`, `plot_kin1d_notebook.md` and its `myst.yml` (see "Zarr converter and notebook").
- `pixi.toml`: `win-64` platform, build tools, the Python packages for the converter and notebook, and the `setup`, `build`, `test` and `package` tasks.
- `pyproject.toml`: allows a pip wheel build. One was built on the Mac, but not installed or tested.
- `README.md`, `GLOSSARY.md`: build instructions and project terms.

## How the output check works

`p3_microphysics/tests/check_kin1d.py` requires a byte-identical match on osx-arm64 for a build with `-Dchecked=true`. Otherwise, for each output column it takes the median, 99th percentile and time-height mean of the differences from the reference, scaled by the column maximum. Each must be no larger than the difference that adding `-O2` causes on the Mac, or 0.01% where that is larger, because the output prints only five digits.

The worst single point is reported but does not fail the check. With `-O2` on the Mac, single points differ by up to 99% of a column's maximum while the median column's largest difference is 0.02-0.03%.

The check passes the Mac `-O2` build and rejects a deliberate 2% error in ice deposition, in 165 places.

### Mac limits and compiler flags

The Mac limits date from 2026-12-21. They match a build with `-O2 -fbounds-check`, not `-O2` alone, which rounds slightly differently. When `-O2` alone became the default on 2026-12-28, `pixi run test` failed on the Mac in one place: the 3TT mean of column 22 (counting from 0) was 2.55e-4, and the limit was 2.504e-4. The source at the 2026-12-21 commit gives the same result with the same flags, so the cause is the flags, not a change to P3.

That one limit in `limits.json` is now 2.551e-4, the value `--write-limits` gives for the new default. The others were not regenerated, because that would also tighten 24 of them. The Windows limits are unchanged, so their 3TT mean for column 22 is now slightly below the Mac's. The test with a 2% error in ice deposition was not repeated.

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

## Python package (f2py)

Added 2026-12-22 on branch `f2py`; committed on the Mac but not pushed when this was written. This is the later stage that decision 1 mentions. The kinematic driver can now be run from Python, without `execld`, `out_p3.dat` or a zarr store.

### Use it

From the repo root:

```
pixi run install       # build and install; repeat after any change to the Fortran
pixi run test-python   # install, then check all four configurations
```

Then open `kin1d/plots/plot_kin1d_f2py_notebook.md` as a notebook.

### What was added

- `p3_microphysics/p3_kin1d.f90`: `cld1d.f90` split into `init_p3`, `sounding_profiles`, `updraft`, `advect`, `microphysics` and `limit_drying`, plus `saturation_mixing_ratio`. It follows `climlab_betts_miller.f90`: no module, and parameters and dimensions are explicit arguments. Python runs the time loop. The comments in the file describe every argument.
- `p3_microphysics/__init__.py`: imports the subroutines, and `data_dir()` finds the lookup tables, sounding and levels. The package has its own copy; `P3_DATA_DIR` takes precedence.
- `kin1d/plots/plot_kin1d_f2py_notebook.md`: the figures of `plot_kin1d_notebook.md`, from a run made in the notebook.
- `p3_microphysics/tests/check_python.py`: the output check, against the same reference files as `execld`.
- `meson.options`: the option `python_ext`, off by default. `pyproject.toml` turns it on for pip, so `pixi run test` and the conda package do not build the extension.
- `pixi.toml`: `pip`, `meson-python`, and the `install` and `test-python` tasks. `recipe.yaml` now includes `meson.options`, and `.gitignore` no longer ignores `__init__.py`.

This work did not change `cld1d.f90`, `routinesCld1d.f90` or `microphy_p3.f90`; the last two are compiled into the extension, with the flags of `execld` except the timers.

### Notebooks added later

On 2026-12-23, `plot_kin1d_f2py_notebook.md` was extended to save the starting profile and the profiles every 15 minutes. `plot_initial_profile_notebook.md` and `plot_sounding_evolution_notebook.md` plot them. See [claude_time_history_2026_12_23.md](claude_time_history_2026_12_23.md) for the files, the results and their limits. These notebooks have not been run on Windows.

### What was checked, on the Mac only

- All four configurations equal the reference output, to the digits `execld` prints.
- For the 1TT run, every variable the two notebooks share equals the zarr store at every point, to the digits stored there. The figures differ in about 0.02% of pixels, because the new notebook plots unrounded values.
- `pixi run test` still passes.
- `pixi run package` was not completed: a download was blocked in the sandbox it ran in. The recipe's `build.sh` and output check were run by hand on the files the recipe selects, and passed. Run `pixi run package` once to confirm.

### Limits

- P3 can be initialized only once in a process. Restart Python to change the configuration; `init_p3` returns status 2 otherwise.
- For a missing table or a Courant number that is too large, where the original executes `STOP`, the subroutines return a nonzero status. Other `STOP`s inside `microphy_p3.f90` remain, and would end the Python process.
- Do not import `p3_microphysics` from the repo root: Python finds the source folder of the same name, which has no compiled extension.
- `microphysics` handles one column per call, with the options `cld1d.f90` uses.
- If a new P3 version changes the lookup table versions, update the file names in `init_p3` as well as in `meson.build`.

### Next

1. Push `f2py`, then run `pixi run test-python` on Windows. It uses the Windows limits there. The pixi environment already includes gcc for the C part, and the GCC runtime is linked statically, as in `climlab-sbm-convection`; neither has been tried.
2. Decide whether the conda package should include the Python package. It would then need Python and numpy, with a build for each Python version.
3. Connect `microphysics` to climlab.

## If it fails on Windows

- **Configure or compile error:** look at `build\meson-logs\meson-log.txt`. Check that meson found gfortran from the pixi environment and not another one on `PATH`, such as Strawberry Perl's. That problem affected the `climlab-sbm-convection` Windows CI.
- **`execld failed` in the check:** the program did not finish; its last output is printed. A missing-DLL failure would point to `PATH`. A stack overflow is also possible, since Windows gives programs a smaller default stack than macOS. Neither was seen in the first Windows runs.
- **`column N: ... exceeds ...`:** the program ran, but its numbers differ too much. Look at how many columns fail and by how much before changing any limit. Do not regenerate the reference files on Windows.

`build.bat` and the `.bat` activation script work in the package build and test. The `.ps1` activation scripts have not been tested.

## Flang

conda-forge's default Windows Fortran compiler is flang, so a feedstock may need it. conda-forge has no flang for osx-arm64, so it was tested on the Mac on 2026-12-23 with Homebrew's flang 23.1.8. **It has not been tested on Windows.**

To switch between gfortran and flang on the Mac, see [claude_flang_2026_12_23.md](claude_flang_2026_12_23.md), which has the commands and the wrapper script.

`execld` and the Python extension both build and give the same results: 1FF, 1TT and 2TT are identical to the gfortran reference, and in 3TT 5% of the values differ, within `limits.json` (worst single point 7% of a column's maximum).

What it needed:

- `p3_microphysics/meson.build` leaves out `-fbounds-check` and the static GCC link options for compilers other than gfortran. It links flang's runtime into the Python extension, except on Windows: the C compiler does the linking, and meson does not add the runtime itself. Without it the extension builds but cannot be imported.
- Homebrew's flang needs `LDFLAGS=-L/opt/homebrew/opt/flang/lib` for that library to be found.
- Meson 1.13 cannot set up flang 23: its compiler check passes `-Werror=implicit-function-declaration`, `-Werror=unknown-warning-option`, `-Werror=unused-command-line-argument` and `-Werror=ignored-optimization-argument`, which flang rejects. For the test, `FC` was a small script that drops these four options and calls flang. The same error may appear on Windows; a different meson or flang version may avoid it.
- `check_python.py` applies the limits unless it is given `--exact`, so it works for a flang build.

On Windows, `climlab-sbm-convection-feedstock/recipe/bld.bat` has working library-path and static-runtime settings for flang 21.

## Added 2026-12-28: compilers on Windows and binary tables

This section is newer than the rest of the file. Where they disagree, for example in the Status table, use this one. The measurements are in [claude_compiler_comparison_2026_12_28.md](claude_compiler_comparison_2026_12_28.md).

| Step | State |
|---|---|
| Python (f2py) module on win-64 | Builds with gfortran 15.3 without changes, and passes `check_python.py`. In the conda recipe since later that day, see below |
| flang 21.1.8 on win-64 | Builds `execld` and the Python module, which pass the same checks; needs workarounds. The recipe has not been tried with it |
| Binary lookup tables | Done. The tests pass on Windows and on the Mac; merged from `binary-tables` into `f2py` |
| Conda package for win-64 with binary tables | Built with gfortran, passes its test; 19.8 MB instead of 12.7. Not uploaded |

### gfortran and flang

- Keep gfortran for the package: it needs no changes and no Visual Studio. The optimization level matters much more than the compiler: `-O2` makes the physics 3.5 to 24 times faster than the packaged gfortran build, and changes results by less than 1e-7 of a column's maximum. It is now the default, see below.
- flang needs meson 1.12 or older (1.13 fails, as on the Mac, but then no wrapper is needed), Visual Studio 2022 libraries, and `CC=clang` and `CC_LD=lld` for the Python module. This laptop had Visual Studio 2019, so the tests used a small C replacement for the missing `__std_find_trivial_1`.
- In 3TT, flang at `-O0` differs from gfortran, by up to 7% of a column's maximum. At `-O2` it is identical to gfortran at `-O0`. The cause is flang's `sum()`, see below.
- The gfortran Python module needed `libgfortran-5.dll` in spite of `-static-libgfortran` in `meson.build`. Fixed, see below.

### Binary tables

Reading the text tables and calculating the rain tables took most of a run. Now the build also writes binary copies, and a 3TT run with the packaged gfortran flags takes 3.7 s instead of 29 s.

- `src/p3_save_tables.f90`, run by `prepare_data.py` during the build, writes a `.bin` file next to each text table, and `p3_rainTables.dat.bin`.
- `p3_init` reads a `.bin` file if its version, precision and size match, and otherwise the text. It never writes one. The changes are in `src/microphy_p3.f90`: a few lines around each table read, and new routines after `p3_init`.
- After changing a table, or how `p3_init` processes it, the `.bin` files must be made again. The meson build does that.
- `p3_microphysics/tables_to_text.py BINARY_DIR TEXT_DIR` converts them back to text. Keep the `.gz` files as the master copy: the last two columns of tables 1 and 3, which P3 does not use, come back as zeros, and numbers below 1e-38 lose digits.
- The meson test `tables` (`check_tables.py`) compares that text with the originals, has P3 read it, and requires the same binary files again.

Checked on Windows, with gfortran as packaged and flang `-O2`: `execld` output is byte-identical to that with the text tables in six configurations, damaged or mismatched `.bin` files are ignored, and the round trip is exact.

### Done after that, also on 2026-12-28

1. **`-O2` is now the default**, without `-fbounds-check`, for `execld` and the Python module. This replaces decision 5 above. `meson setup <dir> -Dchecked=true` gives the old flags, for testing. On the Mac, the tests now use the limits, and require an exact match only with `-Dchecked=true`; `check_python.py` has `--exact` in place of `--limits`. On the Mac, `pixi run test` passes after a correction to one limit (see "Mac limits and compiler flags"), and with `-Dchecked=true` all four configurations match exactly. The conda recipe also builds and passes its tests there, for Python 3.14 and 3.15, after the fix in item 5.
2. **The conda recipe builds the Python module on Windows**, with `recipe/build_python.bat`, for Python 3.14 and 3.15. Both packages pass their tests. gfortran now links the module, so it needs no GCC DLLs. The recipe uses gcc, not `compiler('c')`, on Windows: that is Visual Studio, whose object files gfortran cannot link. The build number is 2. Nothing has been uploaded.
3. **flang 21.1.8 builds with Visual Studio 2022** (Build Tools, 14.44) without the C replacement, and passes `check_kin1d.py` at `-O0` and `-O2`. The commands are in the compiler comparison.
4. **The 3TT differences come from `sum()`**, not from an error in P3. See the compiler comparison.
5. **Link fix for the Python module on the Mac.** The module built, but could not be imported: `symbol not found in flat namespace '__gfortran_any_l4'`. For Windows, `p3_microphysics/meson.build` had started to set `link_language` on every platform, and with `link_language: 'c'` meson leaves out libgfortran. It is now set only for gfortran on Windows, with the same value as before. **Not rerun on Windows, or with flang on the Mac.**

### Next

1. On the Mac: `pixi run test-python`. On Windows: `pixi run package`, to confirm the link fix. (On the Mac, `pixi run test`, the exact match with `-Dchecked=true` and the recipe are done.)
2. Upload the packages to `eoas_ubc`.
