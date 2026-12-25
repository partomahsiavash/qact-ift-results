<p align="center"><img src="assets/qact-poster.png" alt="QACT IFT — Quality-Aware Tension Forecasting — partonia.siavash" width="100%"></p>

# QACT IFT · Code & Research Results

**Quality-Aware Probabilistic Forecasting of Late-Time Pendant-Drop Tension in Graphene Oxide and Titanium Dioxide Nanofluids**

**Siavash Partonia · `partonia.siavash`**

Can the early segment of a pendant-drop recording help forecast a later measurement window? This research examines early-time trajectory information, measurement-quality features, point forecasting and trajectory-level prediction intervals across **GO, TiO₂ and GO–TiO₂** nanofluids.

This repository contains the complete supplied Python source code, research method, all ten result figures and the QACT_Results.xlsx evaluation workbook. The original experimental input archive is not included. The workbook contains derived recording-level summaries, observed targets, predictions and evaluation outputs.

## At a glance

| Study component | Description |
| --- | --- |
| Evaluation units | 17 recordings: 6 GO, 6 TiO₂, 5 GO–TiO₂ |
| Primary observation window | First 60 seconds of each available recording |
| Forecast targets | Median tension in three 10-second blocks: 120–130, 130–140 and 140–150 s |
| Main evaluation | Nested leave-one-recording-out |
| Transfer stress test | Leave-one-material-family-out |
| Strongest primary point predictor | Extra Trees: MAE **3.439 mN/m** |
| QACT trajectory intervals | **16/17** whole-window coverage at the 0.90 quantile setting; mean width **19.91 mN/m** |

## Approach

The QACT specification combines quality-weighted early-bin medians, trajectory shape and quality-control summaries. A persistence anchor and a shared Matérn-kernel residual predictor produce three future-block predictions. Jackknife+-style calibration evaluates prediction bands for the entire three-block window. Baselines and ablations distinguish formulation information, temporal features and quality weighting.

Settings and feature scaling are fitted within the training folds. Different recordings are held out as complete units, rather than splitting frames from the same recording between training and testing.

## Main benchmark

First 60 seconds as input; 17 held-out recordings. Lower MAE and RMSE are better. Values are rounded from the supplied evaluation workbook, in its reported units.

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

**Extra Trees achieved the lowest primary point error.** Quality weighting alone (Weighted trajectory GP) also outperformed the full QACT specification. Adding explicit quality covariates did not improve point forecasting in this archive.

![Learning curve and 60-second benchmark](results/04_learning_curve_and_benchmark.jpg)

## Uncertainty and transfer

| Result | Extra Trees | QACT | Persistence |
| --- | ---: | ---: | ---: |
| Family-out MAE (mN/m), 60 s input | 2.949 | 3.399 | 3.753 |
| Whole-window coverage, 0.90 quantile setting | Not evaluated here | 16/17 (94.1%) | 16/17 (94.1%) |
| Mean interval width (mN/m), same setting | Not evaluated here | 19.91 | 21.31 |

The two interval procedures attained the same empirical whole-window coverage at this setting, with QACT producing narrower mean bands. These empirical results do not establish guaranteed coverage on new experiments.

![Calibration and width-based retention](results/06_calibration_and_retention.jpg)

## Observation-window sensitivity

The 30-second persistence procedure achieved an MAE of **2.845 mN/m**, below the reported primary 60-second methods. A longer observation window was therefore not uniformly better. Window choice and simple baselines remain central to interpretation.

![Loss comparison and prefix sensitivity](results/05_loss_and_prefix_sensitivity.jpg)

![Family transfer and paired errors](results/09_family_transfer_and_paired_errors.jpg)

## Scope and limitations

- The archive contains 17 recordings and no independent external validation set. Recording count should not be read as a count of independent preparations.
- Material family is partly confounded with acquisition date or batch; family-out results do not isolate chemistry effects.
- Time is measured from the first accepted frame in each available recording, not from a verified common physical droplet age.
- Targets are late-window measurements, not validated equilibrium tensions. Phase identity and concentration units require laboratory documentation; the title retains the neutral term *pendant-drop tension*.
- Width-based retention is a retrospective analysis and is not a validated laboratory stopping rule.
- Results are reported from the uploaded study outputs; no experiments or model fitting were rerun for this showcase.

## Code and reproduction

Python 3.12 is the reference version stated in the supplied package. Install dependencies and supply the original experimental archive separately:

```bash
python -m pip install -r requirements.txt
python run.py --input path/to/ift.zip --output reproduced_results
```

The input archive must preserve paths such as `ift/Go/0.0001/ift_results_20260623_164107.csv`. The input archive is not distributed here. Dependency versions were not pinned in the supplied package; the requirements file lists packages imported by the code.

## Repository contents

| File | Purpose |
| --- | --- |
| [model.py](model.py) | Data audit, aggregation, model fitting, evaluation and diagnostics |
| [run.py](run.py) | Pipeline entry point and evaluation workbook generation |
| [plots.py](plots.py) | Evaluation plot generation |
| [RESEARCH_METHOD.md](RESEARCH_METHOD.md) | Supplied detailed research method and numerical findings |
| [requirements.txt](requirements.txt) | Python package dependencies |
| [QACT_Results.xlsx](results/QACT_Results.xlsx) | Complete supplied evaluation workbook, including derived run-level outputs |
| [Results folder](results/) | All ten supplied JPG result figures |
| [Research poster](assets/qact-poster.png) | Cover artwork with partonia.siavash attribution |

## Complete results gallery

1. [Recorded time series](results/01_recorded_time_series.jpg)
2. [Boxplot and histogram](results/02_boxplot_histogram.jpg)
3. [Training, validation and test](results/03_training_validation_test.jpg)
4. [Learning curve and benchmark](results/04_learning_curve_and_benchmark.jpg)
5. [Loss and prefix sensitivity](results/05_loss_and_prefix_sensitivity.jpg)
6. [Calibration and retention](results/06_calibration_and_retention.jpg)
7. [Probabilistic forecast fan](results/07_probabilistic_forecast_fan.jpg)
8. [Shapley beeswarm and waterfall](results/08_shapley_beeswarm_and_waterfall.jpg)
9. [Family transfer and paired errors](results/09_family_transfer_and_paired_errors.jpg)
10. [Hierarchical trajectory heatmap](results/10_hierarchical_trajectory_heatmap.jpg)

The poster is AI-generated conceptual artwork. All numerical findings and evaluation plots come from the supplied research outputs. Source code is included as supplied. Static parsing was checked; the complete experiment pipeline was not rerun without its separate input archive.

---

Research portfolio: **partonia.siavash**
