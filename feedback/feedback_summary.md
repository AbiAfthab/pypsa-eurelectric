# MODALIA feedback – summary and proposed solutions

Feedback from AELEC (ES), BDEW (DE), EDF (FR), IT reviewer (Claudia), PPC (GR) on the runs `Flex/NoFlex_2030_cap10_H2push_gas35`.
Detail: `feedback_tracker.md` (item by item) · `feedback_recap.md` (all options) · `rerun_strategy.md` (plan).

**Status: brainstorming draft – nothing implemented yet.**

---

## Ground rule: who can change a country's numbers

The RES capacities for **DE, IT, ES, GR, FR and DK were provided by the national members**.

| Country group | Rule | Why |
|---|---|---|
| Provided by a member (DE, IT, ES, GR, FR, DK) | Frozen. Change only if **that country's member** asks. Comments from other members → "value provided by the national member" (and forward the comment to them). | Respect member ownership of national data |
| Not provided (PL, AT, RO, HU, BG, SK, CZ, SI, HR, …) | Align with ERAA 2026 post-CfE (NECP-Based) | One consistent, recognised EU source |
| Missing from the limits file | Add rows from the same source | Avoids unconstrained artefacts |

The rule covers **inputs** (capacities). **Model outputs** (capacity factors, generation, prices) remain our responsibility everywhere.

---

## 1. RES capacities above national plans
**Who / what:** PPC – PV, onshore and offshore too high or too fast in AT, PL, RO, SI, GR, DE, IT; CZ PV stagnating.
**Cause:** the results sit at the **maximum** of `agg_p_nom_validated_cap_MODALIA_10.csv`, which is above ERAA 2026 for several countries.
**Proposed solution:**
- Member countries (DE, GR, IT): **no change** – reply that the values come from the national member (GR: check whether PPC is the provider – if so, accept its changes).
- Other countries (AT, PL, RO, SI, CZ): **revise min/max to ERAA 2026** (2030/2035; 2040 extrapolated).

**Why:** respects member data, and fixes the countries where we chose the numbers ourselves with an outdated or generous source.

## 2. SK onshore wind 28 GW (artefact)
**Who / what:** PPC.
**Cause:** no SK onshore row in the limits file → unconstrained (same for SI, CH, LU onshore and some offshore rows).
**Proposed solution:** **add the missing rows** (at least a maximum, from ERAA 2026).
**Why:** a genuine bug; the cheapest and most visible fix.

