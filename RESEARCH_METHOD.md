# Quality-aware forecasting of pendant-drop tension

## Recommended article title

**Quality-Aware Probabilistic Forecasting of Late-Time Pendant-Drop Tension in Graphene Oxide and Titanium Dioxide Nanofluids**

عنوان پس از تأیید مستند فاز پیوسته در هر سه خانواده می‌تواند با عبارت **Dynamic Surface Tension** دقیق‌تر شود.

## Data preparation and provenance

The supplied ZIP contains 17 CSV recordings, 136 SVG plots and 43 PNG images. GO and TiO2 each have six concentration folders and the GO–TiO2 hybrid has five. The CSVs provide the modelling data. The plots and images document the original acquisition and processing. The present archive contains no independent workbook, PDF or calibration metadata specifying the continuous phase for all runs. Concentrations are preserved as numeric folder labels. The formulation-only benchmark takes their logarithm and uses a categorical family kernel. Units and their consistency across the three families require the laboratory preparation log.

The acquisition clock was re-zeroed at the first accepted frame. This matters because the hybrid traces begin at different software times, including approximately 130 s for one run. Consequently, the forecast is indexed by time since the available recording begins. This alignment does not identify a common physical droplet age. The instrument-calibrated series is the analysis target. Instrument-filtered tension, geometry and uncertainty columns were audited. They are excluded from the predictive features because they are derived from the measurement workflow or could obscure the time at which the information becomes available. The archive contains records flagged STABLE, but its fixed target is a late-window measurement. It does not estimate an equilibrium tension.

## Model design

Each recording is partitioned into 10 s bins. The primary input consists of six bins in [0,60) s. The output consists of the ordinary medians of [120,130), [130,140), and [140,150) s. The first 30 s and 90 s input windows and a 5 s shift of the target grid are sensitivity analyses. Each run contributes equally to the primary error because it has three targets.

QACT uses a quality-weighted median of calibrated tension in each early bin. Frame weights are based on the within-bin empirical ranks of edge confidence and symmetry, with a weight floor of 0.35. Medians of the last three early bins produce the persistence anchor. Input features contain the anchor, the six centered early-bin medians, and the early-bin summaries of MAD, edge confidence and symmetry. The relative QC weights preserve every accepted frame. Separate models isolate plain trajectory shape, quality weighting without explicit QC features, and explicit QC features without weighted aggregation.

Feature medians and IQRs are fitted to training runs independently in each split. A logistic transformation gives bounded inputs and avoids hard clipping of held-out extrapolations. The model learns the three residuals from the persistence anchor with a shared Matérn kernel and a separate coefficient vector for each future block. It uses a common residual amplitude to retain differences in native units between blocks. The three outputs share the input similarity geometry, while the mean predictor does not estimate an explicit cross-horizon covariance. The persistence anchor leads to a zero-residual prior away from the support of similar input trajectories.

The primary evaluation is nested leave-one-recording-out. Settings are selected by internal MAE. Leave-one-family-out is a domain-shift stress test. The acquisition dates of the three materials are partly confounded with family and the hybrid was acquired on a different day. These data do not isolate chemistry effects from day or batch effects.

Each calibration fit excludes an additional run, including during setting selection. The largest absolute error across its three held-out horizons defines a trajectory score. That score expands the corresponding outer forecasts and finite-sample quantiles of these forecasts give jackknife+-style lower and upper bands. Portability and exact nominal coverage depend on exchangeability and model stability. Coverage is reported empirically for the whole three-block window and separately for individual blocks, alongside interval width. Width-based retention is a retrospective ranking and requires external validation before use as a laboratory stopping rule.

## Contribution and comparison papers

- Hu et al. (2024), *Langmuir*. TiO2 P25 at an air–liquid boundary and the role of ion regulation provide the nearest comparison for dynamic pendant-drop measurements. https://doi.org/10.1021/acs.langmuir.4c02914
- Garmroudi et al. (2022), *Petroleum*. GO/TiO2 and GO nanosheets provide the nearest material comparison and an example of a direct oil–aqueous IFT and carbonate recovery study. https://doi.org/10.1016/j.petlm.2020.10.002
- Sourais et al. (2025), *Colloids and Surfaces A*. Deep learning infers tension from the contemporaneous pendant-drop image. It motivates explicit distinction between estimation at measurement time and forecasting from an earlier record segment. https://doi.org/10.1016/j.colsurfa.2025.138122
- Lyalikov et al. (2025), *Engineering with Computers*. D3SAI estimates IFT from drop shape and provides a comparison for input representation and intended use. https://doi.org/10.1007/s00366-025-02197-x
- Pasquet et al. (2026), *Journal of Colloid and Interface Science*. Time-resolved particle adsorption offers a mechanistic comparison and illustrates why the observation window matters. https://doi.org/10.1016/j.jcis.2026.140093
- Barber et al. (2021), *Annals of Statistics*. Jackknife+ motivates interval construction with the uncertainty of leave-one-out predictions. https://doi.org/10.1214/20-AOS1965

The contribution is the combination of early temporal forecasting, trace-quality ablation, record-level multiblock uncertainty, and transfer stress testing for the three nanofluid families. It does not establish a universal first or a causal superiority of the composite. An external validation study should acquire independent preparations, include a matched particle-free carrier, verify units and phases, and randomize acquisition across material families and days.

## Numerical findings

The 60 s run-level benchmark ranked Extra Trees first (MAE 3.439 mN/m), followed by Weighted trajectory GP (MAE 3.552 mN/m). Persistence yielded 3.753 mN/m and the full QACT specification yielded 4.251 mN/m. The difference between quality weighting alone and the full quality-aware specification suggests that explicit quality covariates did not improve within-archive run transfer in this small dataset. The 30 s persistence procedure achieved an MAE of 2.845 mN/m, which highlights the importance of comparing observation windows.

During leave-one-family-out stress testing, Extra Trees attained the smallest MAE of 2.949 mN/m, and QACT achieved 3.399 mN/m. With the 0.90 quantile setting, QACT bands covered all three blocks in 16 of 17 held-out runs and had a mean width of 19.91 mN/m. Persistence bands attained the same whole-window coverage at this setting, at a mean width of 21.31 mN/m. These results remain specific to the three material families and the adopted recording windows.

An external test should report point error and width jointly and predefine an acceptable measurement error before adopting any early-stopping decision.
