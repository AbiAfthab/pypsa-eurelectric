# RES capacity-factor calibration – implementation plan (for review)

**Status:** proposal, nothing implemented. Addresses feedback themes 3–5 (offshore CF too high, onshore CF too low, DE PV yield too high).
Evidence: `feedback/cf_benchmark/` (Eurostat 2019–2023 benchmark, turbine test, scripts).

## 1. Principle

One mechanism, one source, applied the same way to every country:

> Per-country correction factor = Eurostat observed CF in 2019 ÷ model CF with 2019 weather.

The model runs on the 2019 weather year (`europe-2019-sarah3-era5`), so this is a like-for-like comparison. No turbine change and no resource classes in this step; each would require recalibration.

Guardrails (all parameters in the calibration script):

| Rule | Value | Why |
|---|---|---|
| Correct only if the model is clearly off | \|ratio − 1\| > 10 % | Leave anything within statistical noise untouched |
| Cap the factor | 0.70 – 1.50 | Limits year-specific noise and profile distortion (clipping at p_max_pu = 1) |
| Skip unreliable statistics | fleet grew > 40 % in 2019, fleet < 300 MW, or 2019 deviates > 20 % from the 2019–23 mean | End-of-year capacity makes the CF of fast-growing fleets wrong |
| Onshore only where wind = onshore | offshore < 5 % of the 2019 wind fleet | Eurostat does not split wind generation on/offshore |
| Tie the factors to the weather data | the file records its calibration cutout; the model refuses to run on another cutout | Changing the weather year must trigger recalibration, not silently reuse 2019 factors |

## 2. Proposed factors (19 of 53 candidates)

**Onshore wind**

| Country | Model CF | Eurostat 2019 | Factor | Corrected CF | Note |
|---|---|---|---|---|---|
| HR | 10.7 % | 27.2 % | 1.50 | 16.1 % | capped (raw 2.54) |
| RO | 11.9 % | 25.5 % | 1.50 | 17.8 % | capped (raw 2.14) |
| BG | 11.3 % | 21.4 % | 1.50 | 17.0 % | capped (raw 1.89) |
| AT | 14.3 % | 26.8 % | 1.50 | 21.4 % | capped (raw 1.87) |
| PT | 17.7 % | 30.0 % | 1.50 | 26.5 % | capped (raw 1.69) |
| GR* | 16.2 % | 25.7 % | 1.50 | 24.3 % | capped (raw 1.59) |
| IT* | 14.2 % | 22.1 % | 1.50 | 21.3 % | capped (raw 1.56) |
| HU | 16.5 % | 25.5 % | 1.50 | 24.7 % | capped (raw 1.55) |
| ES* | 17.3 % | 25.9 % | 1.50 | 25.9 % | |
| FI | 21.3 % | 31.8 % | 1.49 | 31.8 % | |
| CZ | 19.1 % | 24.4 % | 1.28 | 24.4 % | |
| SE | 22.7 % | 28.4 % | 1.25 | 28.4 % | |
| LT | 27.7 % | 32.1 % | 1.16 | 32.1 % | |
| IE | 34.8 % | 29.8 % | 0.86 | 29.8 % | |
| EE | 32.7 % | 25.1 % | 0.77 | 25.1 % | |

Unchanged: PL, FR (within ±10 %); DE, NL, BE, GB, DK (offshore fleet, no split); LU, LV (small fleet); NO (fleet grew 70 %).

**Solar PV** (applied to `solar` and `solar-hsat`; `solar rooftop` inherits automatically)

| Country | Model CF | Eurostat 2019 | Factor | Corrected CF |
|---|---|---|---|---|
| IT* | 16.0 % | 13.2 % | 0.83 | 13.2 % |
| DE* | 12.1 % | 10.8 % | 0.89 | 10.8 % (≈ 946 h) |
| GR* | 16.6 % | 18.4 % | 1.11 | 18.4 % |
| PT | 17.5 % | 19.5 % | 1.11 | 19.5 % |

Unchanged: the rest (within ±10 %, or 2019 statistic unreliable: PL, ES, NL, HU, SE grew 57–171 % in 2019).

\* Member country. The guardrail rule covers *inputs* (capacities); capacity factors are model outputs and our responsibility. The changes still need to be communicated to the members concerned (DE PV −11 %, IT PV −17 %, IT/ES/GR onshore +50 %).

Full table with reasons: `feedback/cf_benchmark/res_correction_factors_PROPOSAL.csv`.

**Offshore: no factors yet.** Eurostat does not split wind generation. Options:
1. *(Recommended)* Get offshore generation per country from ENTSO-E Transparency (free API token, requested by us) or national statistics (Energy-Charts for DE), then add `offwind` rows to the same file with the same rules.
2. Until then, keep offshore unchanged and say so in the reply to BDEW and PPC.

## 3. Implementation

### 3.1 Factor file (generated, versioned)

`data/res_correction_factors_europe-2019-sarah3-era5.csv` (force-added, like the other MODALIA data files):

```
country,carrier,factor,raw_ratio,model_cf,eurostat_cf_2019,eurostat_cf_19_23,note,calibration_cutout
RO,onwind,1.500,2.143,0.119,0.255,0.258,capped (raw 2.14),europe-2019-sarah3-era5
DE,solar,0.893,0.893,0.121,0.108,0.108,applied,europe-2019-sarah3-era5
...
```

