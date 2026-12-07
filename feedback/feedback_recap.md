# MODALIA feedback – recap of comments and possible implementations

Sources: AELEC (ES), BDEW (DE), EDF (FR), IT-Claudia (IT, vs Terna/Snam DDS 2026), PPC (GR, multi-country vs ERAA 2026 post-CfE).
Item-level detail: `feedback_tracker.md` · Plan: `rerun_strategy.md`.

**Reference runs (shared results):** `results/2026-05-24/Flex_2030_cap10_H2push_gas35` and `NoFlex_2030_cap10_H2push_gas35` (myopic 2030 → 2040). Key inputs: RES limits `data/agg_p_nom_validated_cap_MODALIA_10.csv`, battery floors `data/battery_p_nom_min_09.csv`, existing gas lifetime 35 y, DEA electrolyser costs, H2 import limit 240 TWh.

Effort: **S** = config/data change or analysis on existing results (≤1 day) · **M** = new data set or small code change (days) · **L** = new code/workflow (≥1 week)

---

## 1. RES capacities above national plans / ERAA

**What members said**
- DE PV 243 GW in 2030 > EEG/ERAA 215 GW (PPC). DE onwind 168 GW in 2040 too fast (PPC).
- PV too high: AT (21/28 GW), PL (46 GW 2040), GR (26 GW 2040), RO (21 GW 2040), SI (5.8 GW 2030) (PPC).
- Onwind too fast: PL 19 GW 2030 (PPC). **SK 28 GW in 2040 = artefact** (PPC).
- Offshore too early/high: PL 17 GW 2040, GR 0.6 GW 2030 / 5.8 GW 2040, RO 4.3 GW 2040; IT 12 GW 2040 mostly floating while ERAA has no floating before 2035 (PPC).
- CZ PV stagnating 2030→2040 (PPC).
- Positive: IT onshore/offshore/PV now close to DDS (IT-Claudia).

**Why it happens**
The deck runs (`Flex/NoFlex_2030_cap10_H2push_gas35`) use `data/agg_p_nom_validated_cap_MODALIA_10.csv`, which **has min and max values**. The capacities PPC flagged sit **at the file's maximum** (or are forced by its minimum):

| Country · carrier | Year | Result quoted | MODALIA_10 min / max | ERAA 2026 post-CfE |
|---|---|---|---|---|
| AT PV | 2030 / 2040 | 21 / 28 GW | 18.7–21.0 / 23.4–28.0 | 18.7 (2030) |
| PL PV | 2040 | 46 GW | 37.6–46.3 | 38.3 (2035) |
| PL onwind | 2030 | 19 GW | 16.5–19.0 | 16.5 |
| PL offwind | 2040 | 17 GW | 11.9–18.0 | 12.4 (2035) |
| GR PV | 2040 | 26 GW | 24.8–26.2 | 18.5–22.8 (2035) |
| GR offwind | 2030 / 2040 | 0.6 / 5.8 GW | **min 0.55** / 3.7–6.0 | 1.2 (2035, TP) |
| RO PV | 2040 | 21 GW | 16.0–21.4 | 14.8 (2035) |
| SI PV | 2030 | 5.8 GW | 2.75–5.83 | 2.75 |
| DE onwind | 2040 | 168 GW | 160–168 | 130–143.5 (2035) |
| IT offwind | 2040 | 12 GW | **min 12.1**–13.6 | 5.1–7.1 (2035) |
| CZ PV | 2030→2040 | stagnates | 10.0–11.0 → 11.7–12.3 | – |
| DE PV | 2030 | 215–243 GW | 215–299 | 215 |
| **SK onwind** | 2040 | **28 GW** | **no row → unconstrained** | 0.75–2.4 (2035) |

So the problem is **(i) the min/max values in MODALIA_10 are above ERAA 2026 in several countries** (the max is binding, i.e. the model wants more RES there), **(ii) some minimums force early/large builds** (IT and GR offshore), and **(iii) coverage gaps**: several countries have no row for some carriers (e.g. SK, SI, CH, LU onwind; AT, CZ, HU, HR, RO, PT offwind), so those are unconstrained – hence SK.

*Note: values were compared against the figures quoted by members. To do: confirm directly from the solved networks.*

