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

# P3 kinematic driver output

Time-height plots of one run of the kinematic driver, with the fields, contour levels and colours of `plot_kin1d.py`.
First convert the output to zarr. From this folder:

    python out_p3_to_zarr.py ../out_p3.dat

The figures differ from those of `plot_kin1d.py` in a few ways:

- Precipitation has its own panel, instead of a second axis on the updraft panel.
- Time starts at 1 minute, when the driver first writes output, not at 0.
- Number fields are labelled per kg, the unit P3 uses, not per m³.
- Points without ice or echo are masked, which removes most of the false colour around the cloud edge.
- Mixing ratios above the top contour level get the darkest colour, instead of being left white.
- Diameters of 55-60 mm have their own colour, instead of repeating the one for 0-1 mm.

```{code-cell} ipython3
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr
from matplotlib.lines import Line2D
```

## Read the run

```{code-cell} ipython3
zarr_path = "../out_p3.zarr"
run_title = "P3 kinematic driver"

ds = xr.open_zarr(zarr_path, consolidated=False).load()
ds = ds.assign_coords(height=ds.height / 1000)
ds.height.attrs = {"long_name": "Height", "units": "km"}
ds.time.attrs = {"long_name": "Time (min)"}
ds
```

## Contour levels and colours

```{code-cell} ipython3
n_colors = ["blue", "lightskyblue", "green", "limegreen", "yellow", "orange", "red", "darkviolet"]
rho_colors = ["lightgrey", "lightskyblue", "dodgerblue", "blue", "limegreen", "forestgreen",
              "darkgreen", "yellow", "red", "darkred"]
di_colors = ["lightgrey", "grey", "lightskyblue", "dodgerblue", "blue", "limegreen", "forestgreen",
             "darkgreen", "yellow", "orange", "salmon", "red", "violet", "darkviolet", "indigo", "black"]
ze_colors = ["lightgrey", "darkgrey", "grey", "lightskyblue", "dodgerblue", "blue", "limegreen",
             "forestgreen", "darkgreen", "yellow", "orange", "salmon", "red", "darkred",
             "darkviolet", "indigo"]

liquid_levels = [0.001, 0.1, 1, 2.5, 5, 7.5, 10]
ice_levels = [0.001, 0.1, 1, 2.5, 5, 7.5, 10, 12.5, 15]

styles = {
    "w": dict(levels=[0, 1, 2, 3, 4, 5], colors=["white", "gainsboro", "lightgrey", "darkgrey", "grey"]),
    "ze": dict(levels=[-30, -10, *range(0, 75, 5)], colors=ze_colors),
    "qc": dict(levels=liquid_levels, cmap="Greens", extend="max"),
    "qr": dict(levels=liquid_levels, cmap="Reds", extend="max"),
    "qi": dict(levels=ice_levels, cmap="Blues", extend="max"),
    "log_n": dict(levels=list(range(-1, 8)), colors=n_colors),
    "fraction": dict(levels=np.linspace(0, 1, 11), cmap="RdYlBu_r"),
    "rho": dict(levels=list(range(0, 1001, 100)), colors=rho_colors),
    "di": dict(levels=[0, 1, 2, 3, 4, *range(5, 65, 5)], colors=di_colors),
}
```

```{code-cell} ipython3
def positive(field):
    """Mask the points where a field is zero."""
    return field.where(field > 0)


def panel(ax, field, style, title, units):
    """Filled time-height contours of one field."""
    options = {"extend": "neither"} | styles[style]
    ticks = options["levels"][:: 1 if len(options["levels"]) <= 11 else 2]
    field.plot.contourf(ax=ax, x="time", y="height", add_labels=False,
                        cbar_kwargs=dict(label=units, ticks=ticks, format="%g"), **options)
    ax.set_title(title, loc="left")


def outline(ax, mixing_ratio, color):
    """Dotted line around the region that holds a condensate (more than 1e-6 g/kg)."""
    if mixing_ratio.max() > 1e-9:
        mixing_ratio.plot.contour(ax=ax, x="time", y="height", levels=[1e-9], colors=[color],
                                  linewidths=1, linestyles="dotted", add_labels=False)


def label_axes(axes):
    for ax in axes[:, 0]:
        ax.set_ylabel("Height (km)")
    for ax in axes[-1, :]:
        ax.set_xlabel("Time (min)")
```

