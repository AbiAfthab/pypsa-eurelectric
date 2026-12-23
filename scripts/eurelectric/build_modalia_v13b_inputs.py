# SPDX-FileCopyrightText: Contributors to PyPSA-Eurelectric
#
# SPDX-License-Identifier: MIT
"""
Build the v13b storage and electrolyser input files from ERAA 2026 (post-CfE,
NECP-based scenario).

Decisions (MODALIA feedback, 21 Dec 2026):
  - utility batteries: floor = max(v11 floor, ERAA utility-scale) per country
  - home batteries:    floor = ERAA residential where ERAA reports it; the old
                       floors (copies of the utility values) are dropped
                       elsewhere. Energy comes from sector.home_battery_min_hours.
  - electrolysers:     floor = ERAA national targets
  - PHS:               floor = ERAA open + closed loop pumping; the model keeps
                       its own value where it is higher (applied in
                       prepare_sector_network: never below today's fleet)

ERAA covers 2028-2035. 2040 and 2050 hold the 2035 value, and floors never
decrease over time. ERAA market nodes are mapped to countries by their first two
letters (UK -> GB).

Inputs : data/eraa2026_postcfe/dashboard/Generation Capacities.csv
         data/battery_p_nom_min_11.csv
Outputs: data/battery_p_nom_min_13.csv
         data/electrolyser_p_nom_min_13.csv
         data/phs_p_nom_min_13.csv
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
ERAA = ROOT / "data/eraa2026_postcfe/dashboard/Generation Capacities.csv"
YEARS = [2030, 2035, 2040, 2050]
ERAA_YEAR = {2030: 2030, 2035: 2035, 2040: 2035, 2050: 2035}


def eraa_by_country(techs: list[str]) -> pd.DataFrame:
    """MW per country (rows) and model year (columns), floors non-decreasing."""
    g = pd.read_csv(ERAA, encoding="utf-8-sig")
    g = g[
        (g.data_version == "ERAA 2026 post-CfE")
        & (g.STUDY_SCENARIO == "NECP-based")
        & (g.Operational_Status != "Mothballed")
        & g.Technology.isin(techs)
    ]
    ct = g.Market_Node.str[:2].replace({"UK": "GB"})
    t = g.groupby([ct, "Target year"]).Value.sum().unstack()
    out = pd.DataFrame({y: t.get(ERAA_YEAR[y]) for y in YEARS})
    out = out[out.fillna(0).sum(axis=1) > 0]
    return out.cummax(axis=1)


def write_floor_file(df: pd.DataFrame, carrier_col: str, path: Path) -> None:
    """Write the two-header-row layout used by the battery and gas floor files."""
    rows = []
    for (country, carrier), r in df.iterrows():
        row = [country, carrier]
        for y in YEARS:
            mn, mx = r.get((y, "min")), r.get((y, "max"))
            row += ["" if pd.isna(mn) else round(float(mn), 2), "" if pd.isna(mx) else round(float(mx), 2)]
        rows.append(row)
    head1 = ["", ""] + [str(y) for y in YEARS for _ in (0, 1)]
    head2 = ["country", carrier_col] + ["min", "max"] * len(YEARS)
    with open(path, "w") as f:
        for line in [head1, head2, *rows]:
            f.write(",".join(str(x) for x in line) + "\n")
    print(f"wrote {path.relative_to(ROOT)} ({len(rows)} rows)")


def main():
    v11 = pd.read_csv(ROOT / "data/battery_p_nom_min_11.csv", index_col=[0, 1], header=[0, 1])
    v11.columns = pd.MultiIndex.from_tuples([(int(y), k) for y, k in v11.columns])
    v11 = v11.apply(pd.to_numeric, errors="coerce")

    util = eraa_by_country(["Battery utility scale"])
    home = eraa_by_country(["Battery residential"])
    ely = eraa_by_country(["Electrolyser"])
    phs = eraa_by_country(["Open loop pumping", "Closed loop pumping"])

    countries = sorted(set(v11.index.get_level_values(0)) | set(util.index))
    bat = {}
    for ct in countries:
        # utility: max(v11, ERAA), non-decreasing, and max raised if needed
        old = v11.loc[(ct, "battery")] if (ct, "battery") in v11.index else None
        mins = pd.Series(
            {y: max(old[(y, "min")] if old is not None and pd.notna(old[(y, "min")]) else 0.0,
                    util.at[ct, y] if ct in util.index and pd.notna(util.at[ct, y]) else 0.0)
             for y in YEARS}
        ).cummax()
        if (mins > 0).any():
            r = {}
            for y in YEARS:
                r[(y, "min")] = mins[y]
                mx = old[(y, "max")] if old is not None else float("nan")
                r[(y, "max")] = max(mx, mins[y]) if pd.notna(mx) else float("nan")
            bat[(ct, "battery")] = r
        # home: ERAA residential only
        if ct in home.index:
            oldh = v11.loc[(ct, "home battery")] if (ct, "home battery") in v11.index else None
            r = {}
            for y in YEARS:
                r[(y, "min")] = home.at[ct, y]
                mx = oldh[(y, "max")] if oldh is not None else float("nan")
                r[(y, "max")] = max(mx, home.at[ct, y]) if pd.notna(mx) else float("nan")
            bat[(ct, "home battery")] = r
    bat = pd.DataFrame(bat).T
    bat.index.names = ["country", "carrier"]
    write_floor_file(bat, "carrier", ROOT / "data/battery_p_nom_min_13.csv")

    e = pd.DataFrame({(y, "min"): ely[y] for y in YEARS})
    e.index = pd.MultiIndex.from_product([e.index, ["H2 Electrolysis"]], names=["country", "carrier"])
    write_floor_file(e, "carrier", ROOT / "data/electrolyser_p_nom_min_13.csv")

    p = pd.DataFrame({(y, "min"): phs[y] for y in YEARS})
    p.index = pd.MultiIndex.from_product([p.index, ["PHS"]], names=["country", "carrier"])
    write_floor_file(p, "carrier", ROOT / "data/phs_p_nom_min_13.csv")

    def tot(df, carrier):
        s = df.xs(carrier, level=1) if carrier in df.index.get_level_values(1) else df
        return {y: round(s[(y, "min")].sum() / 1e3, 1) for y in YEARS}

    print("EU totals (GW, all countries in file):")
    print("  utility battery", tot(bat, "battery"))
    print("  home battery   ", tot(bat, "home battery"))
    print("  electrolysers  ", tot(e, "H2 Electrolysis"))
    print("  PHS (ERAA)     ", tot(p, "PHS"))


if __name__ == "__main__":
    main()
