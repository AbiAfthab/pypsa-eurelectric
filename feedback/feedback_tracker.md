# MODALIA results – feedback tracker (rerun preparation)

Legend
- **Type:** BUG (error/artefact) · ASSUMPTION (disputed input) · FEATURE (new analysis/scenario) · COMMS (wording/presentation) · QUESTION (explanation requested)
- **Rerun impact:** FULL (re-solve) · PARTIAL (some scenarios/years) · POST (post-processing/plots only) · NONE
- **Theme:** see the cross-cutting themes (T1–T10) at the bottom
- **Status:** open · agreed · rejected · done

Reference runs: `results/2026-05-24/{Flex,NoFlex}_2030_cap10_H2push_gas35` – RES limits `data/agg_p_nom_validated_cap_MODALIA_10.csv`, battery floors `data/battery_p_nom_min_09.csv`, existing gas lifetime 35 y.

Sources received so far

| Source | Who | Date | Scope |
|---|---|---|---|
| AELEC | L. Alberca (ES) | 16/11/2026 | EU-level slides + priorities |
| BDEW | C. Irrgang (DE) | 16/11/2026 | DE Excel results + topic votes |
| EDF | V. Lavier (FR) | 10/11/2026 | FR results + topic votes |
| IT-Claudia | Claudia (IT, organisation to confirm) | – | IT Excel results vs Terna/Snam DDS 2026 + topic votes |
| PPC | PPC Greece (via Abi) | – | Multi-country capacities vs ERAA 2026 post-CfE |

## Items

### AELEC
| ID | Slide | Theme | Feedback (summary) | Type | Impact | Codebase pointer | Initial assessment | Status |
|---|---|---|---|---|---|---|---|---|
| AELEC-1 | 30 | T9 | Total TWh nearly identical with and without flex; flex should absorb curtailed VRE → higher VRE share, less gas | QUESTION / COMMS | POST, maybe FULL | `flex_benefits_*.py`, `compare_runs_year.py` | Similar total TWh is expected. Show the VRE share, curtailment and gas deltas explicitly; if they're ~0, investigate. | open |
| AELEC-2 | 30 | T4 | PHS flat at 50.4 GW 2030 and 2040; 43 GW today + 32 GW potential (Paris Pledge) | ASSUMPTION | FULL | `scripts/add_electricity.py:860` (fixed `p_nom`, not extendable) | Confirmed frozen. Options: exogenous trajectory, or extendable with a potential cap. Check the scope of 50.4 vs 43 GW. | open |
| AELEC-3 | 28 | – | Wording: "PHS, batteries and EVs handle daily swings" | COMMS | NONE | `build_results_deck.py` | Text fix. | open |
| AELEC-4 | 39 | T9 | Industrial flex too low; ES contracted 1,775 MW flexible capacity through SRAD for S2 2026 | ASSUMPTION | FULL | `config.eurelectric.default.yaml:387-520` (`industry.dsr`) | Benchmark GW per country against SRAD and similar products (scope differs). | open |
| AELEC-5 | – | T8 | **Priority 1:** test against a historical year (dispatch, prices, flows, curtailment) | FEATURE | SEPARATE RUN | `plot_generation_history.py`, `benchmark_tyndp2030.py` (partial) | Dedicated backcast run (2023/2024). | open |
| AELEC-6 | – | T9 | Flex by timescale (daily/weekly/seasonal), ACER-style, incl. H2 storage | FEATURE | POST | `analyse_flex_red_flags.py`, `fill_flexibility_results_xlsx.py` | Post-processing on existing results. | open |

