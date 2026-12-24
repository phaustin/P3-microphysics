# Time history of the soundings in the kinematic driver

Written 2026-12-23, for the `f2py` branch. It describes the notebooks that save and plot how the column changes during a run, and what the default run shows.

## Run the notebooks

Install the Python package first if you have not: `pixi run install`, from the root of the repository. The notebooks are in `kin1d/plots`. Run the first one before the others.

| Notebook | What it does |
|---|---|
| `plot_kin1d_f2py_notebook.md` | Runs the driver and writes the two files below |
| `plot_initial_profile_notebook.md` | Plots the starting profile |
| `plot_sounding_evolution_notebook.md` | Plots the profiles every 15 minutes |

Git ignores both files, so a new clone does not have them. Each run of the first notebook replaces them.

| File, in `kin1d` | Contents |
|---|---|
| `initial_profile.parquet` | `height`, `pressure`, `temperature`, `qv`, `density` and `dz` at the start |
| `profiles_15min.zarr` | `t` (K), `qv`, and for each ice category `qitot`, `qirim`, `qiliq`, `nitot`, `birim`, `zitot`, `rhoi` and `di` |

```python
start = pd.read_parquet("../initial_profile.parquet")
start.attrs["units"]
run = xr.open_zarr("../profiles_15min.zarr", consolidated=False)
```

- The zarr store has the profiles at 15, 30, 45, 60, 75 and 90 minutes. Time 0 is not in it, because the driver's output starts after the first step. The starting profile is in the parquet file, and there is no ice then.
- To save at another interval, change `save_every` in `plot_kin1d_f2py_notebook.md`. The file name changes with it, so change the path in `plot_sounding_evolution_notebook.md` too.
- Every variable in the zarr store has its units and a description. Height is in m.

## The evolution plots

Each panel shows a variable against height, with a line for each time that gets darker as the run goes on.

1. Temperature, vapor and relative humidity over liquid, with the starting profile as a dashed grey line.
2. Change in temperature and vapor since the start.
3. Ice mass, number, mean diameter, rime fraction, liquid fraction and bulk density. Each ice category gets its own figure.

Relative humidity uses the starting pressure, because the driver keeps pressure fixed.

## What the default run shows

One ice category, triple-moment ice and predicted liquid fraction (1TT).

- **Moistening:** the updraft fills the layer above 5 km that was dry at the start. The top of the saturated layer is near 5 km at 15 minutes and 9 km at 30 minutes.
- **Temperature:** low and middle levels end up to 30 K colder than they started. Levels near 11 km end about 10 K warmer.
- **Freezing level:** it falls throughout the run.

  | Time (min) | 0 | 15 | 30 | 45 | 60 | 75 | 90 |
  |---|---|---|---|---|---|---|---|
  | Freezing level (km) | 4.7 | 4.6 | 2.5 | 1.8 | 1.4 | 1.3 | 1.2 |

- **After 60 minutes:** the updraft stops, and temperature and vapor hardly change above 2 km. The peak in ice mass sinks and shrinks: 12.3 g/kg at 9.5 km at 60 minutes, 8.6 g/kg at 8.2 km at 75 minutes, and 7.0 g/kg at 6.9 km at 90 minutes.
- **Melting:** near 1 km the liquid fraction and density of the ice rise sharply, where it falls below the freezing level.

## Cautions

- **The cooling is not realistic.** The driver has no radiation, no surface heating and no sinking air around the cloud, so nothing restores the column.
- **Vapor below 1 km has a floor.** The driver does not let it fall under 40% of its starting value, and several of the lines lie on that limit.
- **The lowest 345 m are not from the sounding.** It starts at 345 m, and the driver repeats its lowest values below that.
- **The driver's air is drier than the sounding where the dew point is below 0 °C.** `cld1d.f90` takes those dew points to be frost points. Near 4.9 km the relative humidity is about 42% instead of 50%. This comes from the original code; the P3 authors could say whether it is intended.
- **15 minutes has no line in the ice panels,** because there is no ice yet, although it is in the legend.
- **The remarks in the notebooks describe the default run.** They will not all hold with other settings.

## What was checked

- All three notebooks ran without errors on the Mac, in a scratch folder. They have not been run on Windows.
- Temperature and all the ice variables in the 15-minute store equal those of `out_p3.zarr` at the same times, to the digits stored there. That store has no vapor, so `qv` could not be compared.
- Dew points worked back from the starting profile match the raw sounding to within about 0.5 °C.
