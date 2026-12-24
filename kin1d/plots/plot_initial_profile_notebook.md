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

# Initial profile of the kinematic driver

Plots of the column that the kinematic driver starts from: the sounding of 00 UTC on 1 June 2008 at Norman, Oklahoma, interpolated to the model levels.
The profile is read from the parquet file that `plot_kin1d_f2py_notebook.md` writes, so run that notebook first.
This one does not need the `p3_microphysics` package.

Two things to know when reading the plots:

- The sounding starts at 345 m. The model levels below that repeat its lowest values, so pressure, temperature and humidity are constant there. That layer is shaded grey.
- Where the dew point in the sounding is below 0 °C, the driver takes it to be a frost point. Its humidity there is lower than the sounding reports.

```{code-cell} ipython3
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
```

## Read the profile

```{code-cell} ipython3
profile_path = "../initial_profile.parquet"

profile = pd.read_parquet(profile_path)
units = profile.attrs["units"]
profile.rename(columns=lambda name: f"{name} ({units[name]})")
```

## Derived variables

Vapor pressure and saturation use the formulas of `saturation_mixing_ratio` in `p3_kin1d.f90` (Tetens), so the dew or frost point is the value the driver took from the sounding.

The equivalent potential temperature $\theta_e$ is that of Bolton (1980), equation 43.
The saturation value $\theta_{es}$ is what $\theta_e$ would be if the air at each level were saturated.

```{code-cell} ipython3
FREEZING = 273.15
TRIPLE = 273.16
EPS = 0.622


def saturation_pressure(t, ice):
    """Saturation vapor pressure (Pa) over ice or liquid."""
    a, b = (21.875, 7.66) if ice else (17.269, 35.86)
    return 610.78 * np.exp(a * (t - TRIPLE) / (t - b))


def dew_or_frost_point(e):
    """Temperature (K) at which vapor pressure e saturates: over ice below 0 °C, else over liquid."""
    def invert(a, b):
        x = np.log(e / 610.78) / a
        return (TRIPLE - b * x) / (1 - x)
    return np.where(e < 610.78, invert(21.875, 7.66), invert(17.269, 35.86))


def equivalent_theta(t, p, e, t_lcl):
    """Equivalent potential temperature (K), Bolton (1980) equation 43."""
    r = EPS * e / (p - e)
    theta = t * (1e5 / p) ** (0.2854 * (1 - 0.28 * r))
    return theta * np.exp((3.376 / t_lcl - 0.00254) * 1e3 * r * (1 + 0.81 * r))


z = profile["height"] / 1000
p, t, qv = (profile[name].astype(float) for name in ["pressure", "temperature", "qv"])

e = p / (0.62194800221014 / qv + 0.3780199778986)
e_liquid = saturation_pressure(t, ice=False)
dew_point = dew_or_frost_point(e)
rh_liquid = 100 * e / e_liquid
rh_ice = (100 * e / saturation_pressure(t, ice=True)).where(t < FREEZING)

theta = t * (1e5 / p) ** 0.2854
# Bolton's equation 11: temperature of the lifting condensation level
t_lcl = 2840 / (3.5 * np.log(t) - np.log(e / 100) - 4.805) + 55
theta_e = equivalent_theta(t, p, e, t_lcl)
theta_es = equivalent_theta(t, p, e_liquid, t)
```

## Summary

```{code-cell} ipython3
# heights increase towards the start of the arrays, so reverse them to interpolate
above = np.flatnonzero(t < FREEZING).max()     # lowest level colder than 0 °C
freezing_level = np.interp(FREEZING, t[above:above + 2], z[above:above + 2])

# the part of the column that the sounding does not reach
repeated = p == p.iloc[-1]
repeated_top = z[repeated].max() if repeated.sum() > 1 else 0

vapor = profile["qv"] * profile["density"] * profile["dz"]     # kg m-2, or mm of water
pd.Series({
    "Lowest level: temperature (°C)": t.iloc[-1] - FREEZING,
    "Lowest level: vapor mixing ratio (g/kg)": 1000 * qv.iloc[-1],
    "Lowest level: relative humidity (%)": rh_liquid.iloc[-1],
    "Freezing level (km)": freezing_level,
    "Water vapor in the column (mm)": vapor.sum(),
    "Share of that vapor below 3 km (%)": 100 * vapor[z < 3].sum() / vapor.sum(),
    "Lowest θe (K)": theta_e.min(),
    "Height of lowest θe (km)": z[theta_e.idxmin()],
}).round(1).to_frame("value")
```

## Plot settings

