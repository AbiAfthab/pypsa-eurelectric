"""Derive per-country RES correction factors (PROPOSAL, written to the scratchpad only).

factor = Eurostat CF(2019) / model CF(2019 weather)   [like-for-like weather year]
Guardrails:
  - apply only where |factor - 1| > THRESH
  - clip to [LO, HI]
  - skip if the 2019 statistic is unreliable: fleet grew > GROWTH_MAX within 2019
    (end-of-year capacity makes the mean-capacity CF unreliable), fleet < MIN_MW,
    or 2019 differs from the 2019-23 mean by more than STABLE (unusual year)
  - onwind only where the country had (almost) no offshore in 2019 (Eurostat
    does not split wind generation)
"""
import itertools
import json
from pathlib import Path

import pandas as pd

SP = Path(__file__).resolve().parent
E = SP / "eurostat"
THRESH, LO, HI, GROWTH_MAX, MIN_MW, STABLE = 0.10, 0.70, 1.50, 0.40, 300, 0.20
CUTOUT = "europe-2019-sarah3-era5"
MEMBER = {"DE", "IT", "ES", "GR", "FR", "DK"}


def jsonstat(fn):
    d = json.loads((E / fn).read_text())
    cats = [[k for k, _ in sorted(d["dimension"][i]["category"]["index"].items(), key=lambda kv: kv[1])] for i in d["id"]]
    rows = [dict(zip(d["id"], combo), value=d["value"][str(f)])
            for f, combo in enumerate(itertools.product(*cats)) if str(f) in d["value"]]
    return pd.DataFrame(rows)


T = {"RA300": "wind", "RA310": "onwind", "RA320": "offwind", "RA420": "solar"}
fix = lambda s: s.replace({"EL": "GR", "UK": "GB"})
cap = jsonstat("cap.json").assign(tech=lambda d: d.siec.map(T), geo=lambda d: fix(d.geo), year=lambda d: d.time.astype(int))
cap = cap.pivot_table(index=["geo", "tech"], columns="year", values="value", aggfunc="sum")
bm = pd.read_csv(SP / "benchmark_vs_model.csv")

rows = []
for _, r in bm[bm.tech.isin(["onwind", "solar"])].iterrows():
    ct, tech = r.country, r.tech
    src = "wind" if tech == "onwind" else "solar"
    c18 = cap[2018].get((ct, src), float("nan")); c19 = cap[2019].get((ct, src), float("nan"))
    growth = (c19 - c18) / c18 if c18 and c18 > 0 else float("nan")
    raw = r.hist_2019 / r.model if pd.notna(r.hist_2019) and r.model > 0 else float("nan")
    reason = ""
    if pd.isna(raw):
        reason = "no Eurostat 2019 value"
    elif tech == "onwind" and not bool(r.get("hist_is_pure_onshore", False)):
        reason = "Eurostat wind not split on/offshore (offshore fleet)"
    elif c19 < MIN_MW:
        reason = f"fleet < {MIN_MW} MW"
    elif pd.notna(growth) and growth > GROWTH_MAX:
        reason = f"fleet grew {growth:.0%} in 2019 (statistic unreliable)"
    elif abs(r.hist_2019 / r.hist_19_23 - 1) > STABLE:
        reason = "2019 atypical vs 2019-23 mean"
    elif abs(raw - 1) <= THRESH:
        reason = f"within +/-{THRESH:.0%}"
    factor = min(max(raw, LO), HI) if reason == "" else 1.0
    if reason == "" and factor != raw:
        reason = f"capped (raw {raw:.2f})"
    rows.append(dict(country=ct, carrier=tech, factor=round(factor, 3), raw_ratio=round(raw, 3) if pd.notna(raw) else None,
                     model_cf=round(r.model, 3), eurostat_cf_2019=r.hist_2019, eurostat_cf_19_23=r.hist_19_23,
                     corrected_cf=round(r.model * factor, 3), member_country=ct in MEMBER,
                     note=reason or "applied", calibration_cutout=CUTOUT))
df = pd.DataFrame(rows).sort_values(["carrier", "raw_ratio"])
df.to_csv(SP / "res_correction_factors_PROPOSAL.csv", index=False)
pd.set_option("display.width", 250, "display.max_rows", 200)
print(df.drop(columns=["calibration_cutout"]).to_string(index=False))
print("\napplied:", (df.factor != 1).sum(), "of", len(df))
