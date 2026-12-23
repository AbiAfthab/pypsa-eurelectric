# SPDX-FileCopyrightText: Contributors to PyPSA-Eurelectric
#
# SPDX-License-Identifier: MIT
"""
Derive per-country correction factors for renewable availability profiles.

factor = observed CF (Eurostat, calibration year) / model CF (same weather year)

The model CF is read from the *uncorrected* profile files
(``resources/<run>/profile_<clusters>_<tech>.nc``), weighted per bus by the
capacity a reference solved network built, so re-running this script never
compounds earlier corrections.

Guardrails (see ``feedback/res_cf_calibration_plan.md``):
  - apply only where |factor - 1| > --threshold
  - clip to [--lo, --hi]
  - skip unreliable statistics: fleet < --min-mw, fleet growth within the year
    > --growth-max, or calibration year deviating > --stable from the
    multi-year mean
  - onshore wind only where the country has (almost) no offshore wind, because
    Eurostat does not split wind generation on/offshore

Eurostat inputs (JSON-stat, see data/eurostat_res_2019_2023/README.md):
  gen.json  nrg_bal_peh, GEP, GWh, siec RA300 (wind), RA420 (solar PV)
  cap.json  nrg_inf_epcrw, CAP_NET_ELC, MW, siec RA300/RA310/RA320/RA420

Example
-------
python scripts/eurelectric/calibrate_res_correction_factors.py \
    --profiles-dir resources/2026-05-24/Flex_2030_cap11_H2push_gas35 \
    --network results/2026-05-24/Flex_2030_cap11_H2push_gas35/networks/base_s_37___2030.nc \
    --cutout europe-2019-sarah3-era5 --year 2019 \
    --out data/res_correction_factors_europe-2019-sarah3-era5.csv
"""

import argparse
import itertools
import json
from pathlib import Path

import pandas as pd
import pypsa
import xarray as xr

MEMBER_COUNTRIES = {"DE", "IT", "ES", "GR", "FR", "DK"}
SIEC = {"RA300": "wind", "RA310": "onwind", "RA320": "offwind", "RA420": "solar"}
# file carrier -> (profile technology used as model CF, Eurostat series)
CALIBRATED = {"onwind": ("onwind", "wind"), "solar": ("solar", "solar")}


def read_jsonstat(fn: Path) -> pd.DataFrame:
    d = json.loads(fn.read_text())
    cats = [
        [k for k, _ in sorted(d["dimension"][i]["category"]["index"].items(), key=lambda kv: kv[1])]
        for i in d["id"]
    ]
    rows = [
        dict(zip(d["id"], combo), value=d["value"][str(flat)])
        for flat, combo in enumerate(itertools.product(*cats))
        if str(flat) in d["value"]
    ]
    df = pd.DataFrame(rows)
    df["geo"] = df["geo"].replace({"EL": "GR", "UK": "GB"})
    df["tech"] = df["siec"].map(SIEC)
    df["year"] = df["time"].astype(int)
    return df.pivot_table(index=["geo", "tech"], columns="year", values="value", aggfunc="sum")


