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

# P3 kinematic driver, run from Python

The run and the figures of `plot_kin1d_notebook.md`, without `execld`, `out_p3.dat` or a zarr store:
this notebook steps the kinematic driver itself, by calling the Fortran subroutines of `p3_microphysics/p3_kin1d.f90`.
Install them first, from the root of the repository:

    pixi run install

The results are those of `execld`, but in full single precision instead of the four digits that it prints.
The introduction to `plot_kin1d_notebook.md` lists how the figures differ from those of `plot_kin1d.py`.

```{code-cell} ipython3
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from matplotlib.lines import Line2D

import p3_microphysics as p3
```

## Settings

These are the values set in `cld1d.f90` and `p3_config.txt`.
P3 can be initialized only once in a process, so restart the kernel after changing `ncat`, `triple_moment` or `liquid_fraction`.

```{code-cell} ipython3
run_title = "P3 kinematic driver"

ncat = 1                # number of ice categories
triple_moment = True    # triple-moment ice
liquid_fraction = True  # predict the liquid fraction of ice

dt = 10                 # time step (s)
minutes = 90            # length of the run
output_every = 6        # steps between outputs

updraft = dict(
    ampa=2, ampb=5,     # initial and maximum peak updraft (m/s)
    t_end=3600,         # no updraft after this time (s)
    h=12000,            # maximum height of the cloud top (m)
    htop0=5000,         # initial height of the cloud top (m)
    tscale1=5400,       # period of the updraft strength (s)
    tscale2=5400,       # period of the cloud top height (s)
)
grav, cp_air, rdgas = 9.81, 1005, 287
```

## Initial profiles

The Fortran is single precision, so the input is too.
Profiles run from the top of the column down.

```{code-cell} ipython3
def check(status, name):
    """Stop if a Fortran subroutine reports a problem; p3_kin1d.f90 explains the codes."""
    if status != 0:
        raise RuntimeError(f"{name} returned status {status}")


data_dir = p3.data_dir()
check(p3.init_p3(str(data_dir / "lookup_tables"), ncat, triple_moment, liquid_fraction), "init_p3")

z = np.loadtxt(data_dir / "levels/levs_41.dat", skiprows=3, usecols=2, dtype="float32")
p_snd, z_snd, t_snd, td_snd = np.loadtxt(
    data_dir / "soundings/snd_input.KOUN_00z1june2008.data",
    skiprows=6, max_rows=70, usecols=range(4), dtype="float32", unpack=True)

freezing = np.float32(273.15)
p, t, qv_init, rho, dz, status = p3.sounding_profiles(
    z, z_snd, 100 * p_snd, t_snd + freezing, td_snd + freezing, rdgas)
check(status, "sounding_profiles")
```

Save the initial profile as a parquet file, one row for each model level, top first.
The units are stored in the file too: `pd.read_parquet(profile_path).attrs["units"]` returns them.

```{code-cell} ipython3
profile_path = "../initial_profile.parquet"

profile = pd.DataFrame({
    "height": z,
    "pressure": p,
    "temperature": t,
    "qv": qv_init,
    "density": rho,
    "dz": dz,
})
profile.attrs["units"] = {
    "height": "m", "pressure": "Pa", "temperature": "K",
    "qv": "kg kg-1", "density": "kg m-3", "dz": "m",
}
profile.to_parquet(profile_path)
profile
```

## Time loop

`state` holds the prognostic variables, in the order the subroutines take and return them.

