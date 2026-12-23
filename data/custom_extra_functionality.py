# SPDX-FileCopyrightText: : 2023- The PyPSA-Eur Authors
#
# SPDX-License-Identifier: MIT

import logging
import os
from pathlib import Path

import pandera.pandas as pa
import pandas as pd
import xarray as xr

logger = logging.getLogger(__name__)

def restrict_heat_pumps(n, snapshots, snakemake):
    """
    Add custom Link constraints from a CSV file.

    CSV columns:
    - planning_horizon: e.g. 2030, 2040
    - name_regex: regex applied to Link component names
    - constraint_type: p_nom or energy
    - lower: lower bound (MW for p_nom, MWh for energy)
    - upper: upper bound (MW for p_nom, MWh for energy)

    Notes:
    - For 'added capacity' constraints, links are filtered to extendable only.
    - For 'supplied heat' constraints, extendability is ignored.
    - For 'used electricity' constraints, extendability is ignored.
    - If no links match a rule, that row is skipped (e.g. CY/MT are in the
      bounds file but not in the Eurelectric country list).
    """

    def _read_heat_pump_bounds(path: str, planning_horizon: int):
        """
        Read heat pump bounds from a CSV file and validate the schema.

        Parameters
        ----------
        path : str
            Path to the CSV file containing heat pump bounds.
        planning_horizon : int
            The planning horizon year to filter the bounds.
        """

        # Read input file with specific constraints
        df = pd.read_csv(path, dtype=str, comment="#", skip_blank_lines=True)

        schema = pa.DataFrameSchema(
            {
                "planning_horizon": pa.Column(int, nullable=False, regex=r"^\d{4}$"),
                "name_regex": pa.Column(str, nullable=False, regex=r".+"),
                "constraint_type": pa.Column(
                    str,
                    nullable=False,
                    checks=pa.Check.isin(["added capacity", "supplied heat", "used electricity"]),
                ),
                "lower": pa.Column(float, nullable=True),
                "upper": pa.Column(float, nullable=True),
            },
            checks=[
                pa.Check(
                    lambda df: df[["lower", "upper"]].notna().any(axis=1),
                    name="lower_or_upper_required",
                    error="At least one of 'lower' or 'upper' must be non-NaN.",
                )
            ],
            coerce=True,
        )

        df = schema.validate(df)

        df = df[df["planning_horizon"] == planning_horizon]

        return df

    bounds = _read_heat_pump_bounds(
        path=snakemake.input["heat_pump_bounds"],
        planning_horizon=int(snakemake.wildcards["planning_horizons"]),
    )

    # Fast return: No constraints to apply
    if bounds.empty:
        logger.info(
            f"Custom heat pump constraints activated, but no constraints defined in "
            f"{snakemake.input['heat_pump_bounds']} for planning_horizon={snakemake.wildcards['planning_horizons']}. "
            f"Skipping adding of additional constraints."
        )
        return

    # Each row can correspond to one lower and one upper constraint
    for row_id, row in bounds.iterrows():

        constraint_type = row["constraint_type"]

        lower_bound = row["lower"]
        upper_bound = row["upper"]
        
        # Find the affected links using regex on the name
        regex = row["name_regex"]
        matched_links = n.links.filter(regex=regex, axis="index").index

        # Apply this constraint only to extendable links
        # non-extendable links are not covered, because they do not have corresponding linopy variables
        if constraint_type == "added capacity":
            matched_links = n.links.loc[matched_links].query("`p_nom_extendable` == True").index

        if matched_links.empty:
            logger.warning(
                "Custom heat pump constraint %s has no Links matching %r "
                "(planning_horizon=%s, constraint_type=%s). Skipping.",
                row_id,
                regex,
                snakemake.wildcards["planning_horizons"],
                constraint_type,
            )
            continue

        # Limit the additional capacity added in the model run
        if constraint_type == "added capacity":

            lhs = n.model["Link-p_nom"].loc[matched_links].sum()

            if pd.notna(lower_bound):
                n.model.add_constraints(
                    lhs >= float(lower_bound), name=f"heat_pump_additional_capacity_lower_{row_id}"
                )
            if pd.notna(upper_bound):
                n.model.add_constraints(
                    lhs <= float(upper_bound), name=f"heat_pump_additional_capacity_upper_{row_id}"
                )

        elif constraint_type == "supplied heat":

            links_p = n.model["Link-p"].sel(name=matched_links)
            weightings = xr.DataArray(
                n.snapshot_weightings.loc[snapshots, "generators"],
                dims=["snapshot"],
                coords={"snapshot": snapshots},
            )

            # Use -p0 convention for delivered energy accounting.
            lhs = (-links_p * weightings).sum(["snapshot", "name"])

            if pd.notna(lower_bound):
                n.model.add_constraints(
                    lhs >= float(lower_bound), name=f"heat_pump_supplied_heat_lower_{row_id}"
                )
            if pd.notna(upper_bound):
                n.model.add_constraints(
                    lhs <= float(upper_bound), name=f"heat_pump_supplied_heat_upper_{row_id}"
                )
        elif constraint_type == "used electricity":
            
            # Link-p is p0, which is negative and heat provided in the model, so account for efficiency as well to get the electricity used
            links_p = n.model["Link-p"].sel(name=matched_links)
            weightings = xr.DataArray(
                n.snapshot_weightings.loc[snapshots, "generators"],
                dims=["snapshot"],
                coords={"snapshot": snapshots},
            )
            efficiency = n.get_switchable_as_dense("Link", "efficiency")[matched_links]

            # Use p0 convention for electricity used accounting.
            lhs = (-links_p * weightings * efficiency).sum(["snapshot", "name"])

            if pd.notna(lower_bound):
                n.model.add_constraints(
                    lhs >= float(lower_bound), name=f"heat_pump_used_electricity_lower_{row_id}"
                )
            if pd.notna(upper_bound):
                n.model.add_constraints(
                    lhs <= float(upper_bound), name=f"heat_pump_used_electricity_upper_{row_id}"
                )

        logger.info(
            f"Added custom heat pump constraint on links for {row['constraint_type']} with regex '{row['name_regex']}' over {len(matched_links)} links for planning_horizon={snakemake.wildcards['planning_horizons']}",
        )


