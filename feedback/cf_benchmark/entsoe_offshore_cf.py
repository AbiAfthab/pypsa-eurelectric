"""Observed offshore-wind capacity factors from the ENTSO-E Transparency Platform.

Pulls actual generation per production type (A75, psrType B18 = Wind Offshore) and
installed capacity per production type (A68) per country and year, and writes
annual capacity factors.

CF = mean generation over available timestamps / mean installed capacity, where
mean capacity is the average of the start-of-year value and the next year's value.
Coverage (share of the year with data) is reported so gappy years can be excluded.

Usage (token from the environment, never on the command line):
    ENTSOE_API_TOKEN=... python feedback/cf_benchmark/entsoe_offshore_cf.py --out data/entsoe_offshore_2019_2023
"""
import argparse
import functools
import logging
import os
import time
from pathlib import Path

import pandas as pd
from entsoe import EntsoePandasClient
from entsoe.exceptions import NoMatchingDataError

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("entsoe_offshore_cf")

# Countries with offshore wind in 2019. DK queried as the two bidding zones.
AREAS = {"DE": ["DE"], "GB": ["GB"], "DK": ["DK_1", "DK_2"], "NL": ["NL"], "BE": ["BE"],
         "SE": ["SE"], "FI": ["FI"], "IE": ["IE"]}
TZ = "Europe/Brussels"


def series(x):
    if isinstance(x, pd.DataFrame):
        cols = [c for c in x.columns if "Consumption" not in str(c)]
        x = x[cols].sum(axis=1, min_count=1)
    return x.astype(float)


def generation(client, area, year):
    s, e = pd.Timestamp(f"{year}-01-01", tz=TZ), pd.Timestamp(f"{year + 1}-01-01", tz=TZ)
    try:
        g = series(retry(client.query_generation, area, start=s, end=e, psr_type="B18")).dropna()
    except (NoMatchingDataError, RuntimeError):
        return None, 0.0
    if g.empty:
        return None, 0.0
    step = g.index.to_series().diff().median()
    coverage = len(g) * step / (e - s)
    return g.mean(), float(coverage)


def retry(fn, *args, tries=4, **kw):
    for i in range(tries):
        try:
            return fn(*args, **kw)
        except NoMatchingDataError:
            raise
        except Exception as ex:  # transient server errors (e.g. 599); never log the URL (it holds the token)
            log.warning("retry %d after %s", i + 1, type(ex).__name__)
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"{fn.__name__} failed after {tries} tries")


@functools.lru_cache(maxsize=None)
def capacity(client, area, year):
    s, e = pd.Timestamp(f"{year}-01-01", tz=TZ), pd.Timestamp(f"{year}-12-31", tz=TZ)
    try:
        c = retry(client.query_installed_generation_capacity, area, start=s, end=e, psr_type="B18")
    except (NoMatchingDataError, RuntimeError):
        return None
    c = series(c).dropna()
    return float(c.iloc[0]) if len(c) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/entsoe_offshore_2019_2023")
    ap.add_argument("--years", default="2019-2023")
    a = ap.parse_args()
    y0, y1 = map(int, a.years.split("-"))
    client = EntsoePandasClient(api_key=os.environ["ENTSOE_API_TOKEN"])
    rows = []
    for ctry, areas in AREAS.items():
        for year in range(y0, y1 + 1):
            gen, cov, cap0, cap1 = 0.0, [], 0.0, 0.0
            ok = True
            for area in areas:
                g, c = generation(client, area, year)
                k0, k1 = capacity(client, area, year), capacity(client, area, year + 1)
                if g is None or k0 is None:
                    ok = False
                    break
                gen += g
                cov.append(c)
                cap0 += k0
                cap1 += k1 if k1 is not None else k0
            if not ok:
                log.info("%s %s: no data", ctry, year)
                continue
            cap_mean = (cap0 + cap1) / 2
            rows.append(dict(country=ctry, year=year, gen_mean_mw=round(gen, 1), cap_start_mw=cap0,
                             cap_end_mw=cap1, cap_mean_mw=cap_mean, coverage=round(min(cov), 3),
                             cf=round(gen / cap_mean, 4) if cap_mean > 0 else None,
                             twh=round(gen * 8.76e-3 * min(cov), 2)))
            log.info("%s %s: CF %.3f (cap %.0f MW, coverage %.0f%%)", ctry, year,
                     rows[-1]["cf"] or float("nan"), cap_mean, 100 * min(cov))
    df = pd.DataFrame(rows)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "offshore_cf_entsoe.csv", index=False)
    print(df.to_string(index=False))


if __name__ == "__main__":
    main()