## 3. Offshore wind capacity factor too high (~58% DE/PL, ~48% GR; >5,000 h)
**Who / what:** BDEW, PPC.
**Cause:** to meet BDEW's offshore minimums (24 GW in 2030, 55 GW in 2040), DE/BE potential was scaled up (`capacity_per_sqkm_scale` 2.5 / 4.5) because clustering lost part of the real area. The extra MW reuse the best-site profile with no extra wake losses. PL is also ~58% without scaling → the base offshore profile is too high in general.
**Proposed solution:**
- **Keep the density scale** (raise it only if feasibility is still an issue) – it solves *how much can be built*.
- **Add a CF reduction to the scaled countries** (`correction_factor_scale` < 1, e.g. 0.75–0.8 for DE) – it represents wake losses from denser packing.
- **Review the global offshore correction factor** against historical/new-build CFs for all countries.
- Target ~40–45% for new builds (BDEW's 31–33% is the historical fleet incl. curtailment – explain this in the reply).

**Why:** raising the density factor alone would not change the CF. Pairing density with a CF penalty is physically consistent and uses an existing config mechanism.

## 4. Onshore wind capacity factor too low (GR, RO, HU, BG, HR 11–16%; IT ~1,200 h)
**Who / what:** PPC, IT reviewer.
**Proposed solution:** first **compare model CFs with historical values per country**, then check whether minimums force capacity into poor clusters, then **per-country correction factors** (existing mechanism) or a low-wind turbine type.
**Why:** CF is a model output, so it's ours to fix even in member countries; the cause has to be confirmed before choosing the fix.

## 5. DE PV yield too high (~1,090 h vs ~780 h historical)
**Who / what:** BDEW.
**Proposed solution:** include it in the same CF benchmark; calibrate the PV correction factor if needed. Explain that new-build yield is legitimately above the fleet average.
**Why:** same logic as 3–4; part of the gap is real and part is not.

## 6. Gas: capacity too low, generation inconsistent
**Who / what:** BDEW (DE 20 GW vs 33 GW today; +10 GW in flex vs no-flex), PPC (DE small CHP? RO 0.4 GW, HU, IT 40→17 GW), IT reviewer (IT gas output 2030 ~2× DDS; link to RAI/ERAA?).
**Cause:** existing gas retires after 35 years, no new CCGT/OCGT in the power part, small CHP possibly missing.
**Proposed solution:**
- **2030: gas floor per country** – member data where available (e.g. BDEW for DE), otherwise ERAA 2026.
- **2040: allow new (H2-ready) OCGT + a per-country adequacy constraint** (firm capacity ≥ peak × margin) – *decision needed*.
- Checks: small CHP in the DE fleet; why HU's post-2014 plants retire; where the DE +10 GW in flex comes from.
- IT gas generation: **re-check after the other fixes** rather than fixing it directly.

**Why:** 2030 fleet is largely known → use it; 2040 is uncertain → let the model choose firm capacity under an explicit adequacy rule, which also answers the RAI/ERAA consistency question.

## 7. Batteries (BESS) too low; no GWh; small-scale missing
**Who / what:** PPC (IT, GR, RO, HU 1 GW already installed, BG >5 GW existing), IT reviewer (vs DDS, GWh, small-scale).
**Cause:** results equal the floors in `battery_p_nom_min_09.csv` exactly → floors are outdated and the model never builds more; `home battery` has the same values as `battery`.
**Proposed solution:**
- **New floor = max(installed today, contracted volumes in CM/MACSE/auctions, member or ERAA value).**
- Separate the small-scale floor from utility-scale; set a minimum duration (≥2 h, ≥4 h where auctions require it).
- Report **GW and GWh**.
- Analyse **why the model never goes above the floor**.

**Why:** floors must at least reflect what already exists. If the economics still don't want more, that's a key message: batteries are driven by revenues an energy-only model doesn't capture (balancing, capacity markets).

## 8. Pumped hydro frozen at 50.4 GW
**Who / what:** AELEC (43 GW today + 32 GW potential, Paris Pledge).
**Proposed solution:** **exogenous trajectory per country** (existing + under construction + national plans; ES figures from AELEC); optional extendable PHS in 2040 within a potential. Check the 50.4 vs 43 GW scope.
**Why:** simple and defensible; long lead times make optimised PHS unrealistic before 2040.

## 9. Existing and committed assets
| Opinion | Who | Proposed solution | Why |
|---|---|---|---|
| Electrolysers too low (DE alone has 0.2 GW + >1 GW at FID) | BDEW | Floor = existing + FID | Committed assets must be in |
| Dukovany 5–6 missing | PPC | Check and add if within the horizon | Committed project |
| PL coal ~0 TWh in 2030 vs NECP | PPC | Keep the result, explain it (CO2 price); optional sensitivity | Economic outcome, not a data error |
| FR nuclear slightly low; FR otherwise correct | EDF | Re-check after the neighbour fixes | Likely a side effect of neighbouring RES |

## 10. Italy: demand, peak and imports
**Who / what:** IT reviewer – 2030 demand above DDS (338 TWh), peak load drop (100→75 GW), net imports 2040 ~125 TWh vs ~50 TWh.
**Proposed solution:** **demand bridge** vs DDS and vs the previous version; explain the peak-load drivers; **re-assess imports after the gas/storage fixes** (+ flows by border).
**Why:** demand comes from the IT member (rule applies); imports are mostly a consequence of the gas and storage issues.

## 11. Flexibility results
| Opinion | Who | Proposed solution | Why |
|---|---|---|---|
| Flex vs no-flex: same TWh, should mean more VRE and less gas | AELEC | Table of flex vs no-flex deltas (VRE share, curtailment, gas, CO2, cost) | The effect may exist but isn't shown |
| Unexplained DE capacity differences flex vs no-flex | BDEW | Diagnose (see gas) | Must be explainable |
| Industrial flex too low (ES SRAD 1,775 MW) | AELEC | Benchmark against contracted flex products; review DSR fractions | Real-world evidence of higher potential |
| Analyse flex by timescale (daily/weekly/seasonal), incl. H2 | AELEC | Post-processing on results | ACER-consistent message |
| Slide 28: add PHS | AELEC | Wording fix | – |

## 12. Validation and adequacy
| Opinion | Who | Proposed solution | Why |
|---|---|---|---|
| Test against a historical year (dispatch, prices, flows, curtailment) – **AELEC priority 1** | AELEC, BDEW | Separate 2024 dispatch-only backtest, in parallel with the rerun | Builds credibility; also validates the CF fixes |
| Consistency with RAI/ERAA adequacy | IT reviewer | Document the current approach; adequacy constraint (see 6) | Direct answer to the question |

## 13. Positive feedback
- EDF: FR results globally correct.
- IT reviewer: IT RES capacities now broadly in line with the DDS.

---

## 2027 study topic votes
Heatwaves & climate stress (BDEW, EDF) · Fossil price spikes (BDEW, IT) · Industrial flexibility (EDF, IT) · Grid expansion & RES integration (BDEW, EDF) · Backtesting (BDEW + AELEC priority) · Negative prices (IT).

## Open questions
1. Who provided the IT and GR numbers – is Claudia from the IT member, is PPC the GR provider?
2. Did members provide only RES capacities, or also gas, storage and demand?
3. Allow new H2-ready OCGT in 2040 (with an adequacy constraint), or keep gas brownfield-only?
