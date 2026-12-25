# QACT IFT · Research Results

**Quality-Aware Probabilistic Forecasting of Late-Time Pendant-Drop Tension in Graphene Oxide and Titanium Dioxide Nanofluids**

**Siavash Partonia · partonia.siavash**

This study examines whether early pendant-drop measurements can forecast a later recording window. It compares temporal features, quality-aware modeling and trajectory-level prediction intervals across GO, TiO₂ and GO–TiO₂ nanofluids.

## Study design

| Component | Description |
| --- | --- |
| Evaluation units | 17 recordings: 6 GO, 6 TiO₂, 5 GO–TiO₂ |
| Primary input | First 60 seconds of each available recording |
| Targets | Median tension in 120–130, 130–140 and 140–150 s blocks |
| Primary validation | Nested leave-one-recording-out |
| Transfer stress test | Leave-one-material-family-out |

## Method

QACT combines quality-weighted early-bin medians, trajectory shape and quality-control summaries. Within-bin edge-confidence and symmetry ranks determine weights with a floor of 0.35. Medians of the final three early bins supply a persistence anchor. A shared Matérn-kernel residual predictor has separate coefficient vectors for the three target blocks.

Training-fold medians and IQRs support a bounded logistic feature transformation. Preprocessing and setting selection remain inside each training split. Complete recordings are held out; frames from the same recording are not randomly divided between training and testing.

Jackknife+-style calibration uses the largest error across the three horizons as a trajectory score. Whole-window coverage, point coverage and width are evaluated separately. Exchangeability and model stability matter for portability.

## Primary benchmark

60-second input; 17 held-out recordings. Lower MAE and RMSE are better. Units are those reported in the supplied evaluation workbook.

| Model | MAE (mN/m) | RMSE (mN/m) |
| --- | ---: | ---: |
| Extra Trees | 3.439 | 4.019 |
| Weighted trajectory GP | 3.552 | 4.284 |
| Summary GP | 3.656 | 4.388 |
| Trajectory GP | 3.696 | 4.438 |
| Ridge | 3.739 | 4.356 |
| Persistence | 3.753 | 4.434 |
| QC covariate GP | 4.248 | 4.925 |
| QACT | 4.251 | 4.926 |
| Damped trend | 4.731 | 5.613 |
| Mean | 5.828 | 8.000 |
| Formulation GP | 6.860 | 9.150 |

**Extra Trees achieved the lowest primary point error.** Quality weighting alone also outperformed the full QACT specification. Explicit quality covariates did not improve point forecasting in this archive.

## Uncertainty and material-family transfer

| Result | Extra Trees | QACT | Persistence |
| --- | ---: | ---: | ---: |
| Family-out MAE (mN/m), 60 s input | 2.949 | 3.399 | 3.753 |
| Whole-window coverage at 0.90 quantile setting | Not evaluated here | 16/17 (94.1%) | 16/17 (94.1%) |
| Mean interval width (mN/m), same setting | Not evaluated here | 19.91 | 21.31 |

QACT attained the same empirical whole-window coverage as persistence, with narrower mean intervals at this setting. This does not establish guaranteed coverage for new experiments.

The 30-second persistence procedure achieved an MAE of **2.845 mN/m**. Longer observation windows were not uniformly better, emphasizing the importance of window sensitivity and simple baselines.

## Interpretation limits

- These 17 recordings are not an independent external validation set and should not be equated with 17 independent preparations.
- Material family is partly confounded with acquisition date or batch; transfer results do not isolate chemistry effects.
- Time starts at the first accepted frame in each available recording, not a verified common physical droplet age.
- The target is a late-window measurement, not validated equilibrium tension. Continuous-phase identity and concentration units need laboratory verification.
- Width-based retention is retrospective and is not a validated laboratory stopping rule.
- Findings are reported from supplied research outputs; no experiments or model fitting were rerun for this showcase.

## Data availability and provenance

This public repository presents the research summary and evaluation results. Original experimental inputs, recording-level workbooks, trained models and executable source code are not included.

Numerical findings were extracted from Main_Metrics, All_Metrics and Calibration in the supplied QACT_Results.xlsx. The original workbook remains outside this public repository.

## خلاصه فارسی

در این کار، پیش‌بینی مقادیر دیرهنگام کشش قطره آویزان با استفاده از بخش ابتدایی ثبت آزمایش بررسی شده است. ارزیابی روی ۱۷ ثبت از سه خانواده GO، TiO₂ و GO–TiO₂ انجام شده و مدل‌های پایه، ویژگی‌های زمانی و شاخص‌های کیفیت اندازه‌گیری مقایسه شده‌اند. در آزمون اصلی با ورودی ۶۰ ثانیه، Extra Trees کمترین MAE را با مقدار ۳٫۴۳۹ میلی‌نیوتن بر متر داشته است. بازه‌های QACT در تنظیم صدک ۰٫۹۰، کل پنجره هدف را برای ۱۶ ثبت از ۱۷ ثبت پوشش داده‌اند. این مخزن فقط خلاصه و نتایج پژوهش را ارائه می‌کند و شامل داده‌های اصلی آزمایش نیست.

---

Research portfolio: **partonia.siavash**
