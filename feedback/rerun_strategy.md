# MODALIA rerun strategy (draft)

Based on the 54 feedback items in `feedback_tracker.md` (AELEC, BDEW, EDF, IT-Claudia, PPC).
Reference runs: `results/2026-05-24/{Flex,NoFlex}_2030_cap10_H2push_gas35` (configs `config/config.eurelectric.{flex,noflex}_2030_cap10_h2push_gas35.yaml`).
Status: **draft for internal discussion** – the decisions in §6 are still open.

## 1. Objective

Rerun the study **once**, with all input corrections batched. The rerun should:
1. Remove the clear artefacts (e.g. SK onshore 28 GW, offshore CF ~58%).
2. Align the starting point and near-term trajectory with the latest official references (ERAA 2026 post-CfE, NECPs, existing installed assets).
3. Make the flex results explainable (explicit flex vs no-flex deltas).
4. Show members that their comments were addressed (a response note per member).

Principle: **constrain what is known (existing and committed assets, near-term targets), let the model optimise what is uncertain (post-2035 build-out).**

## 2. Diagnosis – what drives most of the feedback

| # | Root cause | Evidence in code/data | Feedback explained | Confidence |
|---|---|---|---|---|
| R1 | **RES min/max values in `agg_p_nom_validated_cap_MODALIA_10.csv` are above ERAA 2026 in several countries; the max binds** | AT PV 21/28, PL PV 46, PL onwind 19, GR PV 26, RO PV 21, SI PV 5.8, DE onwind 168 GW = the file's max values | T1 (≈12 items) | Confirmed vs quoted values; verify in networks |
| R1b | **Coverage gaps in MODALIA_10** – no row for some country × carrier → unconstrained | SK, SI, CH, LU have no onwind row → SK onwind 28 GW | PPC-SK-1 | Confirmed |
| R2 | **Some minimums force builds** | IT offwind min 12.1 GW 2040; GR offwind min 0.55 GW 2030; high onwind mins in SE Europe | PPC-IT-1, GR-3, possibly T2 onshore CF | Confirmed (file) |
| R3 | **Battery floors outdated and binding everywhere** | `data/battery_p_nom_min_09.csv` = model result exactly (IT 7.79, HU 0.27, BG 0.56, GR 2.16, RO 1.0/1.5 GW); the same values are listed for `battery` and `home battery`; the deck used the non-BG variant | T4 BESS items, IT-5 | Confirmed |
| R4 | **Existing gas retires after 35 y; no new CCGT/OCGT generators in the power part** | `existing_lifetime: {CCGT: 35, OCGT: 35}` (gas35); `extendable_carriers` has no OCGT/CCGT; `powerplants_filter` drops units with DateIn ≥ 2026; new peakers only via sector (H2push) | T3 (DE, RO, HU, IT capacity) | Likely – check per country (HU post-2014 units should survive) |
| R5 | **Capacity factors not calibrated** | Single weather year 2019; offshore CF ~58% (DE/PL); onshore 11–16% in SE Europe | T2 (≈12 items) | Symptom confirmed, cause to investigate |
| R6 | **PHS frozen** | `add_electricity.py:860`, PHS not extendable | AELEC-2 | Confirmed |
| R7 | **Committed assets missing** | Electrolysers, Dukovany 5–6, recent BESS | BDEW-6, CZ-1, HU-3, BG-2 | Likely |
| R8 | **Reporting gaps** | No GWh for storage; small-scale batteries absent from the Excel; no flex-delta KPIs | IT-4/5, AELEC-1, BDEW-1/2 | Confirmed |

Several "results" issues (IT gas 2030 too high, IT net imports 2040 at 124 TWh, nuclear slightly low in FR) are **consequences** of R1–R5, not independent problems. Re-assess them after the rerun, before spending time on them.

## 3. Workstreams