def observed_cf(eurostat_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    gen = read_jsonstat(eurostat_dir / "gen.json")  # GWh
    cap = read_jsonstat(eurostat_dir / "cap.json")  # MW, end of year
    years = [y for y in gen.columns if y in cap.columns and y - 1 in cap.columns]
    # Eurostat sometimes reports a missing capacity as 0 (e.g. RO wind 2023):
    # only use years where the capacity is reported at both year ends.
    cf = pd.DataFrame(
        {
            y: (gen[y] * 1e3 / (((cap[y] + cap[y - 1]) / 2) * 8760)).where(
                (cap[y].reindex(gen.index) > 0) & (cap[y - 1].reindex(gen.index) > 0)
            )
            for y in years
        }
    )
    return cf, cap


def model_cf(profiles_dir: Path, network: Path, clusters: str) -> pd.DataFrame:
    n = pypsa.Network(network)
    out = {}
    for file_car, (tech, _) in CALIBRATED.items():
        with xr.open_dataset(profiles_dir / f"profile_{clusters}_{tech}.nc") as ds:
            if "year" in ds.indexes:
                ds = ds.sel(year=ds.year.min(), drop=True)
            bus_cf = ds["profile"].mean("time").to_pandas()  # bus x bin
        if isinstance(bus_cf, pd.DataFrame):
            bus_cf = bus_cf.mean(axis=1)  # resource_classes == 1 -> one bin
        g = n.generators[(n.generators.carrier == tech) & (n.generators.p_nom_opt > 1)]
        w = g.p_nom_opt.groupby(g.bus).sum()
        df = pd.DataFrame({"cf": bus_cf, "w": w.reindex(bus_cf.index).fillna(0.0)})
        df["country"] = n.buses.country.reindex(df.index).values
        df = df[df.w > 0]
        out[file_car] = (df.cf * df.w).groupby(df.country).sum() / df.w.groupby(df.country).sum()
    return pd.DataFrame(out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--eurostat-dir", default="data/eurostat_res_2019_2023")
    p.add_argument("--profiles-dir", required=True)
    p.add_argument("--network", required=True, help="solved network used for capacity weights")
    p.add_argument("--clusters", default="37")
    p.add_argument("--cutout", required=True, help="cutout the profiles were built with")
    p.add_argument("--year", type=int, default=2019, help="calibration year = weather year")
    p.add_argument("--out", required=True)
    p.add_argument("--threshold", type=float, default=0.10)
    p.add_argument("--lo", type=float, default=0.70)
    p.add_argument("--hi", type=float, default=1.50)
    p.add_argument("--min-mw", type=float, default=300)
    p.add_argument("--growth-max", type=float, default=0.40)
    p.add_argument("--stable", type=float, default=0.20)
    p.add_argument("--max-offshore-share", type=float, default=0.05)
    a = p.parse_args()

    obs, cap = observed_cf(Path(a.eurostat_dir))
    mean_cols = [c for c in obs.columns if isinstance(c, int)]
    mod = model_cf(Path(a.profiles_dir), Path(a.network), a.clusters)
    y = a.year

    rows = []
    for file_car, (_, series) in CALIBRATED.items():
        for ct, m in mod[file_car].dropna().items():
            o = obs[y].get((ct, series), float("nan"))
            o_mean = obs.loc[(ct, series), mean_cols].mean() if (ct, series) in obs.index else float("nan")
            c_now = cap[y].get((ct, series), float("nan"))
            c_prev = cap[y - 1].get((ct, series), float("nan"))
            growth = (c_now - c_prev) / c_prev if c_prev and c_prev > 0 else float("nan")
            off = cap[y].get((ct, "offwind"), 0.0)
            off_share = off / c_now if file_car == "onwind" and c_now and c_now > 0 else 0.0
            raw = o / m if pd.notna(o) and m > 0 else float("nan")

            if pd.isna(raw):
                note = f"no Eurostat {y} value"
            elif off_share > a.max_offshore_share:
                note = "Eurostat wind not split on/offshore (offshore fleet)"
            elif pd.isna(c_now) or c_now < a.min_mw:
                note = f"fleet < {a.min_mw:.0f} MW"
            elif pd.notna(growth) and growth > a.growth_max:
                note = f"fleet grew {growth:.0%} in {y} (statistic unreliable)"
            elif pd.notna(o_mean) and abs(o / o_mean - 1) > a.stable:
                note = f"{y} atypical vs multi-year mean"
            elif abs(raw - 1) <= a.threshold:
                note = f"within +/-{a.threshold:.0%}"
            else:
                note = "applied"

            factor = min(max(raw, a.lo), a.hi) if note == "applied" else 1.0
            if note == "applied" and abs(factor - raw) > 1e-9:
                note = f"capped (raw {raw:.2f})"
            rows.append(
                dict(
                    country=ct,
                    carrier=file_car,
                    factor=round(factor, 3),
                    raw_ratio=round(raw, 3) if pd.notna(raw) else None,
                    model_cf=round(m, 4),
                    observed_cf=round(o, 4) if pd.notna(o) else None,
                    observed_cf_mean=round(o_mean, 4) if pd.notna(o_mean) else None,
                    member_country=ct in MEMBER_COUNTRIES,
                    note=note,
                    calibration_year=y,
                    calibration_cutout=a.cutout,
                )
            )

    df = pd.DataFrame(rows).sort_values(["carrier", "country"])
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(a.out, index=False)
    applied = df[df.factor != 1.0]
    print(f"Wrote {a.out}: {len(applied)} of {len(df)} country/carrier factors differ from 1")
    print(applied[["country", "carrier", "factor", "model_cf", "observed_cf", "note"]].to_string(index=False))


if __name__ == "__main__":
    main()