def restrict_distribution_grid_investment(n, snapshots, snakemake):
    """
    Cap annualised distribution-grid investment for grid-study scenarios.

    Reads the annual investment budget (in bn EUR/year) from
    ``config["grid_study"]["distribution_grid_budget_bn_per_year"]``. The value
    may take three forms:

    * ``None`` (or unset): no constraint is added and the distribution grid
      expands freely (the "Build" scenario).
    * a scalar (int/float): the same cap is applied in every planning horizon.
    * a mapping ``{year: budget}``: a per-horizon trajectory. This is the usual
      form for myopic runs, where the cost-optimal investment differs strongly
      between horizons (e.g. 2030 vs. the incremental 2040 build). Years absent
      from the mapping - or explicitly set to ``null`` - are left uncapped.

    When a cap applies, total annualised capital expenditure on extendable
    ``electricity distribution grid`` links is limited to the budget:

        sum_over_links(Link-p_nom [MW] * capital_cost [EUR/MW/yr]) <= budget [EUR/yr]

    In myopic runs the previously-built grid is carried forward as fixed
    (non-extendable) capacity, so the cap bites only on the capacity ADDED in
    the horizon being solved.

    Both scenarios keep identical (normal) technology costs, so the resulting
    objective difference is a genuine system consequence of the investment
    restriction rather than an artefact of a cost multiplier.
    """

    budget_cfg = snakemake.config.get("grid_study", {}).get(
        "distribution_grid_budget_bn_per_year"
    )

    if budget_cfg is None:
        logger.info("grid_study: no distribution-grid investment budget applied.")
        return

    # Resolve the budget for the horizon currently being solved.
    if isinstance(budget_cfg, dict):
        year = snakemake.wildcards["planning_horizons"]
        # YAML parses bare years as ints; the wildcard is a string - try both.
        budget_bn = budget_cfg.get(int(year), budget_cfg.get(str(year)))
        if budget_bn is None:
            logger.info(
                "grid_study: no distribution-grid investment budget for "
                "planning_horizon=%s; leaving grid uncapped this horizon.",
                year,
            )
            return
    else:
        budget_bn = budget_cfg

    grid_links = n.links.index[
        (n.links.carrier == "electricity distribution grid") & n.links.p_nom_extendable
    ]

    if grid_links.empty:
        raise ValueError(
            "grid_study: no extendable 'electricity distribution grid' links found."
        )

    p_nom = n.model["Link-p_nom"].loc[grid_links]

    if len(p_nom.dims) != 1:
        raise ValueError(
            "grid_study: expected Link-p_nom selection to be one-dimensional, "
            f"but found dimensions {p_nom.dims}."
        )

    link_dim = p_nom.dims[0]

    capital_cost = xr.DataArray(
        n.links.loc[grid_links, "capital_cost"].to_numpy(),
        dims=[link_dim],
        coords={link_dim: p_nom.coords[link_dim]},
    )

    annual_investment = (p_nom * capital_cost).sum()

    n.model.add_constraints(
        annual_investment <= float(budget_bn) * 1e9,
        name="distribution_grid_investment_budget",
    )

    logger.info(
        "grid_study: distribution-grid annualised investment capped at %.3f bn EUR/yr.",
        float(budget_bn),
    )


