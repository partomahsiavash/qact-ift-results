from hashlib import sha256
from pathlib import PurePosixPath
from itertools import product, permutations
from zipfile import ZipFile
import re
import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.spatial.distance import cdist
from scipy.stats import theilslopes
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.linear_model import Ridge

FAMILIES = {"Go": "GO", "TIO": "TiO2", "Go-Tio2": "GO-TiO2"}
MODELS = [
    "Mean",
    "Persistence",
    "Damped trend",
    "Formulation GP",
    "Ridge",
    "Extra Trees",
    "Summary GP",
    "Trajectory GP",
    "Weighted trajectory GP",
    "QC covariate GP",
    "QACT",
]
TARGET = np.array([120, 130, 140])
CUTS = [30, 60, 90]
GRID = [(length, reg) for length, reg in product([0.20, 0.45, 0.80], [0.10, 0.45])]
LEVELS = [0.55, 0.65, 0.75, 0.80, 0.85, 0.90]
MAIN = 60


def audit(zip_path):
    inventory, runs, frames, columns = [], [], [], []
    with ZipFile(zip_path) as z:
        if z.testzip() is not None:
            raise ValueError("Archive CRC check failed")
        for entry in z.infolist():
            if entry.is_dir():
                continue
            path = PurePosixPath(entry.filename)
            kind = path.suffix.lower()
            inventory.append(
                [entry.filename, kind, entry.file_size, format(entry.CRC, "08x")]
            )
            if not re.fullmatch(r"ift_results_.*\.csv", path.name, re.I):
                continue
            family = FAMILIES[path.parts[-3]]
            dose = path.parts[-2]
            run = f"{family}/{dose}"
            contents = z.read(entry)
            import io

            table = pd.read_csv(io.BytesIO(contents))
            for col in table.columns:
                values = table[col]
                numerical = (
                    pd.api.types.is_numeric_dtype(values) and values.notna().any()
                )
                columns.append(
                    [
                        run,
                        col,
                        str(values.dtype),
                        int(values.isna().sum()),
                        values.nunique(),
                        values.min() if numerical else np.nan,
                        values.median() if numerical else np.nan,
                        values.max() if numerical else np.nan,
                    ]
                )
            elapsed = table.elapsed_s
            tension = table.ift_calibrated_mN_m
            mask = (
                elapsed.notna()
                & np.isfinite(elapsed)
                & np.isfinite(tension)
                & (tension > 0)
                & table.status.isin(["OK", "VALIDATED"])
            )
            kept = table.loc[mask].sort_values("elapsed_s").copy()
            kept["t_s"] = kept.elapsed_s - kept.elapsed_s.iloc[0]
            kept["run"] = run
            frame_gap = np.diff(kept.t_s)
            runs.append(
                dict(
                    run=run,
                    family=family,
                    dose_label=dose,
                    source=entry.filename,
                    source_sha256=sha256(contents).hexdigest(),
                    csv_rows=len(table),
                    usable_rows=len(kept),
                    duplicate_rows=int(table.duplicated().sum()),
                    nonincreasing_source_steps=int((np.diff(elapsed) <= 0).sum()),
                    warning_records=int(table.warning.notna().sum()),
                    stable_frames=int(kept.stable_state.eq("STABLE").sum()),
                    start_elapsed_s=kept.elapsed_s.iloc[0],
                    duration_s=kept.t_s.max(),
                    median_step_s=np.median(frame_gap),
                    max_gap_s=frame_gap.max(),
                    mean_quality=kept.quality_score.mean(),
                    mean_symmetry=kept.symmetry_score.mean(),
                    mean_edge=kept.edge_confidence.mean(),
                    median_delta_rho=kept.delta_rho.median(),
                    median_raw=kept.ift_raw_mN_m.median(),
                    median_calibrated=tension.median(),
                    median_filtered=kept.ift_filtered_mN_m.median(),
                    raw_equals_calibrated_fraction=np.isclose(
                        kept.ift_raw_mN_m, kept.ift_calibrated_mN_m
                    ).mean(),
                )
            )
            frames.append(kept)
    overview = pd.DataFrame(runs)
    if overview.run.duplicated().any() or overview.source_sha256.duplicated().any():
        raise ValueError("Repeated run labels or identical CSV recordings")
    return (
        overview,
        pd.concat(frames, ignore_index=True),
        pd.DataFrame(inventory, columns=["archive_path", "type", "bytes", "crc32"]),
        pd.DataFrame(
            columns,
            columns=[
                "run",
                "column",
                "dtype",
                "missing",
                "unique",
                "min",
                "median",
                "max",
            ],
        ),
    )


