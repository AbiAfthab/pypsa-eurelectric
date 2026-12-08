# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""
Existing capacities configuration.

See docs in https://pypsa-eur.readthedocs.io/en/latest/configuration.html#existing-capacities
"""

from pydantic import Field

from scripts.lib.validation.config._base import ConfigModel


class ExistingCapacitiesConfig(ConfigModel):
    """Configuration for `existing_capacities` settings."""

    grouping_years_power: list[int] = Field(
        default_factory=lambda: [
            1900,
            1950,
            1955,
            1960,
            1965,
            1970,
            1975,
            1980,
            1985,
            1990,
            1995,
            2000,
            2005,
            2010,
            2015,
            2020,
            2025,
            2030,
        ],
        description="Intervals to group existing capacities for power.",
    )
    grouping_years_heat: list[int] = Field(
        default_factory=lambda: [
            1980,
            1985,
            1990,
            1995,
            2000,
            2005,
            2010,
            2015,
            2019,
        ],
        description="Intervals to group existing capacities for heat.",
    )
    threshold_capacity: float = Field(
        10,
        description="Capacities (MW) of generators and links below threshold are removed during add_existing_capacities.",
    )
    existing_lifetime: dict[str, float] = Field(
        default_factory=dict,
        description="Lifetime (years) per carrier for existing plants without a decommissioning date, e.g. {CCGT: 35, OCGT: 35}. Empty: use the technology lifetime from costs.",
    )
    retrofit_date_carriers: list[str] = Field(
        default_factory=list,
        description="Carriers (e.g. [CCGT, OCGT]) whose missing decommissioning date is estimated from the later of commissioning and retrofit date (DateRetrofit) instead of the commissioning date. Empty: always use the commissioning date.",
    )
    default_heating_lifetime: int = Field(
        20,
        description="Default lifetime for heating technologies (years).",
    )
    conventional_carriers: list[str] = Field(
        default_factory=lambda: ["lignite", "coal", "oil", "uranium"],
        description="List of conventional power plants to include in the sectoral network.",
    )