**Possible implementations**
| Option | Description | Effort | Pros / cons |
|---|---|---|---|
| **1a** | **Update MODALIA_10 → new version with min/max from ERAA 2026 post-CfE (NECP-Based) for 2030 and 2035; 2040 extrapolated from 2035 with a tolerance** | M | Answers almost all PPC items; one consistent EU source; documents why values changed |
| **1b** | **Fill the coverage gaps: add a row for every country × carrier with meaningful potential (at least a max)** | S | Removes SK-type artefacts |
| 1c | Add a build-rate sanity check (GW/yr vs historical max per country) as a post-check, or as a 2040 max | S–M | Catches remaining aggressive 2040 values (DE onwind) |
| **1d** | **Remove the forced offshore minimums where no project exists (IT floating, GR 2030); restrict `offwind-float` before 2035** | S | Fixes PPC-IT-1, GR-3 |
| 1e | Keep the binding max as a finding: report which caps bind (shadow price) → shows where the model would build more RES | S | Useful narrative: "economic potential > plans" |

→ **Recommendation:** 1a + 1b + 1d, with 1c as a check and 1e for reporting.

---

## 2. Capacity factors / full-load hours

**What members said**
- Offshore too high: DE > 5,000 h, CF ~58% vs 31–33% historical (BDEW, PPC); PL ~58%, GR ~48% (PPC).
- Onshore too low: GR ~16%, RO ~12%, HU ~16% (vs 22–25%), BG ~11%, HR ~11% (PPC); IT ~1,200 h vs DDS 1,600–2,300 h (IT-Claudia).
- PV yield too high in DE: 234 TWh / 215 GW ≈ 1,090 h vs ≈ 780 h in 2025 (BDEW).
- IT offshore ~2,000–2,300 h vs DDS 2,250–3,050 h (IT-Claudia) – here we are *lower*.

**Why it happens (hypotheses to verify)**
- Single weather year (2019, ERA5/SARAH3) and a single global `correction_factor: 0.8855` for offshore; no explicit wake losses; DE/BE offshore potential scaled ×2.5–4.5 at the same CF → stacking at the best sites.
- Onshore: MODALIA_10 minimums (e.g. GR 8.5 GW, RO 7.3 GW 2030) may force capacity into poor clusters in SE Europe, and/or turbine/hub-height assumptions are unfavourable.
- PV: new-build yield (fixed + tracking) vs the fleet average – part of the gap is legitimate, part is not.

**Possible implementations**
| Option | Description | Effort | Pros / cons |
|---|---|---|---|
| **2a** | **Benchmark table: model CF vs historical (ENTSO-E/IRENA 2019–2024) per country × carrier** | S | Needed before any change; quantifies the issue |
| 2b | Offshore: lower the correction factor or add a wake-loss factor that grows with installed density | S–M | Direct fix of the 58% |
| 2c | Onshore: per-country correction-factor overrides (the mechanism already exists: `country_potential_overrides.correction_factor_scale`) | S | Quick; it's calibration, not physics |
| 2d | Onshore: review turbine type/hub height for low-wind regions | M | More defensible than 2c |
| 2e | Weather-year sensitivity (`wy2010` config exists) | M (compute) | Shows robustness; better suited to the 2027 study |

→ **Recommendation:** 2a first, then 2b + 2c (2d if time allows); validate in the backtest (§8).

---

## 3. Gas fleet

**What members said**
- DE gas only 20 GW in 2030 vs 33 GW today, expected to grow and convert to H2 (BDEW); ~22 GW ENTSO-E + ~13 GW small CHP – included? (PPC).
- DE gas 2040 is 10 GW higher in flex than in no-flex – why? (BDEW). Total DE capacity higher in flex – why? (BDEW).
- RO 0.4 GW in 2030 vs 2.3 GW today, ERAA 5.5 GW (PPC). HU 3.1 GW mostly post-2014, no decommissioning planned (PPC).
- IT: capacity 40→17 GW without more storage, while ERAA has 48.5 / 42.7 GW (PPC). Capacity rose vs the previous version – is there a RAI/ERAA minimum? (IT-Claudia).
- IT gas **generation** 2030 176–186 TWh (4,400–4,600 h) vs DDS 82 TWh; 2040 11 TWh vs DDS 53–86 TWh (IT-Claudia).

**Why it happens**
The deck runs already use `existing_lifetime: {CCGT: 35, OCGT: 35}` (the "gas35" variant), so existing gas without a closure date retires 35 years after commissioning. Pre-1995 units are gone by 2030, and pre-2005 units by 2040. No new CCGT/OCGT generators in the power part (`extendable_carriers`). New peaking capacity can still appear through the sector part (H2push pushes it to H2 turbines – to verify). Units commissioned after 2025 are filtered out (`powerplants_filter`), and small CHP may be missing from powerplantmatching. Brownfield gas is identical in flex and no-flex, so the DE +10 GW delta must come from new sector-side capacity (OCGT/CHP) or from reporting → to investigate.