def home_battery_min_duration(n, snapshots, snakemake):
    """
    Newly built home batteries must store at least ``hours`` x their charger power.

    The home-battery capacity floor (``battery_p_nom_min``) applies to the charger and
    discharger links only. Without this constraint the model can meet the floor with
    inverters and almost no storage behind them.
    """
    hours = float(snakemake.config.get("sector", {}).get("home_battery_min_hours", 0) or 0)
    if hours <= 0:
        return
    stores = n.stores.query("carrier == 'home battery' and e_nom_extendable")
    chargers = n.links.query("carrier == 'home battery charger' and p_nom_extendable")
    charger_at_bus = pd.Series(chargers.index, index=chargers.bus1)
    m = n.model
    count = 0
    for store, bus in stores.bus.items():
        if bus not in charger_at_bus.index:
            continue
        m.add_constraints(
            m["Store-e_nom"].loc[store] - hours * m["Link-p_nom"].loc[charger_at_bus[bus]] >= 0,
            name=f"home_battery_min_duration-{store}",
        )
        count += 1
    logger.info(f"Home battery minimum duration: {hours} h on {count} extendable home batteries")


def gas_capacity_floor(n, snapshots, snakemake):
    """
    Per-country minimum gas power capacity, in MW electric.

    Counts every link that burns gas and feeds the electricity bus (OCGT, CCGT,
    gas CHP with or without CC): fixed capacity of existing plants plus the
    extendable capacity built in this horizon, each times its efficiency.
    Where existing plants already meet the floor, no constraint is added; else
    the model must build new gas capacity to close the gap.

    Enabled with ``sector.gas_p_nom_min_enable``; values from
    ``sector.gas_p_nom_min_file`` (index country, carrier ``gas``; header rows
    year x min/max, like the battery floor file). Empty cells are skipped.
    """
    sector = snakemake.config.get("sector", {})
    if not sector.get("gas_p_nom_min_enable", False):
        return

    year = snakemake.wildcards["planning_horizons"]
    table = pd.read_csv(sector["gas_p_nom_min_file"], index_col=[0, 1], header=[0, 1])
    year_key = next((k for k in (str(year), int(year)) if k in table.columns.get_level_values(0)), None)
    if year_key is None:
        logger.info(f"Gas capacity floor: no values for {year} in {sector['gas_p_nom_min_file']}")
        return
    floors = pd.to_numeric(table[year_key]["min"], errors="coerce").dropna()
    unknown = set(floors.index.get_level_values(1)) - {"gas"}
    if unknown:
        raise ValueError(f"Gas capacity floor: unknown carriers {sorted(unknown)}")

    links = n.links
    gas_to_power = links[
        links.bus0.map(n.buses.carrier).eq("gas")
        & links.bus1.map(n.buses.carrier).eq("AC")
    ]
    country = gas_to_power.bus1.map(n.buses.country)
    m = n.model
    for (ct, _), floor_mw in floors.items():
        in_ct = gas_to_power[country == ct]
        fixed = in_ct[~in_ct.p_nom_extendable]
        ext = in_ct[in_ct.p_nom_extendable]
        existing_mw = (fixed.p_nom * fixed.efficiency).sum()
        gap = floor_mw - existing_mw
        if gap <= 0:
            logger.info(
                f"Gas capacity floor {ct} {year}: existing {existing_mw / 1e3:.2f} GW "
                f">= floor {floor_mw / 1e3:.2f} GW, no constraint"
            )
            continue
        if ext.empty:
            logger.warning(
                f"Gas capacity floor {ct} {year}: {gap / 1e3:.2f} GW missing but no "
                "extendable gas plants in this country; floor not applied"
            )
            continue
        lhs = sum(eff * m["Link-p_nom"].loc[name] for name, eff in ext.efficiency.items())
        m.add_constraints(lhs >= gap, name=f"gas_capacity_floor-{ct}")
        logger.info(
            f"Gas capacity floor {ct} {year}: existing {existing_mw / 1e3:.2f} GW, "
            f"floor {floor_mw / 1e3:.2f} GW -> at least {gap / 1e3:.2f} GW new "
            f"({len(ext)} extendable links)"
        )


