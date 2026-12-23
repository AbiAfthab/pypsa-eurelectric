# SPDX-FileCopyrightText: Contributors to PyPSA-Eurelectric
#
# SPDX-License-Identifier: MIT
"""
Derive per-country correction factors for offshore wind availability profiles.

Offshore counterpart of ``calibrate_res_correction_factors.py`` (option A of the
MODALIA offshore feedback: same calibration year and guardrails as onshore/PV).

factor = observed CF (ENTSO-E, calibration year) / model CF (same weather year)

Eurostat does not split wind generation on/offshore, so the observed CF comes
from ENTSO-E Transparency (A75 B18 generation, A68 installed capacity), written
by ``feedback/cf_benchmark/entsoe_offshore_cf.py`` to
``data/entsoe_offshore_2019_2023/offshore_cf_entsoe.csv``.

The model CF is read from the uncorrected profile files (offwind-ac, -dc,
-float), weighted per bus and technology by the capacity a reference solved
network built, so re-running never compounds earlier corrections.

Guardrails are the onshore ones (threshold, [lo, hi] clip, min fleet, max
in-year fleet growth, stability vs multi-year mean). Countries with no usable
observation keep 1.0, unless --fallback is given: then their CF is capped at
the observed CF of the calibrated countries (capacity-weighted), i.e.
factor = clip(ref_cf / model_cf, lo, 1). Sites already below that level
(e.g. Mediterranean) are left unchanged.

Output rows use carrier ``offwind`` (mapped to offwind-ac/-dc/-float by
``renewable_calibration.carriers`` in the config) and can be appended to the
onshore/PV factor file.
"""

import argparse
from pathlib import Path

import pandas as pd
import pypsa
import xarray as xr

MEMBER_COUNTRIES = {"DE", "IT", "ES", "GR", "FR", "DK"}
TECHS = ["offwind-ac", "offwind-dc", "offwind-float"]


def model_cf(profiles_dir: Path, network: Path, clusters: str) -> pd.DataFrame:
    n = pypsa.Network(network)
    parts = []
    for tech in TECHS:
        fn = profiles_dir / f"profile_{clusters}_{tech}.nc"
        if not fn.exists():
            continue
        with xr.open_dataset(fn) as ds:
            if "year" in ds.indexes:
                ds = ds.sel(year=ds.year.min(), drop=True)
            bus_cf = ds["profile"].mean("time").to_pandas()
        if isinstance(bus_cf, pd.DataFrame):
            bus_cf = bus_cf.mean(axis=1)
        g = n.generators[(n.generators.carrier == tech) & (n.generators.p_nom_opt > 1)]
        w = g.p_nom_opt.groupby(g.bus).sum()
        df = pd.DataFrame({"cf": bus_cf, "w": w.reindex(bus_cf.index).fillna(0.0)})
        df["country"] = n.buses.country.reindex(df.index).values
        parts.append(df[df.w > 0])
    df = pd.concat(parts)
    agg = pd.DataFrame(
        {
            "model_cf": (df.cf * df.w).groupby(df.country).sum() / df.w.groupby(df.country).sum(),
            "model_gw": df.w.groupby(df.country).sum() / 1e3,
        }
    )
    return agg


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--entsoe", default="data/entsoe_offshore_2019_2023/offshore_cf_entsoe.csv")
    p.add_argument("--profiles-dir", required=True)
    p.add_argument("--network", required=True, help="solved network used for capacity weights")
    p.add_argument("--clusters", default="37")
    p.add_argument("--cutout", required=True)
    p.add_argument("--year", type=int, default=2019)
    p.add_argument("--out", required=True)
    p.add_argument("--threshold", type=float, default=0.10)
    p.add_argument("--lo", type=float, default=0.70)
    p.add_argument("--hi", type=float, default=1.50)
    p.add_argument("--min-mw", type=float, default=300)
    p.add_argument("--growth-max", type=float, default=0.40)
    p.add_argument("--stable", type=float, default=0.20)
    p.add_argument("--min-coverage", type=float, default=0.85)
    p.add_argument("--fallback", action="store_true", help="cap no-data countries at the observed CF of calibrated ones")
    a = p.parse_args()

    obs = pd.read_csv(a.entsoe)
    obs = obs[obs.coverage >= a.min_coverage]
    mod = model_cf(Path(a.profiles_dir), Path(a.network), a.clusters)
    y = a.year

    rows = []
    for ct, r in mod.iterrows():
        o_ct = obs[obs.country == ct].set_index("year")
        o = o_ct.cf.get(y, float("nan"))
        o_mean = o_ct.cf.mean() if len(o_ct) else float("nan")
        c_now = o_ct.cap_end_mw.get(y, float("nan"))
        c_prev = o_ct.cap_start_mw.get(y, float("nan"))
        growth = (c_now - c_prev) / c_prev if c_prev and c_prev > 0 else float("nan")
        m = r.model_cf
        raw = o / m if pd.notna(o) and m > 0 else float("nan")

        if pd.isna(raw):
            note = f"no ENTSO-E {y} value"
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
                carrier="offwind",
                factor=factor,
                raw_ratio=round(raw, 3) if pd.notna(raw) else None,
                model_cf=round(m, 4),
                observed_cf=round(o, 4) if pd.notna(o) else None,
                observed_cf_mean=round(o_mean, 4) if pd.notna(o_mean) else None,
                member_country=ct in MEMBER_COUNTRIES,
                note=note,
                calibration_year=y,
                calibration_cutout=a.cutout,
                model_gw=round(r.model_gw, 2),
            )
        )

    df = pd.DataFrame(rows)
    used = df[df.note.str.startswith(("applied", "capped"))]
    if a.fallback and len(used):
        ref = (used.observed_cf * used.model_gw).sum() / used.model_gw.sum()
        nodata = ~df.note.str.startswith(("applied", "capped", "within"))
        fb = (ref / df.model_cf).clip(lower=a.lo, upper=1.0)
        df.loc[nodata, "factor"] = fb[nodata]
        df.loc[nodata, "note"] = df.loc[nodata, "note"] + (
            f"; fallback: CF capped at observed {ref:.3f} ({', '.join(used.country)})"
        )
    df["factor"] = df.factor.round(3)
    df = df.sort_values("country").drop(columns="model_gw")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(a.out, index=False)
    print(f"Wrote {a.out}")
    print(df[["country", "factor", "raw_ratio", "model_cf", "observed_cf", "note"]].to_string(index=False))


if __name__ == "__main__":
    main()