## General fields

Mixing ratios are in g kg⁻¹. The ice fields here are sums over all ice categories.

```{code-cell} ipython3
fig, axes = plt.subplots(4, 2, figsize=(12, 12), sharex=True, layout="constrained")
(ax_w, ax_rain), (ax_ze, ax_n), (ax_qc, ax_qr), (ax_qi, ax_key) = axes

panel(ax_w, positive(ds.w), "w", "Updraft $w$", "m s$^{-1}$")
panel(ax_ze, ds.ze.where(ds.ze > -99), "ze", "Reflectivity $Z_e$", "dBZ")
panel(ax_n, np.log10(positive(ds.nitot_sum)), "log_n", "Ice number $\\log_{10} N_{i,tot}$", "log$_{10}$(kg$^{-1}$)")
panel(ax_qc, ds.qc * 1e3, "qc", "Cloud $Q_c$", "g kg$^{-1}$")
panel(ax_qr, ds.qr * 1e3, "qr", "Rain $Q_r$", "g kg$^{-1}$")
panel(ax_qi, ds.qitot_sum * 1e3, "qi", "Ice $Q_{i,tot}$", "g kg$^{-1}$")

outlines = {"cloud": (ds.qc, "green"), "rain": (ds.qr, "red"), "ice": (ds.qitot_sum, "blue")}
for ax in (ax_qc, ax_qr, ax_qi):
    for mixing_ratio, color in outlines.values():
        outline(ax, mixing_ratio, color)

ax_rain.plot(ds.time, ds.prt_liq, color="red", lw=2, label="liquid")
ax_rain.plot(ds.time, ds.prt_sol, color="blue", lw=2, label="solid")
ax_rain.set_title("Surface precipitation", loc="left")
ax_rain.set_ylabel("mm h$^{-1}$")
ax_rain.set_ylim(bottom=0)
ax_rain.legend(frameon=False)

label_axes(axes)
ax_key.set_axis_off()
ax_key.legend(handles=[Line2D([], [], color=color, ls="dotted", label=f"edge of {name}")
                       for name, (_, color) in outlines.items()],
              loc="center", frameon=False, title="Dotted lines")
ax_qr.tick_params(labelbottom=True)
ax_qr.set_xlabel("Time (min)")
fig.suptitle(run_title, fontsize=16, fontweight="bold");
```

## Ice categories

One column for each ice category.
The rime fraction leaves out the liquid on the ice: it is rime mass over total ice mass less liquid mass.
The dotted line is the edge of the ice.

```{code-cell} ipython3
dry_ice = ds.qitot - ds.qiliq
ice_panels = [
    (ds.qitot * 1e3, "qi", "Ice $Q_{i,tot}$", "g kg$^{-1}$"),
    (positive(ds.qirim) / positive(dry_ice), "fraction", "Rime fraction $F_{i,rim}$", "fraction"),
    (positive(ds.qiliq) / positive(ds.qitot), "fraction", "Liquid fraction $F_{i,liq}$", "fraction"),
    (np.log10(positive(ds.nitot)), "log_n", "Number $\\log_{10} N_{i,tot}$", "log$_{10}$(kg$^{-1}$)"),
    (positive(ds.rhoi), "rho", "Bulk density $\\rho_i$", "kg m$^{-3}$"),
    (positive(ds.di) * 1e3, "di", "Mean diameter $D_i$", "mm"),
]

ncat = ds.sizes["category"]
fig, axes = plt.subplots(len(ice_panels), ncat, figsize=(1 + 6 * ncat, 16), squeeze=False,
                         sharex=True, sharey=True, layout="constrained")
for column, category in enumerate(ds.category.values):
    for ax, (field, style, title, units) in zip(axes[:, column], ice_panels):
        if ncat > 1:
            title = f"{title}, category {category}"
        panel(ax, field.sel(category=category), style, title, units)
        outline(ax, ds.qitot.sel(category=category), "black")
label_axes(axes)
fig.suptitle(f"{run_title}: ice categories", fontsize=16, fontweight="bold");
```
