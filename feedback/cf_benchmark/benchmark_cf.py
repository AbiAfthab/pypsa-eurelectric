"""Historical CF benchmark from Eurostat vs model (v11 2030) and turbine test variants.

CF_hist(y) = generation(y) / (mean(capacity end y-1, end y) * 8760).
The model runs on 2019 weather, so 2019 is the like-for-like year; 2019-2023
mean shows the typical value.
"""
import itertools
import json
import sys
from pathlib import Path

import pandas as pd

SP = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
E = SP / "eurostat"


def jsonstat(fn):
    d = json.loads((E / fn).read_text())
    ids, sizes = d["id"], d["size"]
    cats = [sorted(d["dimension"][i]["category"]["index"].items(), key=lambda kv: kv[1]) for i in ids]
    cats = [[k for k, _ in c] for c in cats]
    rows = []
    for flat, combo in enumerate(itertools.product(*cats)):
        v = d["value"].get(str(flat))
        if v is not None:
            rows.append(dict(zip(ids, combo), value=v))
    return pd.DataFrame(rows)


gen = jsonstat("gen.json")
cap = jsonstat("cap.json")
print("gen dims:", [c for c in gen.columns if gen[c].nunique() > 1])
print("cap dims:", [c for c in cap.columns if cap[c].nunique() > 1], cap.get("plants", pd.Series()).unique()[:5])
TECH = {"RA300": "wind", "RA310": "onwind", "RA320": "offwind", "RA420": "solar"}
g = gen.assign(tech=gen.siec.map(TECH), year=gen.time.astype(int)).pivot_table(index=["geo", "tech"], columns="year", values="value", aggfunc="sum")
c = cap.assign(tech=cap.siec.map(TECH), year=cap.time.astype(int)).pivot_table(index=["geo", "tech"], columns="year", values="value", aggfunc="sum")
years = [y for y in range(2019, 2024) if y in g.columns and y in c.columns and y - 1 in c.columns]
cf = pd.DataFrame({y: g[y] * 1e3 / (((c[y] + c[y - 1]) / 2) * 8760) for y in years})
cf = cf.where((c[years].reindex(cf.index) > 50))  # ignore tiny fleets (<50 MW)
cf["mean_19_23"] = cf[years].mean(axis=1)
cf.index = cf.index.set_levels(cf.index.levels[0].str.replace("EL", "GR").str.replace("UK", "GB"), level=0)
cf.round(3).to_csv(SP / "benchmark_cf_eurostat.csv")

# model and test variants
mod = pd.read_csv(SP / "cf_model_v11_2030.csv").rename(columns={"carrier": "tech"})
mod["tech"] = mod.tech.replace({"solar rooftop": "rooftop"})
tt = pd.read_csv(SP / "cf_turbine_test_country.csv")
short = {"Vestas_V112_3MW": "v112", "NREL_ReferenceTurbine_2020ATB_4MW": "4MW", "NREL_ReferenceTurbine_2020ATB_7MW": "7MW",
         "NREL_ReferenceTurbine_2020ATB_5.5MW": "5.5MW", "NREL_ReferenceTurbine_2020ATB_15MW_offshore": "15MW",
         "Vestas_V164_7MW_offshore": "V164"}
tt["t"] = tt.turbine.map(short)
pv = tt.pivot_table(index=["supcar", "country"], columns="t", values="cf")
pvt = tt.pivot_table(index=["supcar", "country"], columns="t", values="cf_top_class").add_suffix("_top")

capc = c.copy()
capc.index = capc.index.set_levels(capc.index.levels[0].str.replace("EL", "GR").str.replace("UK", "GB"), level=0)
off_mw = capc.xs("offwind", level="tech")[2019] if "offwind" in capc.index.get_level_values("tech") else pd.Series(dtype=float)
wind_mw = capc.xs("wind", level="tech")[2019]
out = []
for tech in ["onwind", "offwind", "solar"]:
    src = "wind" if tech == "onwind" else tech
    if src in cf.index.get_level_values("tech"):
        h = cf.xs(src, level="tech")[[2019, "mean_19_23"]].rename(columns={2019: "hist_2019", "mean_19_23": "hist_19_23"})
    else:
        h = pd.DataFrame(columns=["hist_2019", "hist_19_23"])
    m = mod[mod.tech == tech].set_index("country")[["cf_pot", "GW"]].rename(columns={"cf_pot": "model", "GW": "model_GW"})
    df = m.join(h, how="left")
    if tech == "onwind":
        share = (off_mw.reindex(df.index).fillna(0) / wind_mw.reindex(df.index)).fillna(0)
        df["offshore_share_2019"] = share
        df["hist_is_pure_onshore"] = share < 0.05
    if tech != "solar":
        df = df.join(pv.xs(tech, level="supcar").dropna(axis=1, how="all")).join(pvt.xs(tech, level="supcar").dropna(axis=1, how="all"))
    if tech == "solar":
        r = mod[mod.tech == "rooftop"].set_index("country").cf_pot.rename("model_rooftop")
        hs = mod[mod.tech == "solar-hsat"].set_index("country").cf_pot.rename("model_hsat")
        df = df.join(r).join(hs)
    df["ratio_model/hist2019"] = df.model / df.hist_2019
    df.insert(0, "tech", tech)
    out.append(df.reset_index(names="country"))
res = pd.concat(out)
res.round(3).to_csv(SP / "benchmark_vs_model.csv", index=False)
pd.set_option("display.width", 250, "display.max_rows", 200, "display.max_columns", 30)
for tech in ["onwind", "offwind", "solar"]:
    print(f"\n== {tech}")
    print(res[res.tech == tech].drop(columns="tech").set_index("country").round(3).sort_values("ratio_model/hist2019").to_string())