### WS0 – Diagnostics before any change (no re-solve)
Cheap; prevents fixing the wrong thing.
- [ ] BDEW-1/2: decompose DE capacity flex vs no-flex by carrier; find where the +10 GW of gas in flex comes from (sector CHP? reporting mapping?).
- [ ] AELEC-1: flex vs no-flex deltas for VRE share, curtailment and gas TWh at EU and country level.
- [ ] R4: for DE, RO, HU and IT, list the gas units from powerplantmatching with DateIn/DateOut and the implied retirement year; check whether small CHP (<100 MW, DE ~13 GW) is in the database at all.
- [ ] R5: model CF vs historical (ENTSO-E / IRENA 2019–2024) per country and carrier → a table that quantifies T2.
- [ ] Resolve the DE PV number discrepancy (BDEW 215 GW vs PPC 243 GW → which scenario/year?).
- [ ] Check whether `home battery` floors are double-counting the utility `battery` floors (R3).
- [ ] IT: demand bridge 2030 vs DDS 338 TWh; explain the peak-load drop (100→75 GW).

### WS1 – Input data update ("ERAA 2026 alignment")
Single new data set, versioned (e.g. `data/agg_p_nom_validated_cap_MODALIA_11.csv`, derived from `..._MODALIA_10.csv`).
- [ ] **RES min/max:** revise the MODALIA_10 values against ERAA 2026 post-CfE NECP-Based (2030 and 2035): min = existing + committed, max = ERAA + tolerance. 2040 extrapolated from 2035. Keep a change log per row (old → new, source).
- [ ] **Coverage:** add rows (at least a max) for every country × carrier with potential (SK/SI/CH/LU onwind, offwind where missing).
- [ ] **Binding caps report:** list which maxima bind in the current results (shadow prices), to show where the economics push beyond plans.
- [ ] **Offshore:** no floating offshore before 2035 unless in national plans (PPC-IT-1); early offshore only where under construction (GR, RO).
- [ ] **BESS floors:** max(existing installed today, contracted capacity-market/MACSE volumes, ERAA 2030). Separate utility from small-scale. Report GWh.
- [ ] **Gas:** the current runs use 35 y. Consider 40–45 y or actual closure dates, and/or use ERAA 2030/2035 gas capacity as a floor; add DE small CHP if missing.
- [ ] **BESS floor file:** start from `battery_p_nom_min_BG.csv` / `_09.csv` and update every country (not only BG).
- [ ] **PHS:** exogenous trajectory per country (existing + projects under construction / in national plans) – optionally extendable up to the Paris Pledge potential.
- [ ] **Committed assets:** electrolysers (existing + FID), new nuclear (Dukovany 5–6 if within horizon; check others), BESS already in operation.
- [ ] **Coal (PL):** decide whether to apply an NECP floor or keep the result as economic (see §6).

### WS2 – Capacity-factor calibration
- [ ] Offshore: check wake losses / `correction_factor` in the offwind settings; target historical CF ~35–45% depending on site.
- [ ] Onshore: review per-country correction factors (SE Europe, IT) and the cause of low CF (built at poor sites because of floors? hub height/turbine model?).
- [ ] PV: check the DE yield (~1,090 h vs ~900–1,000 h expected for new plants; ~780 h for the 2025 fleet).
- [ ] Optional: test a second weather year (a `wy2010` config already exists) to show robustness.

### WS3 – Historical backtest (AELEC priority 1; BDEW topic 1)
Separate workstream, in parallel with WS1–WS2. It also validates WS2.
- [ ] Choose the year (2023 or 2024), existing fleet, historical demand, fuel and CO2 prices, dispatch-only.
- [ ] Compare generation by carrier, prices, cross-border flows and curtailment against ENTSO-E.
- [ ] Build on `plot_generation_history.py` / `benchmark_tyndp2030.py`.

### WS4 – Flexibility assumptions
- [ ] Industrial DSR: benchmark modelled GW per country against contracted flex products (ES SRAD 1,775 MW, other capacity mechanisms); review `industry.dsr.flexibility_fraction`.
- [ ] Check flex/no-flex scenario definitions remain consistent after WS1 (the same floors in both).

