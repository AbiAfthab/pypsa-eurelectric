# SPDX-FileCopyrightText: Contributors to PyPSA-Eurelectric
#
# SPDX-License-Identifier: MIT

"""Config model for per-country calibration of renewable capacity factors."""

from typing import Literal

from pydantic import Field

from scripts.lib.validation.config._base import ConfigModel


class RenewableCalibrationConfig(ConfigModel):
    """Configuration for top level `renewable_calibration` settings.

    Scales the renewable availability profiles (`p_max_pu`) per country and
    carrier with factors calibrated against observed capacity factors for the
    same weather year. Applied once in `add_electricity`; rooftop PV and
    existing renewable capacities inherit the scaled profiles.
    """

    enable: bool = Field(
        False,
        description="Scale renewable availability profiles with per-country correction factors.",
    )
    file: str = Field(
        "data/res_correction_factors_europe-2019-sarah3-era5.csv",
        description="CSV with columns country, carrier, factor, calibration_cutout (others are documentation).",
    )
    calibration_cutout: str = Field(
        "europe-2019-sarah3-era5",
        description="Cutout (weather data) the factors were calibrated for. Must match the cutout of every calibrated technology.",
    )
    carriers: dict[str, list[str]] = Field(
        default_factory=lambda: {
            "onwind": ["onwind"],
            "solar": ["solar", "solar-hsat"],
            "offwind": ["offwind-ac", "offwind-dc", "offwind-float"],
        },
        description="Maps a carrier in the factor file to the network carriers it scales. `solar rooftop` inherits from `solar`.",
    )
    on_cutout_mismatch: Literal["error", "warn"] = Field(
        "error",
        description="What to do if a calibrated technology uses another cutout than `calibration_cutout`.",
    )