```{code-cell} ipython3
BLUE, ORANGE = "#257de0", "#f47230"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": MUTED,
    "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.titlelocation": "left", "axes.titlesize": 11, "axes.labelcolor": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "lines.linewidth": 2, "legend.frameon": False,
})


def panels(n, title, top=None):
    """A row of n panels that share a height axis, with the repeated layer shaded."""
    fig, axes = plt.subplots(1, n, figsize=(3.6 * n, 5.5), sharey=True, layout="constrained")
    for ax in axes:
        ax.axhspan(0, repeated_top, color="#d9d9d9", lw=0, zorder=0)
    axes[0].set_ylabel("Height (km)")
    axes[0].set_ylim(0, top or np.ceil(z.max()))
    fig.suptitle(title, fontsize=14, fontweight="bold", x=0.01, ha="left")
    return axes


def mark_freezing_level(axes):
    """Dashed line at the freezing level, named in the first panel."""
    for ax in axes:
        ax.axhline(freezing_level, color=MUTED, lw=1.5, ls=(0, (4, 2.7)), zorder=1)
    axes[0].annotate(f"0 °C at {freezing_level:.1f} km", (0.02, freezing_level), (0, 4),
                     xycoords=("axes fraction", "data"), textcoords="offset points",
                     color=MUTED, fontsize=9)
```

## The profile as saved

These are the four variables that describe the state of the air.
Vapor falls by almost four orders of magnitude with height, so its panel has a logarithmic axis.

```{code-cell} ipython3
axes = panels(4, "Initial state of the column")
for ax, x, title, label in [
    (axes[0], t - FREEZING, "Temperature", "°C"),
    (axes[1], p / 100, "Pressure", "hPa"),
    (axes[2], profile["density"], "Air density", "kg m$^{-3}$"),
    (axes[3], 1000 * qv, "Vapor mixing ratio", "g kg$^{-1}$, log scale"),
]:
    ax.plot(x, z, color=BLUE)
    ax.set_title(title)
    ax.set_xlabel(label)
axes[1].set_xlim(left=0)
axes[2].set_xlim(left=0)
axes[3].set_xscale("log")
mark_freezing_level(axes)
```

## Moisture and stability

- **Left:** the closer the two lines, the closer the air is to saturation.
- **Middle:** relative humidity over ice matters for ice growth, and is drawn only where it is colder than 0 °C.
- **Right:** where $\theta_{es}$ falls with height, the air is conditionally unstable: a saturated parcel that rises there stays warmer than its surroundings. A parcel from the ground keeps its $\theta_e$, so it is buoyant, roughly, where that value (dotted line) lies to the right of $\theta_{es}$: barely at 1.7 km, then from about 3.3 km up.

```{code-cell} ipython3
axes = panels(3, "Moisture and stability")

axes[0].plot(t - FREEZING, z, color=BLUE, label="temperature")
axes[0].plot(dew_point - FREEZING, z, color=ORANGE, label="dew or frost point")
axes[0].set(title="Temperature and dew point", xlabel="°C")

axes[1].plot(rh_liquid, z, color=BLUE, label="over liquid")
axes[1].plot(rh_ice, z, color=ORANGE, label="over ice")
axes[1].set(title="Relative humidity", xlabel="%", xlim=(0, 100))

axes[2].plot(theta_es, z, color=BLUE, label=r"$\theta_{es}$")
axes[2].plot(theta_e, z, color=ORANGE, label=r"$\theta_e$")
axes[2].plot([theta_e.iloc[-1]] * 2, [z.min(), z.max()], color=ORANGE, lw=1.5, ls=":",
             label=r"$\theta_e$ at the ground")
axes[2].set(title="Equivalent potential temperature", xlabel="K")

mark_freezing_level(axes)
for ax, place in zip(axes, ["upper right", "upper right", "center right"]):
    ax.legend(loc=place, fontsize=9)
```

## The lowest 3 km, and the model levels

Each dot is a model level.
The levels are about 70 m apart at the ground and 470 m at the top, so the layer between 1.7 and 2.4 km, where temperature stops falling and the moist air gives way to dry air, has only four of them.

```{code-cell} ipython3
low = z < 3
dots = dict(marker="o", ms=7, mec="white", mew=1)

axes = panels(3, "The lowest 3 km", top=3)
axes[0].plot(t[low] - FREEZING, z[low], color=BLUE, label="temperature", **dots)
axes[0].plot(dew_point[low] - FREEZING, z[low], color=ORANGE, label="dew or frost point", **dots)
axes[0].set(title="Temperature and dew point", xlabel="°C")
axes[0].legend(loc=(0.02, 0.2), fontsize=9)

axes[1].plot(1000 * qv[low], z[low], color=BLUE, **dots)
axes[1].set(title="Vapor mixing ratio", xlabel="g kg$^{-1}$", xlim=(0, None))

axes[2].plot(profile["dz"][low], z[low], color=BLUE, **dots)
axes[2].set(title="Layer thickness", xlabel="m", xlim=(0, None))

axes[1].annotate("below the sounding: values repeated", (0.03, repeated_top), (0, 3),
                 xycoords=("axes fraction", "data"), textcoords="offset points",
                 color=MUTED, fontsize=9);
```