### WS5 – Post-processing and communication
- [ ] Storage in GW **and** GWh; small-scale batteries back in the Excel.
- [ ] Flex-delta KPI table (VRE share, curtailment, gas, CO2, cost, peak).
- [ ] Flex by timescale (daily/weekly/seasonal, ACER-style; incl. PHS, BESS, EV, H2 storage) – AELEC-6.
- [ ] Slide fixes (slide 28 wording).
- [ ] Benchmark annex: model vs ERAA/NECP/national plans per country (capacity and generation).
- [ ] Response note per member (AELEC, BDEW, EDF, IT, PPC): addressed / explained / not addressed + why.

## 4. Sequencing

| Phase | Content | Output | Gate |
|---|---|---|---|
| A. Diagnose | WS0 | Diagnostics note, CF benchmark table | Root causes confirmed |
| B. Build inputs | WS1 + WS2 (+ start WS3) | New data files + config `config/run_<date>/` | Input review by the team |
| C. Pilot run | 2030 only, flex + no-flex | Pilot results vs acceptance checks (§5) | All checks pass or exceptions explained |
| D. Full rerun | 2030 + 2040, all scenarios | Results Excel + deck | – |
| E. Report | WS5 (+ WS3 results) | Updated deck, benchmark annex, member response notes | Send to members |

The pilot (phase C) is the key cost saver: most of the issues show up in 2030, which solves much faster than the full myopic chain.

## 5. Acceptance checks for the rerun
- [ ] RES capacity per country 2030 within the ERAA 2026 range (or a documented exception).
- [ ] No country with a 2030→2040 build rate above its historical max × agreed factor (catches the SK-type artefacts).
- [ ] Capacity factors per country/carrier within the historical range ± tolerance (offshore ≤ ~50%, onshore ≥ ~18–20% where history says so).
- [ ] BESS ≥ installed today in every country; PHS ≥ today.
- [ ] Gas capacity 2030 not below ERAA unless explained.
- [ ] Flex vs no-flex: brownfield capacities identical; deltas in VRE share and curtailment reported.
- [ ] IT: gas TWh 2030 and net imports 2040 compared with DDS, with the remaining gap explained.

## 6. Decisions needed

| # | Decision | Options | Recommendation |
|---|---|---|---|
| D1 | Reference for RES limits | ERAA 2026 NECP-Based · ERAA TP · national plans | ERAA 2026 post-CfE NECP-Based for 2030/2035 (consistent EU-wide, what PPC benchmarks against) |
| D2 | How tight the revised MODALIA maxima are | Max = ERAA exactly · ERAA + x% · keep the current MODALIA_10 where it's within the range | ERAA + ~10% in 2030; for 2040 extrapolate from 2035 with a tolerance (the current maxima bind, so the tolerance directly sets the result) |
| D3 | Allow new gas build? | Brownfield only · ERAA gas as floor · extendable OCGT | ERAA gas floor (answers DE/RO/HU/IT and the adequacy question) |
| D4 | PL coal | Economic (≈0) · NECP floor | Keep economic but show it explicitly as a CO2-price result; optional sensitivity |
| D5 | Backtest year | 2023 · 2024 | 2024 (most recent full data; less crisis-distorted than 2022–23) |
| D6 | Weather years | 2019 only · + one sensitivity | 2019 central + `wy2010` sensitivity if time allows |
| D7 | Items we don't act on | e.g. RAI/ERAA adequacy constraint, FR nuclear | Explain in the response note; adequacy is covered by D3 |

## 7. Not addressed in this rerun (proposed)
- Formal adequacy (LOLE) constraint consistent with ERAA – documented, partly covered by D3.
- Full multi-weather-year analysis – candidate for the 2027 study (topic 4, heatwaves & climate stress).
- New topics requested for 2027 (backtesting, climate stress, price spikes, industrial flex, grid & RES integration) – see the vote table in the tracker.
