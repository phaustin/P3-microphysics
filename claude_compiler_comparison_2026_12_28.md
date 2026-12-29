# gfortran and flang on Windows, for the conda package

Written 2026-12-28, for the `f2py` branch at `a472b7d`. Compares conda-forge's gfortran 15.3.0 and flang 21.1.8 (its default Fortran compiler on Windows) on win-64, for `execld` and the Python module. For flang on the Mac, see [claude_flang_2026_12_23.md](claude_flang_2026_12_23.md).

## Summary

- Both compilers build `execld` and the Python module, and every build passes `check_kin1d.py` or `check_python.py` in all four configurations.
- gfortran needs no changes. flang needs meson older than 1.13, the Visual Studio 2022 libraries, and clang with LLVM's linker for the Python module.
- As packaged, flang's physics is up to 5 times faster, but only because gfortran's build has `-fbounds-check`. Without it, gfortran is faster at `-O0` and flang is 1.1 to 1.4 times faster at `-O2`.
- `-O2` matters much more than the compiler: compared with the packaged gfortran build, the physics is 3.5 to 24 times faster with gfortran `-O2`, and the results change by less than 1e-7 of a column's maximum.

**Update, later the same day:** `-O2` is now the default, flang builds with Visual Studio 2022, and the 3TT differences are explained. See "Added later on 2026-12-28".

**Recommendation:** keep gfortran for the package. It works as is and needs no Visual Studio. Consider `-O2` without `-fbounds-check` for the released package, and keep the present flags for testing. Treat flang as a second target, for a conda-forge feedstock.

## What was built

| Name | Flags | Compilers |
|---|---|---|
| packaged | `-O0`, plus `-fbounds-check` for gfortran only, as in `p3_microphysics/meson.build` | both |
| `-O0` | `-O0`, no bounds checking (for flang, the same as packaged) | gfortran |
| `-O2` | `-O2`, no bounds checking | both |

All were built with meson from copies of the source, in separate pixi environments. The conda recipe itself was **not** run with flang.

## Building

gfortran built both programs without changes. This is the first build of the Python module on Windows.

flang needed:

1. **Meson 1.12 or older.** Meson 1.13.1 stops with "Compiler flang.exe cannot compile programs", because it passes clang-only `-Werror=` options that flang rejects, as on the Mac. Versions 1.9 to 1.12 set flang up without the wrapper script.
2. **Visual Studio 2022 libraries.** With Visual Studio 2019, linking fails with `undefined symbol: __std_find_trivial_1`, a byte-search function that flang's runtime takes from the newer C++ library. For this test a small C replacement was linked in. **A build with Visual Studio 2022 has not been tried.**
3. **For the Python module, `CC=clang` and `CC_LD=lld`.** Otherwise clang uses Microsoft's `link.exe`, which here failed with "module machine type 'x64' conflicts with target machine type 'x86'".

| | gfortran | flang |
|---|---|---|
| Compile `microphy_p3.f90`, packaged | 14.4 s | 13.2 s |
| `-O0` without bounds checking | 4.4 s | 13.2 s |
| `-O2` | 24.3 s | 27.3 s |
| `execld.exe`, packaged / `-O2` | 3.3 / 0.8 MB | 1.1 / 0.7 MB |
| Python module, packaged / `-O2` | 3.3 / 0.9 MB | 1.2 / 0.7 MB |
| DLLs for `execld`, besides Windows' own | `libgfortran-5`, `libgcc_s_seh-1` | `VCRUNTIME140` |
| DLLs for the Python module, besides Windows' own and Python | `libgfortran-5` | `VCRUNTIME140` |

Compile times are from one build each.

The gfortran Python module needs `libgfortran-5.dll` even though `meson.build` passes `-static-libgfortran`. The C compiler does the linking, and the option seems to have no effect there. A package would need `libgfortran` as a run dependency, or a different way to link it statically.

## Accuracy

Every build is within the Windows limits in `limits.json`. The compilers were also compared with each other, using the unrounded output of the Python module, with differences scaled by each column's maximum:

| Compared | 1FF, 1TT, 2TT | 3TT |
|---|---|---|
| gfortran packaged, gfortran `-O0` | identical | identical |
| gfortran `-O0`, flang `-O2` | identical | identical |
| gfortran `-O0`, gfortran `-O2` | under 0.1% of values differ, by at most 8e-8 | the same |
| gfortran packaged, flang packaged (`-O0`) | identical | 34% of values differ; 99% of all values are within 1e-5, the worst is 7e-2 |

So the 3TT differences come from flang at `-O0`, not from flang in general. The Mac notes report a similar 3TT difference for flang (5% of printed values, at most 7%). The cause was not looked into. Code whose result depends on the optimization level can point to an uninitialized variable or to a different order of arithmetic, so it is worth tracing before relying on 3TT results from flang at `-O0`.

## Speed

Measured on a laptop with a Core i7-10710U, one run at a time, using the Python module. "Physics" is the time in the module's `microphysics` calls for the 540 steps of the test case, the median of 5 repeats (10 for 1FF and 3TT).