**Possible implementations**
| Option | Description | Effort | Pros / cons |
|---|---|---|---|
| **3a** | **Diagnose: list gas units per country (DE/RO/HU/IT) with retirement year; trace the +10 GW flex delta in DE** | S | Required to explain BDEW-1/2 |
| 3b | Extend `existing_lifetime` beyond 35 y (e.g. 40–45 y), or use the actual decommissioning dates from ERAA/national data | S | Simple; HU (post-2014 units) should already survive with 35 y → check why it doesn't |
| **3c** | **Gas capacity floor per country = ERAA 2026 (2030/2035)** | M | Answers DE/RO/HU/IT + the adequacy question in one go |
| 3d | Allow extendable OCGT/H2-ready OCGT | S config, but changes the study philosophy | Model would build peakers economically; harder to compare with previous results |
| 3e | Add DE small CHP (~13 GW) if missing | M | Data work |

→ **Recommendation:** 3a, then 3b + 3c (+ 3e if confirmed missing). IT gas *generation* should be re-checked after §1/§4/§7 are fixed.

---

## 4. Storage (BESS and PHS)

**What members said**
- PHS flat at 50.4 GW 2030–2040; 43 GW today + 32 GW potential (Paris Pledge) (AELEC).
- BESS below existing/contracted: IT 7.8 GW vs NECP 11 GW / ERAA 16.5 GW (PPC, IT-Claudia); HU 0.27 GW vs ~1 GW already installed (PPC); BG 0.6 GW vs >5 GW existing (PPC); GR 2.2 vs 4.3 GW; RO 1.0 vs 2 GW (PPC).
- IT BESS 2040 down 25→13 GW vs the previous version – because of less PV? (IT-Claudia).
- Report energy capacity (GWh) to compare with the DDS (60 GWh 2030; 91–136 GWh 2040) (IT-Claudia).
- Small-scale batteries no longer reported (IT-Claudia).

**Why it happens**
The deck runs use `data/battery_p_nom_min_09.csv` (not the `_BG` variant with BG at 6.3 GW). BESS results equal its floors exactly → the model never builds above the floor, and the floors are outdated. The same numbers appear for `home battery` (possible double count). PHS is exogenous and not extendable.

**Possible implementations**
| Option | Description | Effort | Pros / cons |
|---|---|---|---|
| **4a** | **New BESS floor = max(installed today, CM/MACSE contracted, ERAA 2030/2035)** | M | Fixes all BESS comments |
| 4b | Fix the `home battery` vs `battery` floor (separate small-scale data, e.g. DDS 19 GWh IT) | S | Also restores small-scale reporting |
| 4c | Investigate why BESS is never built above the floor (cost assumptions, flex competition from EV/DSR/H2) | S | Important for the narrative: "the model doesn't need more" vs "assumption issue" |
| **4d** | **PHS: exogenous trajectory (existing + under construction + national plans)** | S–M | Answers AELEC |
| 4e | PHS extendable up to a potential (Paris Pledge 32 GW) | M | More "optimisation" but needs a cost/potential per country |
| **4f** | **Report storage in GW and GWh** | S | Post-processing only |

→ **Recommendation:** 4a + 4b + 4c + 4d + 4f.

---

## 5. Existing and committed assets

**What members said**
- Electrolysers: DE already 0.2 GW, >1 GW at FID/under construction; model has less for the whole EU in 2030 (BDEW).
- CZ: Dukovany 5–6 missing? (PPC).
- PL coal: 0.5 TWh in 2030 vs ~80 TWh recently; NECP keeps coal (PPC).
- FR: results globally correct; nuclear TWh slightly low (EDF).

**Possible implementations**
| Option | Description | Effort |
|---|---|---|
| **5a** | **Electrolyser floor = existing + FID (per country)** | S–M |
| **5b** | **Check/add committed nuclear (Dukovany 5–6 timing, others) via custom powerplants** | S |
| 5c | PL coal: keep the economic result but explain it (CO2 price) – or add an NECP floor as a sensitivity | S |
| 5d | FR nuclear: check CF/availability; likely improves once neighbouring RES is capped (§1) | S |

---

## 6. Demand and peak load (IT)

**What members said**
- 2030 demand more ambitious than DDS (338 TWh); segment allocation changed vs the previous version (IT-Claudia).
- Peak load dropped: 100→75 GW (2030), 160→120 GW (2040) (IT-Claudia).

