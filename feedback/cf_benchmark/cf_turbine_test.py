"""Profiles-only test: country capacity factors for alternative wind turbines.

Reuses the v11 availability matrices and the 2019 cutout. Mirrors
build_renewable_profiles: per-bus CF = sum(A*area*cf^2)/sum(A*area*cf)
(layout is CF-weighted), times correction_factor. Countries are weighted by
the capacity the v11 2030 solve actually built per bus. Writes nothing to the
repo; output goes to the scratchpad. No snakemake, no solve.
"""
import os
import sys
import time
from pathlib import Path

import atlite
import numpy as np
import pandas as pd
import pypsa
import xarray as xr

OUT = Path(sys.argv[1])
REPO = Path.home() / "work/pypsa-eurelectric"
RES = REPO / "resources/2026-05-24/Flex_2030_cap11_H2push_gas35"
NET = REPO / "results/2026-05-24/Flex_2030_cap11_H2push_gas35/networks/base_s_37___2030.nc"
CUTOUT = REPO / "data/cutout/archive/v1.0/europe-2019-sarah3-era5.nc"

TECHS = {
    "onwind": (1.0, ["Vestas_V112_3MW", "NREL_ReferenceTurbine_2020ATB_4MW", "NREL_ReferenceTurbine_2020ATB_7MW"]),
    "offwind-ac": (0.8855, ["NREL_ReferenceTurbine_2020ATB_5.5MW", "NREL_ReferenceTurbine_2020ATB_15MW_offshore", "Vestas_V164_7MW_offshore"]),
    "offwind-dc": (0.8855, ["NREL_ReferenceTurbine_2020ATB_5.5MW", "NREL_ReferenceTurbine_2020ATB_15MW_offshore", "Vestas_V164_7MW_offshore"]),
}

t0 = time.time()
n = pypsa.Network(NET)
G = n.generators
cutout = atlite.Cutout(CUTOUT)
area = cutout.grid.to_crs(3035).area / 1e6
area = xr.DataArray(area.values.reshape(cutout.shape), [cutout.coords["y"], cutout.coords["x"]])

rows = []
for tech, (corr, turbines) in TECHS.items():
    A = xr.open_dataarray(RES / f"availability_matrix_37_{tech}.nc")
    built = G[(G.carrier == tech) & (G.p_nom_opt > 1)]
    w_bus = built.p_nom_opt.groupby(built.bus).sum()  # bus names like "DE0 0"
    for turb in turbines:
        t = time.time()
        cf = cutout.wind(turbine=turb, smooth=False, add_cutout_windspeed=True, capacity_factor=True)
        Aw = A * area
        num = (Aw * cf * cf).sum(["x", "y"])
        den = (Aw * cf).sum(["x", "y"])
        bus_cf = (corr * num / den).to_pandas()
        # top-third resource class (3 classes over the bus's CF range): illustrative upper bound
        cfb = cf * xr.where(A > 0, 1, np.nan)
        lo, hi = cfb.min(["x", "y"]), cfb.max(["x", "y"])
        top = xr.where(cf >= lo + 2 * (hi - lo) / 3, 1, 0) * Aw
        bus_top = (corr * (top * cf * cf).sum(["x", "y"]) / (top * cf).sum(["x", "y"])).to_pandas()
        for bus in bus_cf.index:
            rows.append(dict(tech=tech, turbine=turb, bus=bus, country=bus[:2], cf=bus_cf[bus],
                             cf_top_class=bus_top.get(bus, np.nan), built_MW=w_bus.get(bus, 0.0)))
        print(f"{tech} {turb}: {time.time() - t:.0f}s", flush=True)

df = pd.DataFrame(rows)
df.to_csv(OUT / "cf_turbine_test_bus.csv", index=False)


def wavg(g, col):
    w = g.built_MW if g.built_MW.sum() > 0 else pd.Series(1.0, index=g.index)
    return (g[col] * w).sum() / w.sum()


df["supcar"] = df.tech.str.replace(r"offwind-(ac|dc)", "offwind", regex=True)
ct = df.groupby(["supcar", "turbine", "country"]).apply(
    lambda g: pd.Series({"cf": wavg(g, "cf"), "cf_top_class": wavg(g, "cf_top_class"), "built_GW": g.built_MW.sum() / 1e3}))
ct.round(3).to_csv(OUT / "cf_turbine_test_country.csv")
pd.set_option("display.width", 220, "display.max_rows", 400)
print(ct["cf"].unstack("turbine").round(3).to_string())
print(f"total {time.time() - t0:.0f}s")
