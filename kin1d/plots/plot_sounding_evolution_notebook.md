---
jupytext:
  formats: ipynb,md:myst
  text_representation:
    extension: .md
    format_name: myst
    format_version: 0.13
    jupytext_version: 1.19.8
kernelspec:
  display_name: Python 3 (ipykernel)
  language: python
  name: python3
---

# Evolution of the soundings during a run

How the column of the kinematic driver changes with time: each panel shows one variable against height, with a line for every 15 minutes.

`plot_kin1d_f2py_notebook.md` writes both input files, so run that notebook first.
This one does not need the `p3_microphysics` package.
The remarks between the figures describe the default run: one ice category, triple-moment ice and predicted liquid fraction.

```{code-cell} ipython3
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from matplotlib.lines import Line2D
```

## Read the profiles

```{code-cell} ipython3
start = pd.read_parquet("../initial_profile.parquet")
run = xr.open_zarr("../profiles_15min.zarr", consolidated=False).load()

if not np.array_equal(start["height"], run.height):
    raise ValueError("the two files have different levels; run plot_kin1d_f2py_notebook.md again")

z = run.height / 1000
minutes = [int(minute) for minute in run.time.values]
run
```

Put the starting profile in front of the others, as time 0.
There is no ice then.

```{code-cell} ipython3
FREEZING = 273.15


def with_start(name, column):
    """A variable of the run, with its starting profile added at time 0."""
    first = xr.DataArray(start[column].to_numpy()[None], dims=("time", "height"),
                         coords={"time": [0.0], "height": run.height})
    return xr.concat([first, run[name]], dim="time")


temperature = with_start("t", "temperature")       # K
vapor = with_start("qv", "qv")                     # kg/kg

# The driver keeps the pressure fixed. Saturation is over liquid, with the formula (Tetens)
# and constants of saturation_mixing_ratio in p3_kin1d.f90.
pressure = xr.DataArray(start["pressure"].to_numpy(), dims="height")
vapor_pressure = pressure / (0.62194800221014 / vapor + 0.3780199778986)
saturation = 610.78 * np.exp(17.269 * (temperature - 273.16) / (temperature - 35.86))
humidity = 100 * vapor_pressure / saturation
```

## Plot settings

Lines get darker with time, and the starting profile is dashed grey.

```{code-cell} ipython3
RAMP = ["#84b9f3", "#519ced", "#257de0", "#1b64be", "#0f4a96", "#0a2a58"]
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"

# spread the times over the ramp, in case the profiles were saved at another interval
if len(minutes) <= len(RAMP):
    shades = [RAMP[i] for i in np.linspace(0, len(RAMP) - 1, len(minutes)).round().astype(int)]
else:
    ramp = plt.matplotlib.colors.LinearSegmentedColormap.from_list("blues", RAMP)
    shades = [ramp(x) for x in np.linspace(0, 1, len(minutes))]
STYLES = {0: dict(color=MUTED, ls=(0, (4, 2)), lw=1.8)}
STYLES |= {minute: dict(color=shade, lw=2) for minute, shade in zip(minutes, shades)}

plt.rcParams.update({
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": MUTED,
    "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.titlelocation": "left", "axes.titlesize": 11, "axes.labelcolor": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "legend.frameon": False,
})


def figure(rows, columns, title, times):
    """Panels that share a height axis, with one legend of the times on the right."""
    fig, axes = plt.subplots(rows, columns, figsize=(3.6 * columns + 1.2, 4.8 * rows),
                             sharey=True, squeeze=False, layout="constrained")
    for ax in axes[:, 0]:
        ax.set_ylabel("Height (km)")
    axes[0, 0].set_ylim(0, np.ceil(float(z.max())))
    fig.legend(handles=[Line2D([], [], **STYLES[minute]) for minute in times],
               labels=["start" if minute == 0 else f"{minute} min" for minute in times],
               loc="outside right upper", title="Time")
    fig.suptitle(title, fontsize=14, fontweight="bold", x=0.01, ha="left")
    return axes


def draw(ax, field, title, label, **axis):
    """One line for each time in the field."""
    for time, profile in zip(field.time.values, field.transpose("time", "height")):
        ax.plot(profile, z, **STYLES[int(time)])
    ax.set(title=title, xlabel=label, **axis)
```

## Temperature and moisture

The updraft carries low-level air upwards until 60 minutes, and then stops.
Moist air fills the layer above 5 km that was dry at the start: the top of the saturated layer rises from about 5 km at 15 minutes to 9 km at 30 minutes.
The freezing level falls from 4.7 km to about 1.2 km.

Below 1 km the driver does not let vapor fall under 40% of its starting value.
Several of the lines lie on that limit.

```{code-cell} ipython3
axes = figure(1, 3, "Soundings during the run", [0, *minutes])[0]
draw(axes[0], temperature - FREEZING, "Temperature", "°C")
draw(axes[1], 1000 * vapor, "Vapor mixing ratio", "g kg$^{-1}$", xlim=(0, None))
draw(axes[2], humidity, "Relative humidity over liquid", "%", xlim=(0, None))
axes[0].axvline(0, color=MUTED, lw=1, zorder=1)
axes[2].axvline(100, color=MUTED, lw=1, zorder=1)
```

## Change since the start

Rising air cools as it expands, and condensation and freezing give back only part of that heat.
Nothing in this driver restores the column: it has no radiation, no surface heating and no sinking air around the cloud.
The low and middle levels end up to 30 K colder than they started, far more than the air around a real storm would.
The levels near 11 km end about 10 K warmer.

The last three temperature lines nearly coincide above 2 km, because little happens there once the updraft has stopped.

```{code-cell} ipython3
axes = figure(1, 2, "Change since the start", minutes)[0]
draw(axes[0], (temperature - temperature[0])[1:], "Temperature", "K")
draw(axes[1], 1000 * (vapor - vapor[0])[1:], "Vapor mixing ratio", "g kg$^{-1}$")
for ax in axes:
    ax.axvline(0, color=MUTED, lw=1, zorder=1)
```

## Ice

Ice is drawn only where there is more than 10$^{-6}$ g kg$^{-1}$, so a time without a line had no ice.
After 60 minutes the ice settles: the peak in ice mass moves down, and gets smaller.
The liquid fraction and density rise sharply near 1 km, where the ice falls below the freezing level and melts.

```{code-cell} ipython3
icy = run.where(run.qitot > 1e-9)
dry_ice = icy.qitot - icy.qiliq     # rime fraction leaves out the liquid on the ice

for category in run.category.values:
    ice = icy.sel(category=category)
    title = "Ice" if run.sizes["category"] == 1 else f"Ice, category {category}"
    axes = figure(2, 3, title, minutes)
    draw(axes[0, 0], 1000 * ice.qitot, "Total ice mass", "g kg$^{-1}$", xlim=(0, None))
    draw(axes[0, 1], ice.nitot, "Ice number", "kg$^{-1}$, log scale", xscale="log")
    draw(axes[0, 2], 1000 * ice.di, "Mean diameter", "mm", xlim=(0, None))
    draw(axes[1, 0], ice.qirim / dry_ice.sel(category=category), "Rime fraction", "fraction", xlim=(0, 1.02))
    draw(axes[1, 1], ice.qiliq / ice.qitot, "Liquid fraction", "fraction", xlim=(0, None))
    draw(axes[1, 2], ice.rhoi, "Bulk density", "kg m$^{-3}$", xlim=(0, None))
```