**Possible implementations**
| Option | Description | Effort |
|---|---|---|
| **6a** | **Demand bridge per segment vs DDS and vs the previous version** | S |
| 6b | Calibrate IT 2030 demand to the latest national plan (could generalise to all countries via ERAA demand) | M |
| 6c | Explain peak-load drop (heat assumptions, DSR, EV smart charging) | S |

---

## 7. Cross-border trade (IT)

**What members said**
- IT net imports 20–30 TWh in 2030 (DDS 43); 124–127 TWh in 2040 (DDS 47–54) – why? (IT-Claudia). Gas decline without storage → import dependence may be unrealistic (PPC).

**Possible implementations**
| Option | Description | Effort |
|---|---|---|
| **7a** | **No direct fix – re-assess after §1 (neighbour RES caps), §3 (IT gas floor), §4 (IT BESS)** | – |
| 7b | Flow decomposition by border, and comparison with TYNDP NTCs; check the `lv_limit` 1.5 expansion | S |
| 7c | If still high: optional net-import limit per country (self-sufficiency constraint) | M |

---

## 8. Validation / backtest

**What members said**
- **Priority 1:** test against a historical year – dispatch, prices, flows, curtailment (AELEC). Backtesting also proposed as a 2027 topic (BDEW).

**Possible implementations**
| Option | Description | Effort |
|---|---|---|
| **8a** | **Dispatch-only backtest for 2024: existing fleet, historical demand/fuel/CO2 prices; compare to ENTSO-E** | L |
| 8b | Lighter version: generation-mix comparison only (extend `plot_generation_history.py`) | S–M |

→ Run 8a in parallel with the rerun; it also validates §2.

---

## 9. Flexibility results and their interpretation

**What members said**
- Total TWh almost identical in flex vs no-flex; flex should raise the VRE share and cut gas (AELEC).
- Industrial flexibility surprisingly low; ES SRAD contracted 1,775 MW for S2 2026 (AELEC).
- Analyse flexibility by timescale (daily/weekly/seasonal), ACER-style, incl. H2 and H2 storage (AELEC).
- Unexplained flex vs no-flex capacity differences in DE (BDEW-1/2, see §3).
- Slide 28 should say "PHS, batteries and EVs handle daily swings" (AELEC).

**Possible implementations**
| Option | Description | Effort |
|---|---|---|
| **9a** | **Flex-delta KPI table (VRE share, curtailment, gas TWh, CO2, system cost, peak, capacities)** | S |
| **9b** | **Industrial DSR benchmark vs contracted products (SRAD, capacity mechanisms); review `industry.dsr.flexibility_fraction`** | M |
| 9c | Timescale decomposition of flexibility needs and providers (residual-load filtering per timescale) | M |
| 9d | Slide wording fix | S |

---

## 10. Adequacy consistency

**What members said**
- How does the framework ensure consistency with RAI and ERAA adequacy assessments? (IT-Claudia).

**Possible implementations**
| Option | Description | Effort |
|---|---|---|
| **10a** | **Document the current approach (load shedding at 10,000 €/MWh, no explicit LOLE)** | S |
| 10b | Covered indirectly by the ERAA gas/BESS floors (3c, 4a) | – |
| 10c | Explicit capacity-reserve constraint (derated capacity ≥ peak × margin) | M |

---

## 11. Topic votes for the 2027 study

| Topic | Votes |
|---|---|
| 4. Heatwaves & climate stress | BDEW, EDF |
| 5. Resilience to fossil fuel price spikes | BDEW, IT-Claudia |
| 7. Industrial flexibility & electrification | EDF, IT-Claudia |
| 8. Grid expansion & RES integration (incl. co-location; 9 as a subset) | BDEW, EDF |
| 1. Backtesting & model validation | BDEW (+ AELEC priority) |
| Negative prices & low-price hours | IT-Claudia |

---

## Summary: what goes where

| Bucket | Items |
|---|---|
| **Input changes for the rerun (re-solve)** | 1a/1b/1d, 2b/2c, 3b/3c(/3e), 4a/4b/4d, 5a/5b, (6b), 9b |
| **Analysis on existing results (before the rerun)** | 1e (binding caps), 2a, 3a, 4c, 6a/6c, 7b, 9a |
| **Post-processing / reporting** | 4f, 9c, 9d, small-scale battery export, benchmark annex vs ERAA/NECP |
| **Separate workstream** | 8a backtest |
| **Explain only** | 5c (PL coal), 5d (FR nuclear), 10a (adequacy), IT capacity changes vs the previous version |
| **Deferred to the 2027 study** | 2e weather years, 10c adequacy constraint |
