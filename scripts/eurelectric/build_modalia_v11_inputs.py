# SPDX-FileCopyrightText: Contributors to PyPSA-Eurelectric
#
# SPDX-License-Identifier: MIT
"""
Build the MODALIA v11 rerun inputs from the v10 reference files.

Applies the cell-level changes listed in ``data/modalia_v11_overrides.csv`` to

- ``data/agg_p_nom_validated_cap_MODALIA_10.csv`` -> ``..._MODALIA_11.csv`` (RES min/max)
- ``data/battery_p_nom_min_09.csv`` -> ``data/battery_p_nom_min_11.csv`` (battery floors)
- ``data/gas_p_nom_min_template.csv`` (header only) -> ``data/gas_p_nom_min_11.csv``
  (per-country gas power floors, MW electric)

Safety rules:
- the source files are never modified;
- every override states the value it expects to replace (``old_value``); if the
  source holds anything else, the script stops without writing anything;
- untouched cells are copied verbatim (no float reformatting, same line endings);
- the outputs are re-read the way the model reads them
  (``solve_network.add_CCL_constraints`` / ``prepare_sector_network.
  load_battery_p_nom_min_table``) and checked (unique index, min <= max,
  no negative values, floors not decreasing over time);
- a change report is written to ``feedback/modalia_v11_changes.md``.

Usage (from the repository root)::

    python scripts/eurelectric/build_modalia_v11_inputs.py
"""

from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OVERRIDES = ROOT / "data/modalia_v11_overrides.csv"
FILES = {
    "res": (
        ROOT / "data/agg_p_nom_validated_cap_MODALIA_10.csv",
        ROOT / "data/agg_p_nom_validated_cap_MODALIA_11.csv",
    ),
    "battery": (
        ROOT / "data/battery_p_nom_min_09.csv",
        ROOT / "data/battery_p_nom_min_11.csv",
    ),
    "gas": (
        ROOT / "data/gas_p_nom_min_template.csv",
        ROOT / "data/gas_p_nom_min_11.csv",
    ),
}
REPORT = ROOT / "feedback/modalia_v11_changes.md"
BATTERY_CARRIERS = {"battery", "home battery"}


def read_rows(path: Path) -> tuple[list[list[str]], str]:
    raw = path.read_bytes().decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in raw else "\n"
    rows = list(csv.reader(io.StringIO(raw)))
    return rows, newline


def write_rows(path: Path, rows: list[list[str]], newline: str) -> None:
    buf = io.StringIO()
    csv.writer(buf, lineterminator=newline).writerows(rows)
    path.write_text(buf.getvalue(), encoding="utf-8", newline="")


def n_header_rows(rows: list[list[str]]) -> int:
    # RES file: year row, min/max row, "country,carrier" row.
    # Battery file: year row, "country,carrier,min,max,..." row.
    return 3 if len(rows) > 2 and rows[2][:2] == ["country", "carrier"] else 2


def column_index(rows: list[list[str]], year: str, bound: str) -> int:
    for j, (y, b) in enumerate(zip(rows[0], rows[1])):
        if y.strip() == year and b.strip() == bound:
            return j
    raise KeyError(f"No column for year={year} bound={bound}")


def same(a: str, b: str) -> bool:
    a, b = a.strip(), b.strip()
    if a == "" or b == "":
        return a == b
    return abs(float(a) - float(b)) < 1e-6


def apply_overrides(kind: str, rows: list[list[str]], ov: pd.DataFrame) -> list[dict]:
    start = n_header_rows(rows)
    width = len(rows[0])
    created = set()
    log = []
    for o in ov.itertuples(index=False):
        year, bound = str(o.year), o.bound
        j = column_index(rows, year, bound)
        old = "" if pd.isna(o.old_value) else str(o.old_value)
        new = str(o.new_value)
        matches = [
            i
            for i in range(start, len(rows))
            if rows[i][:2] == [o.country, o.carrier]
        ]
        if len(matches) > 1:
            raise ValueError(f"{kind}: duplicate rows for {o.country}/{o.carrier}")
        if not matches:
            if old != "":
                raise ValueError(
                    f"{kind}: {o.country}/{o.carrier} not found but old_value={old}"
                )
            rows.append([o.country, o.carrier] + [""] * (width - 2))
            i = len(rows) - 1
            created.add(i)
        else:
            i = matches[0]
        action = "new row" if i in created else "changed"
        current = rows[i][j] if j < len(rows[i]) else ""
        if not same(current, old):
            raise ValueError(
                f"{kind}: {o.country}/{o.carrier} {year} {bound} holds "
                f"{current!r}, override expects {old!r}. Nothing written."
            )
        rows[i] += [""] * (width - len(rows[i]))
        rows[i][j] = new
        log.append(
            dict(
                file=kind,
                country=o.country,
                carrier=o.carrier,
                year=year,
                bound=bound,
                old=old or "–",
                new=new,
                action=action,
                source=o.source,
                rationale=o.rationale,
            )
        )
    return log