def electrolyser_capacity_floor(n, snapshots, snakemake):
    """
    Per-country minimum electrolyser capacity, in MW electric (input side).

    Counts every ``H2 Electrolysis`` link in the country: fixed capacity built in
    earlier horizons plus the extendable capacity of this horizon. Where existing
    capacity already meets the floor, no constraint is added.

    Enabled with ``sector.electrolyser_p_nom_min_enable``; values from
    ``sector.electrolyser_p_nom_min_file`` (index country, carrier
    ``H2 Electrolysis``; header rows year x min/max, like the battery floor
    file). Empty cells and countries outside the model are skipped.
    """
    sector = snakemake.config.get("sector", {})
    if not sector.get("electrolyser_p_nom_min_enable", False):
        return

    fn = sector["electrolyser_p_nom_min_file"]
    year = snakemake.wildcards["planning_horizons"]
    table = pd.read_csv(fn, index_col=[0, 1], header=[0, 1])
    year_key = next((k for k in (str(year), int(year)) if k in table.columns.get_level_values(0)), None)
    if year_key is None:
        logger.info(f"Electrolyser capacity floor: no values for {year} in {fn}")
        return
    floors = pd.to_numeric(table[year_key]["min"], errors="coerce").dropna()
    unknown = set(floors.index.get_level_values(1)) - {"H2 Electrolysis"}
    if unknown:
        raise ValueError(f"Electrolyser capacity floor: unknown carriers {sorted(unknown)}")

    ely = n.links[n.links.carrier == "H2 Electrolysis"]
    country = ely.bus0.map(n.buses.country)
    m = n.model
    for (ct, _), floor_mw in floors.items():
        in_ct = ely[country == ct]
        if in_ct.empty:
            continue
        fixed = in_ct[~in_ct.p_nom_extendable]
        ext = in_ct[in_ct.p_nom_extendable]
        existing_mw = fixed.p_nom.sum()
        gap = floor_mw - existing_mw
        if gap <= 0:
            logger.info(
                f"Electrolyser floor {ct} {year}: existing {existing_mw / 1e3:.2f} GW "
                f">= floor {floor_mw / 1e3:.2f} GW, no constraint"
            )
            continue
        if ext.empty:
            logger.warning(
                f"Electrolyser floor {ct} {year}: {gap / 1e3:.2f} GW missing but no "
                "extendable electrolysers in this country; floor not applied"
            )
            continue
        m.add_constraints(
            m["Link-p_nom"].loc[ext.index].sum() >= gap,
            name=f"electrolyser_capacity_floor-{ct}",
        )
        logger.info(
            f"Electrolyser floor {ct} {year}: existing {existing_mw / 1e3:.2f} GW, "
            f"floor {floor_mw / 1e3:.2f} GW -> at least {gap / 1e3:.2f} GW new "
            f"({len(ext)} extendable links)"
        )


def custom_extra_functionality(n, snapshots, snakemake):
    """
    Add custom extra functionality constraints.
    """

    # Restrict the capacity expansion of heat pump groups
    # as well as the annual generation from heat pumps
    restrict_heat_pumps(n, snapshots, snakemake)

    # Cap annualised distribution-grid investment (grid-study scenarios only;
    # no-op unless config["grid_study"]["distribution_grid_budget_bn_per_year"] is set)
    restrict_distribution_grid_investment(n, snapshots, snakemake)

    # Home batteries: store energy >= min hours x charger power
    home_battery_min_duration(n, snapshots, snakemake)

    # Per-country minimum gas power capacity (no-op unless
    # sector.gas_p_nom_min_enable is true)
    gas_capacity_floor(n, snapshots, snakemake)

    # Per-country minimum electrolyser capacity (no-op unless
    # sector.electrolyser_p_nom_min_enable is true)
    electrolyser_capacity_floor(n, snapshots, snakemake)