### BDEW (DE)
| ID | Theme | Feedback (summary) | Type | Impact | Codebase pointer | Initial assessment | Status |
|---|---|---|---|---|---|---|---|
| BDEW-1 | T9 | Why is total installed generation capacity in DE higher in flex than in no-flex? | QUESTION | POST | `compare_runs_year.py` | Needs a decomposition by carrier. Counter-intuitive, so check before the rerun. | open |
| BDEW-2 | T3/T9 | Why is DE gas capacity in 2040 10 GW higher in flex than in no-flex? | QUESTION / BUG? | POST | config `electricity.extendable_carriers` (no new OCGT/CCGT); gas can enter via `sector.chp` | Brownfield gas should be identical across scenarios, so the delta must come from sector gas CHP or a reporting mapping. Investigate. | open |
| BDEW-3 | T3 | Only 20 GW gas in DE 2030; 33 GW today, expected to grow then convert to H2 | ASSUMPTION | FULL | `extendable_carriers` (no new CCGT/OCGT generators), `existing_lifetime` CCGT/OCGT 35 y | Same as PPC-DE-4 (22 GW ENTSO-E + 13 GW small CHP). Likely missing small CHP and/or retirements by lifetime. | open |
| BDEW-4 | T2 | Offshore wind FLH > 5,000 h unrealistic vs history | ASSUMPTION | FULL | cutout `europe-2019-sarah3-era5`, offwind profile settings | Same as PPC (CF ~58% in DE/PL). Systemic: check wake losses / correction factor. | open |
| BDEW-5 | T2/T1 | PV: 234 TWh from 215 GW (~1,090 h) vs 2025: 92 TWh from 118 GW (~780 h) | ASSUMPTION | FULL | solar profile / `correction_factor` | PV yield too high for DE. Also note PPC cites 243 GW in 2030 → check which scenario/year each person read. | open |
| BDEW-6 | T5 | Electrolysers: DE already has 0.2 GW installed, >1 GW at FID/under construction; model has less for the whole EU in 2030 | ASSUMPTION | FULL | H2 electrolysis min capacity (none set?) | Add an existing/committed electrolyser floor. | open |

### EDF (FR)
| ID | Theme | Feedback (summary) | Type | Impact | Codebase pointer | Initial assessment | Status |
|---|---|---|---|---|---|---|---|
| EDF-1 | T5 | FR numbers globally correct; nuclear TWh slightly low (assumed driven by neighbouring RES) | QUESTION | POST | – | Low priority. Check nuclear CF / must-run and RES overbuild in neighbours (T1). | open |

### IT – Claudia (vs Terna/Snam DDS 2026)
| ID | Theme | Feedback (summary) | Type | Impact | Codebase pointer | Initial assessment | Status |
|---|---|---|---|---|---|---|---|
| IT-1 | T3/T10 | Gas generation 2030 176–186 TWh (EOH 4,400–4,600 h) vs DDS 82 TWh; 2040 11 TWh vs DDS 53–86. What are the drivers? Consistency with RAI/ERAA adequacy? | QUESTION / ASSUMPTION | FULL | gas capacity floors, CO2 constraint, interconnector flows | Key driver story needed. Linked to IT-3 trade and to PPC-IT-2. | open |
| IT-2 | T3 | Gas capacity rose vs previous version (22→40 GW 2030; 4→17 GW 2040). Is there a minimum based on RAI/ERAA? | QUESTION | NONE | `agg_p_nom_limits` file | Explain the methodology change (brownfield fleet / min floors). | open |
| IT-3 | T7 | Net imports 2030 20–30 TWh (DDS 43); 2040 124–127 TWh (DDS 47–54) | QUESTION / ASSUMPTION | FULL | grid expansion (`lv_limit` 1.5), neighbour RES | 2040 import level is a red flag. Linked to T1 (neighbour overbuild) and IT gas decline. | open |
| IT-4 | T4 | Utility BESS 2040 dropped 25→13 GW; low vs 8.3 GW existing, CM/MACSE 2027–28, DDS 60 GWh (2030) / 91–136 GWh (2040). Report GWh | ASSUMPTION / COMMS | FULL + POST | `data/battery_p_nom_min_09.csv` (floor = result) | Add GWh to outputs; raise BESS floors to MACSE/CM contracted volumes. | open |
| IT-5 | T4 | Small-scale batteries no longer reported (DDS 19 GWh 2030; 25–33 GWh 2040) | QUESTION / COMMS | POST | results Excel export | Check if home batteries were dropped from the model or just from the export. | open |
| IT-6 | T2 | Onshore EOH ~1,200 h vs DDS 1,600–2,300 h; offshore ~2,000–2,300 h vs DDS 2,250–3,050 h | ASSUMPTION | FULL | onwind/offwind profiles | Southern-European onshore CF looks systematically low (see PPC). | open |
| IT-7 | T1/T2 | PV capacity/yield now close to DDS (80 GW 2030, 121 GW 2040; ~1,400 h) | – (positive) | NONE | – | No action. | open |
| IT-8 | T6 | Demand 2030 optimistic vs DDS 338 TWh; segment allocation changed vs previous version | QUESTION / ASSUMPTION | FULL | demand scaling / sector settings | Provide the demand bridge; consider calibrating to the latest national plans. | open |
| IT-9 | T6 | Peak load dropped vs previous version (100→75 GW 2030; 160→120 GW 2040) | QUESTION | POST | – | Explain (flex/DSR, heat assumptions?). | open |
| IT-10 | T1 | Onshore/offshore/PV capacities broadly consistent with DDS | – (positive) | NONE | – | No action. | open |