def check_res(path: Path) -> None:
    # Same read as solve_network.add_CCL_constraints.
    df = pd.read_csv(path, index_col=[0, 1], header=[0, 1])
    assert df.index.is_unique, f"Duplicate (country, carrier) rows in {path.name}"
    for year in df.columns.get_level_values(0).unique():
        block = df[year].apply(pd.to_numeric, errors="coerce")
        assert (block.fillna(0) >= 0).all().all(), f"Negative value in {year}"
        both = block.dropna()
        bad = both[both["min"] > both["max"] + 1e-6]
        assert bad.empty, f"min > max in {year}:\n{bad}"


def check_battery(path: Path) -> None:
    # Same read as prepare_sector_network.load_battery_p_nom_min_table.
    df = pd.read_csv(path, index_col=[0, 1], header=[0, 1])
    assert df.index.is_unique, f"Duplicate (country, carrier) rows in {path.name}"
    carriers = set(df.index.get_level_values(1))
    assert carriers <= BATTERY_CARRIERS, f"Unknown carriers {carriers - BATTERY_CARRIERS}"
    mins = df.xs("min", axis=1, level=1).apply(pd.to_numeric, errors="coerce")
    assert (mins.fillna(0) >= 0).all().all(), "Negative battery floor"
    filled = mins.ffill(axis=1).fillna(0)
    decreasing = (filled.diff(axis=1).iloc[:, 1:] < -1e-6).any(axis=1)
    assert not decreasing.any(), f"Floors decrease over time:\n{mins[decreasing]}"


def check_gas(path: Path) -> None:
    # Same read as custom_extra_functionality.gas_capacity_floor.
    df = pd.read_csv(path, index_col=[0, 1], header=[0, 1])
    assert df.index.is_unique, f"Duplicate (country, carrier) rows in {path.name}"
    carriers = set(df.index.get_level_values(1))
    assert carriers <= {"gas"}, f"Unknown carriers {carriers - {'gas'}}"
    mins = df.xs("min", axis=1, level=1).apply(pd.to_numeric, errors="coerce")
    assert (mins.fillna(0) >= 0).all().all(), "Negative gas floor"


def write_report(log: list[dict]) -> None:
    lines = [
        "# MODALIA v11 input changes",
        "",
        "Generated by `scripts/eurelectric/build_modalia_v11_inputs.py` from "
        "`data/modalia_v11_overrides.csv`. Do not edit by hand.",
        "",
        "| File | Country | Carrier | Year | Bound | v10 (MW) | v11 (MW) | Action | Source | Rationale |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in log:
        lines.append(
            "| {file} | {country} | {carrier} | {year} | {bound} | {old} | {new} | "
            "{action} | {source} | {rationale} |".format(**r)
        )
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    ov = pd.read_csv(OVERRIDES, dtype={"old_value": str, "new_value": str, "year": str})
    assert set(ov.file) <= set(FILES), f"Unknown file kinds: {set(ov.file) - set(FILES)}"
    dup = ov.duplicated(["file", "country", "carrier", "year", "bound"])
    assert not dup.any(), f"Duplicate overrides:\n{ov[dup]}"

    outputs, log = {}, []
    for kind, (src, dst) in FILES.items():
        rows, newline = read_rows(src)
        log += apply_overrides(kind, rows, ov[ov.file == kind])
        outputs[kind] = (dst, rows, newline)

    # Only write once every override applied cleanly.
    for kind, (dst, rows, newline) in outputs.items():
        write_rows(dst, rows, newline)
    check_res(outputs["res"][0])
    check_battery(outputs["battery"][0])
    check_gas(outputs["gas"][0])
    write_report(log)

    for r in log:
        print(
            f"{r['file']:8s} {r['country']} {r['carrier']:12s} {r['year']} "
            f"{r['bound']}: {r['old']} -> {r['new']} ({r['action']})"
        )
    print(f"\n{len(log)} changes applied; checks passed. Report: {REPORT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