Rows with `factor = 1` are kept, so the file documents every decision.

### 3.2 Calibration script

`scripts/eurelectric/calibrate_res_correction_factors.py`. This merges the scratchpad scripts `benchmark_cf.py` and `calibrate_res_cf.py`.

Inputs:
- the Eurostat extracts, stored in `data/eurostat_res_2019_2023/` (`gen.json`, `cap.json`, ~30 kB, with the download URLs in a README);
- the model's *uncorrected* CFs, read from `resources/<run>/profile_37_{onwind,solar,solar-hsat}.nc` (weighted by the capacity built in a reference run).

Output: the factor file above. Changing the weather year means re-running this script on the new run's profiles; nothing is hand-edited.

### 3.3 Config

New top-level block. Off by default, so existing configs are unaffected.

```yaml
renewable_calibration:
  enable: false
  file: data/res_correction_factors_europe-2019-sarah3-era5.csv
  calibration_cutout: europe-2019-sarah3-era5
  carriers:                      # file carrier -> network carriers it scales
    onwind: [onwind]
    solar: [solar, solar-hsat]   # solar rooftop inherits from solar
    offwind: [offwind-ac, offwind-dc, offwind-float]
  on_cutout_mismatch: error      # error | warn
```

- Pydantic schema: a new model in `scripts/lib/validation/config/`.
- `config/config.default.yaml` and `config/schema.default.json` regenerated (same procedure as for `gas_p_nom_min`).
- v12 configs set `enable: true`.

### 3.4 Code: one insertion point

`scripts/add_electricity.py`, `attach_wind_and_solar`, right after `p_max_pu = ds["profile"].to_pandas()` (line 563) and before the offshore `country_potential_overrides`:

- Look up the factor for (country of bus, carrier). Bus country = first two letters, the same rule the offshore overrides use.
- Multiply the `p_max_pu` columns, then `clip(upper=1.0)`.
- Log per country: CF before, factor, CF after, and the share of energy lost to clipping.
- Cutout check: resolve the technology's `cutout` (`default` → `atlite.default_cutout`) and compare it with `calibration_cutout`. Raise an error, or warn if so configured, on mismatch.

Snakemake (`rules/build_electricity.smk`, rule `add_electricity`):
- add the factor file as a conditional input, so editing it triggers a rebuild;
- pass `renewable_calibration` as a param.

Nothing else changes. Downstream consumers copy `p_max_pu` from the network: rooftop PV at `prepare_sector_network.py:1658`, existing renewables at `add_existing_baseyear.py:354`. The correction therefore reaches new and existing capacity, all horizons, and flex and no-flex alike.

### 3.5 Interaction with the offshore overrides

The existing `country_potential_overrides.correction_factor_scale` (DE, BE) stays as is. It is applied after the calibration factor, and the two multiply. When offshore factors exist, DE/BE `correction_factor_scale` can be set back to 1.0 to avoid double counting.

## 4. Verification (in this order)

1. **Neutrality test:** `enable: true` with all factors = 1 must give a byte-identical `base_s_37.nc` to `enable: false`.
2. **Offline effect check (no solve):** apply the factors to the v11 `p_max_pu` and compute the corrected CF per country vs the Eurostat target, including clipping losses. Capped wind countries will land below the target; this quantifies by how much.
3. **Cutout guard test:** run `add_electricity` with a different `calibration_cutout`; it must fail with a clear message.
4. **Dry-run** of the v12 2030 target.
5. **2030 pilot solve (flex)** vs v11:
   - generation by technology and country;
   - gas burn (IT, DE);
   - imports/exports;
   - curtailment;
   - whether any RES minimum from the limits file becomes binding differently.
6. Full 2030→2040 flex and no-flex.

## 5. Known limitations (to state in the methodology note)

- **Capped countries are only partly corrected:** HR, RO, BG, AT end at 16–21 % vs 21–27 % observed. Factors above ~1.5 distort the hourly shape (clipping). The structural fix is resource classes, which we propose for the 2027 study (backtesting topic).
- **One calibration year.** 2019 was a typical year for onshore and PV (2019 vs 2019–23 mean within ±10 % except AT/BG). The factors are tied to the cutout and are regenerated by script if the weather year changes. A second-year validation is proposed for 2027.
- **Calibrated to the existing fleet**, so CFs for new builds are slightly conservative.
- **Offshore not calibrated** until generation data per country is obtained.
- **DK onshore** (model 47 % vs total wind 30 %) and the **DE, NL, BE, GB onshore** values can't be checked with Eurostat; they need the same offshore data.

## 6. Effort and run plan

| Step | Effort |
|---|---|
| Calibration script + factor file + Eurostat extracts | ½ day |
| Config schema + `add_electricity` change + Snakemake input | ½ day |
| Tests 1–4 | ½ day |
| 2030 pilot solve (~3 h machine) + comparison | ½ day |
| Full v12 flex + no-flex | ~1 day machine |

Run name `Flex/NoFlex_2030_cap12_…` with a fresh resources folder (`add_electricity` sits upstream of everything). Profiles and availability matrices can be copied from v11, because they don't change.