def weighted_median(values, weight):
    i = np.argsort(values)
    return values[i[np.searchsorted(np.cumsum(weight[i]), weight.sum() / 2)]]


def aggregate(frame, offset=0):
    work = frame.assign(
        block_start=((frame.t_s - offset) // 10).astype(int) * 10 + offset
    )
    rows = []
    for (run, t), block in work.groupby(["run", "block_start"], sort=False):
        y = block.ift_calibrated_mN_m.to_numpy()
        edge = block.edge_confidence.to_numpy()
        symmetry = block.symmetry_score.to_numpy()

        def relative_rank(x):
            return pd.Series(x).rank(pct=True).fillna(0.5).to_numpy()

        weights = 0.35 + 0.65 * (relative_rank(edge) + relative_rank(symmetry)) / 2
        rows.append(
            [
                run,
                t,
                len(y),
                np.median(y),
                weighted_median(y, weights),
                np.median(np.abs(y - np.median(y))),
                np.nanmedian(edge),
                np.nanmedian(symmetry),
                block.stable_state.eq("STABLE").mean(),
            ]
        )
    return pd.DataFrame(
        rows,
        columns=[
            "run",
            "t",
            "n_frames",
            "median",
            "weighted",
            "mad",
            "edge",
            "symmetry",
            "stable_share",
        ],
    )


def extract(runs, bins, cut, shift=0):
    features, targets = [], []
    for row in runs.itertuples():
        b = bins[bins.run.eq(row.run)].set_index("t")
        early = b.reindex(np.arange(0, cut, 10))
        late = b.reindex(TARGET + shift)
        if (
            early["median"].isna().any()
            or late["median"].isna().any()
            or row.duration_s < TARGET[-1] + shift + 10
        ):
            raise ValueError(f"Incomplete fixed window: {row.run}")
        raw, weighted = early["median"].to_numpy(), early.weighted.to_numpy()
        anchor, quality_anchor = np.median(raw[-3:]), np.median(weighted[-3:])
        slope = theilslopes(raw, np.arange(len(raw)) * 10).slope
        features.append(
            [
                anchor,
                quality_anchor,
                slope,
                np.ptp(raw),
                *raw - anchor,
                *weighted - quality_anchor,
                np.nanmedian(early.mad),
                np.nanmedian(early.edge),
                np.nanmedian(early.symmetry),
                np.log10(float(row.dose_label)),
            ]
        )
        targets.append(late["median"].to_numpy())
    return np.array(features), np.array(targets)


def scale(train, test):
    median = np.median(train, axis=0)
    iqr = np.subtract(*np.percentile(train, [75, 25], axis=0))
    iqr = np.where(iqr > 1e-10, iqr, 1.0)
    return expit((train - median) / iqr), expit((test - median) / iqr), median, iqr


def predictors(feature, model):
    n = (feature.shape[1] - 8) // 2
    if model == "Formulation GP":
        return feature[:, -1:]
    if model in ("QACT", "Weighted trajectory GP", "QC covariate GP"):
        weighted = model != "QC covariate GP"
        sequence = feature[:, 4 + n : 4 + 2 * n] if weighted else feature[:, 4 : 4 + n]
        pieces = [feature[:, int(weighted)], sequence]
        if model != "Weighted trajectory GP":
            pieces.append(feature[:, -4:-1])
        return np.column_stack(pieces)
    if model == "Trajectory GP":
        return np.column_stack([feature[:, 0], feature[:, 4 : 4 + n]])
    return feature[:, [0, 2, 3]]


def fit(x, y, family, z, g, model, config=None, cut=60, shift=0):
    base = z[:, [1 if model in ("QACT", "Weighted trajectory GP") else 0]]
    anchor = x[:, [1 if model in ("QACT", "Weighted trajectory GP") else 0]]
    if model == "Mean":
        return np.tile(y.mean(axis=0), (len(z), 1))
    if model == "Persistence":
        return np.repeat(base, y.shape[1], axis=1)
    if model == "Damped trend":
        horizon = TARGET + shift + 5 - cut
        return base + z[:, [2]] * 25 * (1 - np.exp(-horizon / 25))
    if model == "Formulation GP":
        anchor = np.full_like(anchor, np.mean(y))
        base = np.full_like(base, np.mean(y))
    u, v, _, _ = scale(predictors(x, model), predictors(z, model))
    residual = y - anchor
    if model in ["Ridge", "Extra Trees"]:
        ys, _, ym, yr = scale(residual, residual)
        estimator = (
            Ridge(alpha=1.0)
            if model == "Ridge"
            else ExtraTreesRegressor(
                n_estimators=64, min_samples_leaf=2, random_state=2026
            )
        )
        pred = estimator.fit(u, ys).predict(v)
        pred = np.clip(pred, 1e-8, 1 - 1e-8)
        return base + ym + yr * np.log(pred / (1 - pred))

    amplitude = max(np.ptp(residual), 1e-10)
    length, reg = config

    def k(a, b, fa, fb):
        dist = cdist(a, b) / np.sqrt(a.shape[1])
        q = np.sqrt(3) * dist / length
        covariance = (1 + q) * np.exp(-q)
        if model == "Formulation GP":
            covariance *= 0.35 + 0.65 * (fa[:, None] == fb[None, :])
        return covariance

    matrix = k(u, u, family, family) + reg * np.eye(len(u))
    weight = np.linalg.solve(matrix, residual / amplitude)
    return base + amplitude * k(v, u, g, family) @ weight


def choose(x, y, fam, train, model, cut, shift):
    if model in MODELS[:3] + ["Ridge", "Extra Trees"]:
        return None, []
    scores = []
    for config in GRID:
        errors = []
        for j in train:
            idx = train[train != j]
            pred = fit(
                x[idx], y[idx], fam[idx], x[[j]], fam[[j]], model, config, cut, shift
            )[0]
            errors.append(np.abs(y[j] - pred).mean())
        scores.append((float(np.mean(errors)), config))
    return min(scores)[1], scores


def jplus(low, high, level):

    n = len(low)
    lo = int(np.floor((n + 1) * (1 - level)))
    hi = int(np.ceil((n + 1) * level))
    if lo < 1 or hi > n:
        return np.full(low.shape[1], np.nan), np.full(high.shape[1], np.nan)
    return np.sort(low, axis=0)[lo - 1], np.sort(high, axis=0)[hi - 1]


def explain(x, y, fam, train, j, config):
    n = (x.shape[1] - 8) // 2
    groups = [
        [1],
        list(range(4 + n, 4 + 2 * n)),
        list(range(x.shape[1] - 4, x.shape[1] - 1)),
    ]
    names = ["Early level", "Trajectory shape", "QC summaries"]
    ref = np.median(x[train], axis=0)
    scenarios = np.tile(ref, (8, 1))
    for mask in range(8):
        for i, rawidx in enumerate(groups):
            if mask & (1 << i):
                scenarios[mask, rawidx] = x[j, rawidx]
    pred = fit(
        x[train], y[train], fam[train], scenarios, np.repeat(fam[j], 8), "QACT", config
    )
    values = (pred - scenarios[:, [1]]).mean(axis=1)
    contributions = np.zeros(3)
    for order in permutations(range(3)):
        mask = 0
        for i in order:
            new = mask | (1 << i)
            contributions[i] += (values[new] - values[mask]) / 6
            mask = new
    assert np.isclose(values[0] + contributions.sum(), values[7])
    current = predictors(x[[j]], "QACT")
    train_feature = predictors(x[train], "QACT")
    _, norm, _, _ = scale(train_feature, current)
    n = norm.shape[1] - 4
    colors = [norm[0, 0], norm[0, 1 : 1 + n].mean(), norm[0, -3:].mean()]
    return list(zip(names, contributions, colors, [values[0]] * 3, [values[7]] * 3))


def evaluate(runs, bins, cut, shift=0, stress=False):
    x, y = extract(runs, bins, cut, shift)
    fam = runs.family.to_numpy()
    ids = runs.run.to_numpy()
    idx = np.arange(len(y))
    preds, intervals, splits, tuning, shap, profiles = [], [], [], [], [], []
    for j in idx:
        train = idx[fam != fam[j]] if stress else idx[idx != j]
        _, actual_norm, ym, yr = scale(y[train], y[[j]])
        for model in MODELS:
            config, scores = choose(x, y, fam, train, model, cut, shift)
            prediction = fit(
                x[train],
                y[train],
                fam[train],
                x[[j]],
                fam[[j]],
                model,
                config,
                cut,
                shift,
            )[0]
            for t, actual, pred, a_norm, med, spread in zip(
                TARGET + shift, y[j], prediction, actual_norm[0], ym, yr
            ):
                preds.append(
                    [
                        cut,
                        shift,
                        "Family-out" if stress else "Run-out",
                        ids[j],
                        fam[j],
                        model,
                        t,
                        actual,
                        pred,
                        a_norm,
                        expit((pred - med) / spread),
                        str(config),
                    ]
                )
            if stress or shift or cut != MAIN or model not in ("QACT", "Persistence"):
                continue
            if model == "Persistence":
                errors = []
                for k in train:
                    sub = train[train != k]
                    baseline = fit(x[sub], y[sub], fam[sub], x[[k]], fam[[k]], model)[0]
                    errors.append(np.max(np.abs(y[k] - baseline)))
                errors = np.asarray(errors)[:, None]
                for level in LEVELS:
                    lower, upper = jplus(
                        prediction - errors, prediction + errors, level
                    )
                    for t, a, b, c, d in zip(TARGET, y[j], prediction, lower, upper):
                        intervals.append([ids[j], fam[j], model, t, level, a, b, c, d])
                continue
            for score, candidate in scores:
                tuning.append([ids[j], str(candidate), score, candidate == config])
            for group, value, color, reference, estimate in explain(
                x, y, fam, train, j, config
            ):
                shap.append([ids[j], group, value, color, reference, estimate])
            tr_scaled, te_scaled, center, spread = scale(
                predictors(x[train], model), predictors(x[[j]], model)
            )
            names = (
                ["QC anchor"]
                + [f"QC shape {s}s" for s in range(0, cut, 10)]
                + ["MAD", "Edge", "Symmetry"]
            )
            for rowid, split, values in list(
                zip(ids[train], ["Train"] * len(train), tr_scaled)
            ) + [(ids[j], "Test", te_scaled[0])]:
                profiles.extend(
                    [ids[j], rowid, split, name, a, b, c]
                    for name, a, b, c in zip(names, values, center, spread)
                )
            train_hat = fit(
                x[train],
                y[train],
                fam[train],
                x[train],
                fam[train],
                model,
                config,
                cut,
                shift,
            )
            for k, phat in zip(train, train_hat):
                for t, v, w in zip(TARGET, y[k], phat):
                    splits.append([ids[j], ids[k], "Training", t, v, w])
            low, high = [], []
            for k in train:
                sub = train[train != k]

                cfg, _ = choose(x, y, fam, sub, model, cut, shift)
                p = fit(
                    x[sub],
                    y[sub],
                    fam[sub],
                    x[[k, j]],
                    fam[[k, j]],
                    model,
                    cfg,
                    cut,
                    shift,
                )
                for t, v, w in zip(TARGET, y[k], p[0]):
                    splits.append([ids[j], ids[k], "Inner validation", t, v, w])
                outer_error = np.max(np.abs(y[k] - p[0]))
                low.append(p[1] - outer_error)
                high.append(p[1] + outer_error)
            for level in LEVELS:
                lower, upper = jplus(low, high, level)
                for t, a, b, c, d in zip(TARGET, y[j], prediction, lower, upper):
                    intervals.append([ids[j], fam[j], model, t, level, a, b, c, d])
    return preds, intervals, splits, tuning, shap, profiles


def performance(pred):
    rows = []
    for keys, g in pred.groupby(["cut_s", "shift_s", "protocol", "model"], sort=False):
        d = g.predicted - g.observed
        e = g.pred_scaled - g.obs_scaled
        smape = (
            d.abs() / (g.observed.abs() + g.predicted.abs()).replace(0, np.nan)
        ).fillna(0)
        rows.append(
            [
                *keys,
                g.run.nunique(),
                d.abs().mean(),
                np.sqrt(np.mean(d * d)),
                np.mean(d),
                e.abs().mean(),
                np.sqrt(np.mean(e * e)),
                smape.mean(),
            ]
        )
    return pd.DataFrame(
        rows,
        columns=[
            "cut_s",
            "shift_s",
            "protocol",
            "model",
            "runs",
            "MAE",
            "RMSE",
            "Bias",
            "Scaled_MAE_0_1",
            "Scaled_RMSE_0_1",
            "Half_sMAPE_0_1",
        ],
    )


def learning(runs, bins):
    x, y = extract(runs, bins, MAIN)
    fam = runs.family.to_numpy()
    ids = runs.run.to_numpy()
    rng = np.random.default_rng(42)
    rows = []
    for j in range(len(x)):
        avail = np.delete(np.arange(len(x)), j)
        for size in (4, 8, 12, 16):
            for draw in range(10 if size < 16 else 1):
                sub = rng.choice(avail, size, replace=False)
                pred = fit(
                    x[sub], y[sub], fam[sub], x[[j]], fam[[j]], "QACT", (0.45, 0.45)
                )[0]
                rows.append([ids[j], size, draw, np.abs(y[j] - pred).mean()])
    return pd.DataFrame(rows, columns=["run", "n_train", "draw", "MAE"])