```{code-cell} ipython3
STATE = ["t", "qv", "qc", "nc", "qr", "nr", "qitot", "qirim", "qiliq", "nitot", "birim", "zitot"]
DIAGNOSTICS = ["prt_liq", "prt_sol", "ze", "effc", "effi", "vmi", "di", "rhoi"]

nk = z.size
nothing = np.zeros(nk, "float32")
no_ice = np.zeros((nk, ncat), "float32")
state = [t, qv_init] + 4 * [nothing] + 6 * [no_ice]
output = []

for step in range(1, minutes * 60 // dt + 1):
    w, div, comp, status = p3.updraft(step * dt, dt, z, rho, **updraft)
    check(status, "updraft")

    t_old, qv_old = state[:2]
    *state, status = p3.advect(w, div, comp, dt, updraft["h"], grav, cp_air, *state)
    check(status, "advect")

    *result, status = p3.microphysics(step, dt, w, p, dz, triple_moment, liquid_fraction,
                                      t_old, qv_old, *state)
    check(status, "microphysics")
    state, diagnostics = result[:len(STATE)], result[len(STATE):]

    # keep at least 40% of the initial moisture below 1 km
    state[1] = p3.limit_drying(z, qv_init, 1000, 0.4, state[1])

    if step % output_every == 0:
        output.append(dict(zip(STATE + DIAGNOSTICS, state + diagnostics), w=w))
```

## Collect the output

The names and units are those of the zarr store.

```{code-cell} ipython3
ALL_ICE = ["qitot", "qirim", "qiliq", "nitot", "birim", "zitot", "rhoi", "di"]
DIMS = {
    "prt_liq": ["time"], "prt_sol": ["time"],
    **{name: ["time", "height"] for name in ["w", "ze", "t", "qv", "qc", "nc", "qr", "nr"]},
    **{name: ["time", "height", "category"] for name in ALL_ICE},
}

ds = xr.Dataset(
    {name: (dims, np.array([fields[name] for fields in output], dtype="float32"))
     for name, dims in DIMS.items()},
    coords={
        "time": ("time", dt * output_every / 60 * np.arange(1, len(output) + 1), {"long_name": "Time (min)"}),
        "height": ("height", z / 1000, {"long_name": "Height", "units": "km"}),
        "category": np.arange(1, ncat + 1),
    },
)
ds["temp"] = ds.t - freezing             # degC
ds["prt_liq"] = ds.prt_liq * 3.6e6       # m/s to mm/h
ds["prt_sol"] = ds.prt_sol * 3.6e6
ds["qitot_sum"] = ds.qitot.sum("category")
ds["nitot_sum"] = ds.nitot.sum("category")
ds
```

## Save profiles every 15 minutes

Temperature, vapor and all the ice variables go to a zarr store, at 15, 30, ... minutes.
The initial profile is in the parquet file above.
As in `out_p3.zarr`, height is in m and the values are single precision; an existing store is replaced.

```{code-cell} ipython3
save_every = 15    # minutes
profiles_path = f"../profiles_{save_every}min.zarr"

ATTRIBUTES = {
    "t": ("K", "air temperature"),
    "qv": ("kg kg-1", "water vapor mixing ratio"),
    "qitot": ("kg kg-1", "ice total mass mixing ratio"),
    "qirim": ("kg kg-1", "ice rime mass mixing ratio"),
    "qiliq": ("kg kg-1", "ice liquid mass mixing ratio"),
    "nitot": ("kg-1", "ice number mixing ratio"),
    "birim": ("m3 kg-1", "ice rime volume mixing ratio"),
    "zitot": ("m6 kg-1", "ice sixth-moment mixing ratio"),
    "rhoi": ("kg m-3", "bulk density of ice"),
    "di": ("m", "mean diameter of ice"),
}

profiles = ds[list(ATTRIBUTES)].sel(time=ds.time % save_every == 0)
profiles = profiles.assign_coords(
    height=("height", z, {"units": "m", "long_name": "height above ground"}))
for name, (units, long_name) in ATTRIBUTES.items():
    profiles[name].attrs = {"units": units, "long_name": long_name}
profiles.attrs = {"title": f"P3 kinematic driver profiles every {save_every} minutes"}

profiles.to_zarr(profiles_path, mode="w", consolidated=False)
```

Read the store back to check it.

```{code-cell} ipython3
saved = xr.open_zarr(profiles_path, consolidated=False).load()
xr.testing.assert_identical(saved, profiles)
saved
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