### PPC (multi-country, vs ERAA 2026 post-CfE)
| ID | Country | Theme | Feedback (summary) | Type | Impact | Initial assessment | Status |
|---|---|---|---|---|---|---|---|
| PPC-DE-1 | DE | T1 | PV 243 GW 2030 > EEG 215 GW (ERAA: 175 GW 2028, 215 GW 2030) | ASSUMPTION | FULL | MODALIA_10 range 215–299 GW: the min = EEG, the max is far above. Tighten the max; check which value the deck shows (BDEW quotes 215 GW). | open |
| PPC-DE-2 | DE | T1 | Onwind 94 GW 2030 ok; 168 GW 2040 very fast (ERAA 107 GW 2030, 130–143.5 GW 2035) | ASSUMPTION | FULL | Cap the 2040 build rate. | open |
| PPC-DE-3 | DE | T2 | Offshore CF ~58% vs 31–33% historical | ASSUMPTION | FULL | = BDEW-4. | open |
| PPC-DE-4 | DE | T3 | Gas: ~22 GW ENTSO-E + ~13 GW small CHP; are they included? | QUESTION | FULL | = BDEW-3. | open |
| PPC-AT-1 | AT | T1 | PV 21 GW 2030 / 28 GW 2040 optimistic (ERAA 18.7 GW 2030; 21–28 GW 2035) | ASSUMPTION | FULL | Probably a NECP floor; align with ERAA. | open |
| PPC-PL-1 | PL | T1 | PV 46 GW 2040 high (ERAA 32.3 GW 2030, 38.3 GW 2035) | ASSUMPTION | FULL | | open |
| PPC-PL-2 | PL | T1 | Onwind 19 GW 2030 too fast (ERAA 16.5 GW) | ASSUMPTION | FULL | | open |
| PPC-PL-3 | PL | T1/T2 | Offshore 17 GW 2040 optimistic (ERAA 12.4 GW 2035); CF ~58% | ASSUMPTION | FULL | | open |
| PPC-PL-4 | PL | T5 | Coal 0.5 TWh 2030 vs ~80 TWh recent; NECP keeps coal | ASSUMPTION | FULL | Check the coal fleet/retirements and the CO2 price; consider a must-run or NECP floor. | open |
| PPC-IT-1 | IT | T1 | Offshore 12 GW 2040 mostly floating; ERAA has none floating to 2035 (2.1 GW 2030, 5.1–7.1 GW 2035 fixed) | ASSUMPTION | FULL | Restrict offwind-float timing. | open |
| PPC-IT-2 | IT | T3/T7 | Gas ~48 GW ENTSO-E (ERAA 48.5 GW 2030, 42.7 GW 2035) vs model 40→17 GW without more storage → high imports | ASSUMPTION | FULL | = IT-1/IT-3. | open |
| PPC-IT-3 | IT | T4 | BESS 7.8 GW 2030 vs NECP ~11 GW (ERAA 16.5 GW 2030, 21–24 GW 2035) | ASSUMPTION | FULL | = IT-4. | open |
| PPC-GR-1 | GR | T1 | PV 26 GW 2040 (ERAA 13.4 GW 2030; 18.5–22.8 GW 2035) | ASSUMPTION | FULL | | open |
| PPC-GR-2 | GR | T2 | Onwind CF ~16%, well below history | ASSUMPTION | FULL | | open |
| PPC-GR-3 | GR | T1/T2 | Offshore 0.6 GW 2030 early; 5.8 GW 2040 at CF ~48% (ERAA 1.2 GW 2035) | ASSUMPTION | FULL | | open |
| PPC-GR-4 | GR | T4 | BESS 2.2 GW (ERAA 4.3 GW 2030; 3.2–6.9 GW 2035) | ASSUMPTION | FULL | | open |
| PPC-RO-1 | RO | T1 | PV 21 GW 2040 high (ERAA 12 GW 2030, 14.8 GW 2035) | ASSUMPTION | FULL | | open |
| PPC-RO-2 | RO | T2 | Onwind CF ~12% | ASSUMPTION | FULL | | open |
| PPC-RO-3 | RO | T1 | Offshore 4.3 GW 2040 ambitious (ERAA 0 in 2030; 1.5 GW 2035) | ASSUMPTION | FULL | | open |
| PPC-RO-4 | RO | T3 | Gas 0.4 GW 2030 vs 2.3 GW today (ERAA 5.5 GW) | ASSUMPTION / BUG? | FULL | Retirements look too aggressive. | open |
| PPC-RO-5 | RO | T4 | BESS 1 GW 2030 / 1.5 GW 2040 low (ERAA 2 GW) | ASSUMPTION | FULL | | open |
| PPC-HU-1 | HU | T2 | Onwind CF ~16% vs 22–25% historical | ASSUMPTION | FULL | | open |
| PPC-HU-2 | HU | T3 | Gas: 3.1 GW, mostly post-2014, no decommissioning (ERAA 4.5 GW 2030) | ASSUMPTION | FULL | Check powerplant commissioning dates/lifetimes. | open |
| PPC-HU-3 | HU | T4 | BESS ~1 GW installed already (MAVIR, Aug 2026) vs 0.27 GW in 2030 (ERAA 2.9 GW) | ASSUMPTION | FULL | Floor below existing → data update. | open |
| PPC-BG-1 | BG | T2 | Onwind CF ~11% | ASSUMPTION | FULL | | open |
| PPC-BG-2 | BG | T4 | BESS >5 GW existing (ENTSO-E) vs 0.6 GW 2030 (ERAA 4.6 GW) | ASSUMPTION | FULL | Floor below existing → data update. | open |
| PPC-SK-1 | SK | T1 | Onwind 28 GW 2040 is an artefact (ERAA 0.75 GW 2030; 0.75–2.4 GW 2035) | BUG | FULL | Confirmed: MODALIA_10 has no SK onwind row → unconstrained. Add a row. | open |
| PPC-CZ-1 | CZ | T5 | Nuclear: Dukovany 5–6 missing? | QUESTION / BUG? | FULL | Check the powerplant list / committed-build additions. | open |
| PPC-CZ-2 | CZ | T1 | PV stagnates 2030→2040 (ERAA 1.7 GW 2030; 3.5–4.8 GW 2035) | QUESTION | FULL | | open |
| PPC-SI-1 | SI | T1 | PV 5.8 GW 2030 high (ERAA 2.75 GW 2030, 4.2 GW 2035) | ASSUMPTION | FULL | MODALIA_10 range 2.75–5.83 GW; the max (≈ ERAA 2025) binds → lower the max. | open |
| PPC-HR-1 | HR | T2 | Onwind CF ~11% | ASSUMPTION | FULL | | open |