Physics, in seconds:

| Build | 1FF | 1TT | 2TT | 3TT |
|---|---|---|---|---|
| gfortran packaged | 0.213 | 0.615 | 1.418 | 3.840 |
| flang packaged | 0.216 | 0.261 | 0.447 | 0.730 |
| gfortran `-O0` | 0.098 | 0.206 | 0.346 | 0.662 |
| gfortran `-O2` | 0.061 | 0.077 | 0.107 | 0.162 |
| flang `-O2` | 0.047 | 0.058 | 0.078 | 0.145 |

Repeats mostly stayed within 20% of the median, and the worst was about 35% off (1TT, gfortran `-O0`). The 3TT difference between the `-O2` builds is about the size of that scatter.

Startup (`p3_init`, called once), in seconds (first round). This is mostly reading the text lookup tables, but it also includes calculating the rain tables, which is a large part of it for 1FF:

| Build | 1FF | 1TT | 2TT | 3TT |
|---|---|---|---|---|
| gfortran packaged | 6.8 | 22.3 | 26.4 | 23.7 |
| flang packaged | 7.2 | 15.7 | 18.6 | 17.1 |
| gfortran `-O0` | 6.4 | 18.7 | 21.2 | 22.1 |
| gfortran `-O2` | 3.3 | 16.9 | 19.5 | 19.9 |
| flang `-O2` | 2.3 | 9.9 | 11.3 | 12.1 |

In this short test, startup takes longer than the physics in every build.

### Binary tables

The `binary-tables` branch avoids most of that. The build now also writes binary copies of the lookup tables and of the calculated rain tables (`src/p3_save_tables.f90`), and `p3_init` reads those when they fit, or the text otherwise. Whole `execld` runs, in seconds, one at a time and one run each:

| Build | 1FF | 1TT | 2TT | 3TT |
|---|---|---|---|---|
| gfortran packaged, text tables | 8.0 | 21.0 | 23.2 | 28.8 |
| gfortran packaged, binary tables | 0.6 | 0.6 | 1.7 | 3.7 |
| flang `-O2`, binary tables | 0.2 | 0.2 | 0.3 | 0.4 |

The output is byte-identical to that of the same compiler and flags with the text tables, also when a binary file is missing, damaged or made from another version. The conda package grows from 12.7 to 19.8 MB. Tested on win-64 only.

flang 21 on Windows always returns -1 for `inquire(size=)`, so P3 finds the size of a file in another way there.

## Added later on 2026-12-28

The sections above describe the first tests. Since then `-O2` without bounds checking has become the default, `-Dchecked=true` gives the flags called "packaged" above, and the recipe builds the Python module on Windows.

### flang with Visual Studio 2022

With the Visual Studio Build Tools 2022 (14.44), flang 21.1.8 links without the C replacement for `__std_find_trivial_1`. `execld` and the Python module build at `-O0` and `-O2`, and `execld` passes `check_kin1d.py` in all four configurations.

The pixi environment had, from conda-forge: `flang`, `flang-rt_win-64`, `clang`, `lld` and `llvm-tools`, all 21.1.8, `meson <1.13`, `ninja`, `numpy`, `meson-python`, `pip` and Python 3.14. In Git Bash, in that environment:

```
export FC=flang FC_LD=lld CC=clang CC_LD=lld AR=llvm-ar
meson setup build-flang -Dpython_ext=true
meson compile -C build-flang
meson test -C build-flang kin1d
```

Add `-Dchecked=true` for `-O0`. `FC_LD=lld` matters: without it, meson 1.12.1 sometimes passes `/MACHINE:x86` to Microsoft's linker, which then fails with "module machine type 'x64' conflicts with target machine type 'x86'". One of two otherwise identical setups failed that way.

### Why flang's 3TT results depend on the optimization level

The cause is the `sum()` intrinsic. At `-O0`, flang's `sum()` does not always give the result of adding the numbers one after the other; at `-O1` and `-O2`, and in gfortran, it does. The likely reason is that `-O0` calls flang's runtime library, which corrects for rounding errors, but the library's source was not checked.

- In a test with random numbers, `sum()` of three numbers differed from a plain loop in 12% of cases at `-O0`, and never for two numbers. That is why only 3TT is affected: P3 sums its process rates over the ice categories.
- In the 3TT run, the first difference is in the last digit, in ice category 3 at step 158 of 540. It then grows.
- In a copy of `microphy_p3.f90` with the one-dimensional `sum()` calls replaced by a loop, flang at `-O0` gives the same results as at `-O2`, bit for bit, in all 540 steps.

So neither result is wrong, and no uninitialized variable is involved. The size of the final differences, up to 7% of a column's maximum at single points, shows how sensitive 3TT is to rounding. The Mac difference looks the same, but this was not tested there.

## Next steps

- To build the package with flang, `recipe/variants.yaml` needs `flang` and `21` in place of `gfortran` and `15`, and a Visual Studio C library in place of `m2w64-sysroot`; `recipe.yaml` needs `meson <1.13`. Not tried.
