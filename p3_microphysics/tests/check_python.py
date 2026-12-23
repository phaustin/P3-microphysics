"""Run the wrapped kinematic driver in all four configurations and check its output.

    check_python.py [--limits]

Needs the installed p3_microphysics package. The results are rounded to the digits
that execld prints and compared with the same reference output as execld. They must be
equal on osx-arm64; elsewhere they must stay within reference/limits.json, as explained
in check_kin1d.py. Use --limits to apply the limits on osx-arm64 too, for a package built
with a compiler other than gfortran. Each configuration needs its own process, because P3 can be
initialized only once.
"""
import gzip
import json
import platform
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from check_kin1d import CONFIGURATIONS, REFERENCE, ROUNDING, WINDOWS, differences

LIMITS = "--limits" in sys.argv[1:]
EXACT = sys.platform == "darwin" and platform.machine() == "arm64" and not LIMITS


def run(name):
    """Return the columns of out_p3.dat, unrounded, from the wrapped subroutines."""
    import p3_microphysics as p3

    ncat, *options = CONFIGURATIONS[name]
    data_dir = p3.data_dir()
    f32 = np.float32

    # Failures must be reported, not end the process
    assert p3.init_p3("/nonexistent", ncat, *options) == 1
    z = np.loadtxt(data_dir / "levels/levs_41.dat", skiprows=3, usecols=2, dtype=f32)
    nk = z.size
    no_ice = np.zeros((nk, ncat), f32)
    state = [np.full(nk, 280, f32), *np.zeros((5, nk), f32), *[no_ice] * 6]
    ones = np.ones(nk, f32)
    assert p3.microphysics(1, 10, ones, ones, ones, *options, *state[:2], *state)[-1] == 1
    assert p3.init_p3(str(data_dir / "lookup_tables"), ncat, *options) == 0
    assert p3.init_p3(str(data_dir / "lookup_tables"), ncat, *options) == 0
    assert p3.init_p3(str(data_dir / "lookup_tables"), ncat + 1, *options) == 2
    assert p3.advect(100 * ones, 0 * ones, 0 * ones, 10, 12000, 9.81, 1005, *state)[-1] == 1
    assert p3.updraft(100, 1e5, z, ones, 2, 5, 3600, 12000, 5000, 5400, 5400)[-1] == 1

    p, z_snd, t, td = np.loadtxt(data_dir / "soundings/snd_input.KOUN_00z1june2008.data",
                                 skiprows=6, usecols=range(4), max_rows=70, dtype=f32).T
    assert p3.sounding_profiles(z[::-1], z_snd, p, t, td, 287)[-1] == 1
    p, t, qv, rho, dz, stat = p3.sounding_profiles(z, z_snd, p * 100, t + f32(273.15),
                                                   td + f32(273.15), 287)
    assert stat == 0

    qv_init = qv
    state = [t, qv, *np.zeros((4, nk), f32), *[no_ice] * 6]
    dt, rows = 10, []
    for step in range(1, 541):
        w, div, comp, stat = p3.updraft(step * dt, dt, z, rho, 2, 5, 3600, 12000, 5000, 5400, 5400)
        assert stat == 0
        t_old, qv_old = state[:2]
        *state, stat = p3.advect(w, div, comp, dt, 12000, 9.81, 1005, *state)
        assert stat == 0
        out = p3.microphysics(step, dt, w, p, dz, *options, t_old, qv_old, *state)
        state = list(out[:12])
        prt_liq, prt_sol, ze, _, _, _, di, rhoi, stat = out[12:]
        assert stat == 0
        state[1] = p3.limit_drying(z, qv_init, 1000, 0.4, state[1])

        if step % 6 == 0:
            t, _, qc, nc, qr, nr, *ice = state
            qitot, qirim, qiliq, nitot = ice[:4]
            frim = fliq = dmr = 0 * z
            if ncat == 1:
                with np.errstate(divide="ignore", invalid="ignore"):
                    frim = np.where(qitot > 0, qirim / (qitot - qiliq), 0)[:, 0]
                    fliq = np.where(qitot > 0, qiliq / qitot, 0)[:, 0]
                    dmr = np.where(nr > 0, (6 * qr / (f32(np.pi) * 1000 * nr)) ** f32(1 / 3), 0)
            columns = [z, w, 0 * z + f32(prt_liq) * f32(3.6e6), 0 * z + f32(prt_sol) * f32(3.6e6),
                       ze, t - f32(273.15), qc, qr, nc, nr, qitot.sum(1), nitot.sum(1),
                       frim, fliq, dmr]
            for i in range(ncat):
                columns += [field[:, i] for field in (*ice, rhoi, di)]
            rows.append(np.column_stack(columns))
    return np.concatenate(rows)


def check(name):
    raw = "\n".join(" ".join(f"{x:.3e}" for x in row) for row in run(name)).encode()
    ref = gzip.decompress((REFERENCE / f"out_p3_{name}.dat.gz").read_bytes())
    stats, diff = differences(raw, ref)
    if not diff.any():
        print(f"{name}: identical")
        return 0
    row, col = np.unravel_index(diff.argmax(), diff.shape)
    print(f"{name}: {np.count_nonzero(diff)} of {diff.size} values differ; "
          f"worst point {diff.max():.2e} of column maximum (row {row}, column {col})")
    limits = json.loads((REFERENCE / "limits.json").read_text())
    limits = (limits["windows"] if WINDOWS else limits)[name]
    failed = EXACT
    for stat, values in stats.items():
        allowed = np.maximum(limits[stat], ROUNDING)
        for c in np.flatnonzero(values > allowed):
            print(f"  column {c}: {stat} {values[c]:.2e} exceeds {allowed[c]:.2e}")
            failed = True
    return int(failed)


if __name__ == "__main__":
    names = [arg for arg in sys.argv[1:] if arg != "--limits"]
    if names:
        sys.exit(check(names[0]))
    options = ["--limits"] if LIMITS else []
    with ThreadPoolExecutor() as pool:
        codes = list(pool.map(
            lambda name: subprocess.run([sys.executable, __file__, name, *options]).returncode, CONFIGURATIONS))
    print("FAILED" if any(codes) else "passed")
    sys.exit(any(codes))