## Cross-cutting themes (draft)

| Theme | Description | Items | Likely root cause in model | Candidate fix for rerun |
|---|---|---|---|---|
| **T1** RES capacity vs national plans | Overbuild of PV/wind vs NECP/ERAA in several countries; some too fast after 2030; SK artefact | PPC-DE-1/2, AT-1, PL-1/2/3, GR-1/3, RO-1/3, SK-1, SI-1, CZ-2, IT-1 | Deck runs use `agg_p_nom_validated_cap_MODALIA_10.csv`: flagged values sit at its **max** (above ERAA 2026); some mins force builds (IT/GR offshore); missing rows leave SK/SI/CH/LU onwind unconstrained | Revise MODALIA_10 against ERAA 2026 post-CfE (2030/2035), fill coverage gaps, remove forced offshore mins |
| **T2** Capacity factors | Offshore too high (DE/PL ~58%, GR ~48%); onshore too low in SE Europe (11–16%) and IT; DE PV yield too high | BDEW-4/5, PPC-DE-3, PL-3, GR-2/3, RO-2, HU-1, BG-1, HR-1, IT-6 | Single 2019 weather year; offshore wake/correction factors; onshore built at poor sites because of floors? | Calibrate CFs against historical ENTSO-E/IRENA per country; check offwind wake losses; review onwind correction factor |
| **T3** Gas fleet | Brownfield-only gas → too low in DE/RO/HU; small CHP possibly missing; IT gas output too high in 2030; flex/no-flex gas delta | BDEW-2/3, PPC-DE-4, RO-4, HU-2, IT-1, IT-2 | `extendable_carriers` disallows new OCGT/CCGT; 35 y lifetime for existing gas; new peakers/CHP only via sector | Floors from ERAA gas capacity; check powerplant lifetimes and small CHP; clarify the RAI/ERAA adequacy link |
| **T4** Storage | PHS frozen; BESS floors below existing/contracted volumes; no GWh reporting; small-scale batteries missing | AELEC-2, IT-4/5, PPC-IT-3, GR-4, RO-5, HU-3, BG-2 | `battery_p_nom_min_09.csv` outdated and binding; PHS non-extendable | Update BESS floors (ENTSO-E existing, MACSE/CM, ERAA); PHS trajectory; add GWh to outputs |
| **T5** Committed/existing assets | Missing committed projects or wrong retirements | BDEW-6, PPC-CZ-1, PL-4, EDF-1 | Powerplant database / committed additions | Add committed nuclear and electrolysers; check the coal fleet and CO2 treatment for PL |
| **T6** Demand & peak | IT 2030 demand high vs DDS; peak load dropped vs previous version | IT-8, IT-9 | Demand scaling / sector assumptions | Demand bridge vs national plans; document the peak-load drivers |
| **T7** Trade flows | IT net imports 2040 far above DDS | IT-3, PPC-IT-2 | Consequence of T1 (cheap RES abroad) + T3 (IT gas decline) + grid expansion | Should improve after T1/T3; check `lv_limit` |
| **T8** Validation | Backcast on a historical year | AELEC-5 (+ BDEW topic 1) | – | Separate backcast workstream |
| **T9** Flex results interpretation | Flex vs no-flex deltas unclear/counter-intuitive; industrial flex low; timescale analysis | AELEC-1/4/6, BDEW-1/2 | Reporting + DSR parameters | Explicit delta KPIs; industrial DSR benchmarking; timescale decomposition |
| **T10** Adequacy consistency | Link to RAI/ERAA adequacy | IT-1, IT-2 | No adequacy constraint beyond load shedding | Document; optionally add a capacity-adequacy floor |

## Topic votes for the 2027 study
(Numbers refer to the topic list circulated at the meeting.)

| Topic | BDEW | EDF | IT-Claudia | Total |
|---|---|---|---|---|
| 1. Backtesting & model validation | ✔ | | | 1 |
| 4. Heatwaves & climate stress | ✔ | ✔ | | 2 |
| 5. Resilience to fossil fuel price spikes | ✔ | | ✔ | 2 |
| 7. Industrial flexibility & electrification | | ✔ | ✔ | 2 |
| 8. Grid expansion & RES integration (incl. co-location; 9 seen as a subset) | ✔ | ✔ | | 2 |
| Negative prices & low-price hours (number to confirm) | | | ✔ | 1 |

AELEC did not vote but asked for backtesting (topic 1) and a flex-timescale analysis.
