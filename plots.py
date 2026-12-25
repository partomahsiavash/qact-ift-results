import os
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from scipy.cluster.hierarchy import linkage, dendrogram
from scipy.spatial.distance import pdist

COLORS = {"GO": "#225985", "TiO2": "#B15C30", "GO-TiO2": "#16816F"}
DISPLAY = {"QACT": "QACT", "TiO2": "TiO₂", "GO-TiO2": "GO–TiO₂"}


def render(tables, output):
    directory = output / "figures"
    directory.mkdir(exist_ok=True)
    if os.getenv("QACT_FONT_PATH"):
        font_manager.fontManager.addfont(os.environ["QACT_FONT_PATH"])
    fonts = {font.name for font in font_manager.fontManager.ttflist}
    serif = "Times New Roman" if "Times New Roman" in fonts else "Liberation Serif"
    plt.rcParams.update(
        {
            "font.family": serif,
            "font.size": 11,
            "axes.grid": True,
            "grid.alpha": 0.19,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "legend.frameon": False,
            "svg.fonttype": "path",
            "axes.labelcolor": "#233B50",
            "text.color": "#233B50",
        }
    )
    (directory / "font_used.txt").write_text(serif, encoding="utf-8")

    def save(fig, name):
        fig.savefig(directory / (name + ".svg"), bbox_inches="tight")
        fig.savefig(
            directory / (name + ".jpg"),
            dpi=600,
            bbox_inches="tight",
            pil_kwargs={"quality": 94},
        )
        plt.close(fig)

    runs = tables["Runs"]
    bins = (
        tables["Time_Blocks"]
        .query("t % 10 == 0")
        .merge(runs[["run", "family", "dose_label"]], on="run")
    )
    out = tables["Predictions"]
    primary = out.query("cut_s==60 and shift_s==0 and protocol=='Run-out'")
    qact = primary[primary.model.eq("QACT")]
    qrun = (
        qact.groupby(["run", "family"])[["observed", "predicted"]].mean().reset_index()
    )
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.8), sharey=True, layout="constrained")
    for ax, (family, g) in zip(axes, bins.groupby("family")):
        ax.axvspan(0, 60, color="#CFDFEC", alpha=0.6)
        ax.axvspan(120, 150, color="#F4DFBF", alpha=0.6)
        for label, trace in g.groupby("dose_label"):
            ax.plot(trace.t + 5, trace["median"], label=label, lw=1)
        ax.legend(title="Folder label", fontsize=8, ncol=2)
        ax.set(
            title=DISPLAY.get(family, family),
            xlabel="Time from first accepted frame (s)",
        )
    axes[0].set_ylabel("Calibrated tension (mN/m)")
    save(fig, "01_recorded_time_series")

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), layout="constrained")
    groups = list(qrun.groupby("family"))
    axes[0].boxplot(
        [g.observed for _, g in groups],
        tick_labels=[DISPLAY.get(f, f) for f, g in groups],
        showfliers=False,
    )
    for i, (family, g) in enumerate(groups, 1):
        axes[0].scatter(
            i + np.linspace(-0.08, 0.08, len(g)),
            g.observed,
            color=COLORS[family],
            zorder=4,
        )
        axes[1].hist(
            g.observed,
            bins=np.linspace(qrun.observed.min() - 1, qrun.observed.max() + 1, 9),
            histtype="step",
            lw=1.6,
            color=COLORS[family],
            label=DISPLAY.get(family, family),
        )
    axes[0].set(
        ylabel="Mean target-block tension (mN/m)", title="Distribution across runs"
    )
    axes[1].set(
        xlabel="Mean target-block tension (mN/m)",
        ylabel="Run count",
        title="Run-level histogram",
    )
    axes[1].legend()
    save(fig, "02_boxplot_histogram")

    fig, axes = plt.subplots(
        1, 3, figsize=(10, 3.5), sharex=True, sharey=True, layout="constrained"
    )
    split = tables["Train_Validation"].merge(runs[["run", "family"]], on="run")
    for ax, title, g in zip(
        axes,
        ["Training", "Inner validation", "Outer test"],
        [
            split.query("split=='Training'"),
            split.query("split=='Inner validation'"),
            qact,
        ],
    ):
        ax.axline((0, 0), slope=1, c="#65747B", ls="--", lw=1)
        for family, pts in g.groupby("family"):
            ax.scatter(
                pts.observed,
                pts.predicted,
                c=COLORS[family],
                alpha=0.72 if title == "Outer test" else 0.17,
                s=14,
                label=DISPLAY.get(family, family),
            )
        ax.set(title=title, xlabel="Observed (mN/m)", xlim=(48, 94), ylim=(48, 94))
    axes[0].set_ylabel("Predicted (mN/m)")
    axes[2].legend(loc="upper left", fontsize=8)
    save(fig, "03_training_validation_test")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), layout="constrained")
    lc = tables["Learning_Curve"].groupby(["run", "n_train"]).MAE.mean().unstack()
    axes[0].plot(lc.columns, lc.mean(), "o-", color="#225985")
    axes[0].fill_between(
        lc.columns, lc.quantile(0.25), lc.quantile(0.75), alpha=0.2, color="#225985"
    )
    axes[0].set(
        xlabel="Number of training runs",
        ylabel="Held-out MAE (mN/m)",
        title="Learning curve with fixed settings",
        xticks=lc.columns,
    )
    perf = tables["Main_Metrics"].sort_values("MAE", ascending=False)
    axes[1].barh(
        perf.model,
        perf.MAE,
        color=["#16816F" if m == "QACT" else "#8AA4B5" for m in perf.model],
    )
    axes[1].set(xlabel="Held-out MAE (mN/m)", title="Forecast benchmark at 60 s")
    save(fig, "04_learning_curve_and_benchmark")

    validation = tables["Tuning"].groupby("config").inner_mae.mean().reset_index()
    from ast import literal_eval

    validation[["length", "regularization"]] = pd.DataFrame(
        validation.config.map(literal_eval).tolist()
    )
    grid = validation.pivot(
        index="regularization", columns="length", values="inner_mae"
    )
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 3.7), layout="constrained")
    mat = axes[0].imshow(grid, aspect="auto", cmap="Blues")
    for i in range(len(grid)):
        for j in range(len(grid.columns)):
            axes[0].text(
                j,
                i,
                f"{grid.iloc[i,j]:.2f}",
                ha="center",
                va="center",
                color=(
                    "white" if grid.iloc[i, j] > grid.to_numpy().mean() else "#233B50"
                ),
            )
    axes[0].set(
        title="Inner validation loss",
        xlabel="Matérn length scale",
        ylabel="Regularization",
        xticks=range(len(grid.columns)),
        xticklabels=grid.columns,
        yticks=range(len(grid)),
        yticklabels=grid.index,
    )
    fig.colorbar(mat, ax=axes[0], label="MAE (mN/m)")
    for name in ["Persistence", "Summary GP", "Trajectory GP", "QACT"]:
        data = (
            tables["All_Metrics"]
            .query("shift_s==0 and protocol=='Run-out' and model==@name")
            .sort_values("cut_s")
        )
        axes[1].plot(data.cut_s, data.MAE, "o-", label=name)
    axes[1].set(
        xlabel="Available record length (s)",
        ylabel="Held-out MAE (mN/m)",
        title="Early measurement sensitivity",
        xticks=[30, 60, 90],
    )
    axes[1].legend(fontsize=8)
    save(fig, "05_loss_and_prefix_sensitivity")

    cal = tables["Calibration"].query("model=='QACT'")
    base_cal = tables["Calibration"].query("model=='Persistence'")
    sel = tables["Width_Retention"]
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 3.6), layout="constrained")
    axes[0].plot([0.5, 1.0], [0.5, 1.0], "--", color="#777", label="Identity reference")
    axes[0].plot(
        cal.level,
        cal.whole_window_coverage,
        "o-",
        label="All three blocks",
        color="#16816F",
    )
    axes[0].plot(
        cal.level, cal.point_coverage, "s-", label="Individual blocks", color="#225985"
    )
    axes[0].plot(
        base_cal.level,
        base_cal.whole_window_coverage,
        "D:",
        label="Persistence, all blocks",
        color="#B15C30",
    )
    axes[0].set(
        xlabel="Quantile parameter 1 − α",
        ylabel="Empirical coverage",
        title="Held-out interval calibration",
        ylim=(0.25, 1.02),
    )
    axes[0].legend(fontsize=8)
    axes[1].plot(sel.retention, sel.QACT_MAE, "o-", ms=3, label="QACT", color="#16816F")
    axes[1].plot(
        sel.retention,
        sel.Persistence_MAE,
        "s-",
        ms=3,
        label="Persistence",
        color="#225985",
    )
    axes[1].set(
        xlabel="Fraction retained by interval width",
        ylabel="MAE (mN/m)",
        title="Retrospective error–retention",
    )
    axes[1].legend(fontsize=8)
    save(fig, "06_calibration_and_retention")

    fig, axes = plt.subplots(
        1, 3, figsize=(10.5, 3.7), sharey=True, layout="constrained"
    )
    interval = tables["Intervals"].query("model=='QACT'")
    for ax, family in zip(axes, sorted(COLORS)):
        choices = interval[interval.family.eq(family)].groupby("run")["observed"].mean()
        example = (
            (choices - choices.median()).abs().idxmin()
            if family != "GO-TiO2"
            else "GO-TiO2/0.3"
        )
        band = interval[interval.run.eq(example)]
        for level, alpha in [(0.9, 0.15), (0.8, 0.19), (0.65, 0.23)]:
            data = band[band.level.eq(level)]
            ax.fill_between(
                data.block_s + 5,
                data.lower,
                data.upper,
                color="#225985",
                alpha=alpha,
                label=f"{level:.0%} level",
            )
        ax.plot(data.block_s + 5, data.predicted, "o-", color="#225985", label="QACT")
        ax.plot(
            data.block_s + 5, data.observed, "x-", color="#B15C30", label="Observed"
        )
        ax.set(
            title=example, xlabel="Target block midpoint (s)", xticks=[125, 135, 145]
        )
    axes[0].set_ylabel("Tension (mN/m)")
    axes[-1].legend(fontsize=8, loc="best")
    save(fig, "07_probabilistic_forecast_fan")

    sh = tables["Shapley"]
    names = list(sh.group.unique())
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), layout="constrained")
    for i, (name, g) in enumerate(sh.groupby("group", sort=False)):

        x = g.contribution.to_numpy()
        cell = np.floor(x / max(np.ptp(x) / 14, 0.05))
        lane = pd.Series(cell).groupby(cell).cumcount().to_numpy()
        jitter = ((lane + 1) // 2) * np.where(lane % 2, -1, 1) * 0.07
        scat = axes[0].scatter(
            x,
            i + jitter,
            c=g.scaled_color,
            cmap="coolwarm",
            vmin=0,
            vmax=1,
            s=22,
            edgecolors="white",
            linewidths=0.3,
        )
    axes[0].set(
        yticks=range(len(names)),
        yticklabels=names,
        xlabel="Contribution (mN/m)",
        title="Held-out grouped Shapley values",
    )
    axes[0].axvline(0, color="#777", lw=1)
    fig.colorbar(scat, ax=axes[0], label="Fold-scaled feature group")
    case = sh[sh.run.eq("GO-TiO2/0.3")]
    value = np.r_[case.reference.iloc[0], case.contribution]
    cum = np.r_[0, np.cumsum(value)]
    axes[1].bar(
        np.arange(4),
        value,
        bottom=cum[:-1],
        color=np.where(value >= 0, "#16816F", "#B15C30"),
    )
    axes[1].bar(4, cum[-1], color="#225985")
    axes[1].set(
        xticks=range(5),
        xticklabels=["Baseline", "Level", "Shape", "QC", "Final"],
        ylabel="Correction to persistence (mN/m)",
        title="GO–TiO₂ 0.3 forecast explanation",
    )
    axes[1].axhline(0, color="#777", lw=1)
    save(fig, "08_shapley_beeswarm_and_waterfall")

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), layout="constrained")
    stress = tables["All_Metrics"].query("protocol=='Family-out'").set_index("model")
    for name in stress.index:
        row = perf[perf.model.eq(name)].iloc[0]
        axes[0].plot([0, 1], [row.MAE, stress.loc[name, "MAE"]], marker="o", label=name)
    axes[0].set(
        xticks=[0, 1],
        xticklabels=["Run held out", "Family held out"],
        ylabel="MAE (mN/m)",
        title="Transfer stress test",
    )
    axes[0].legend(fontsize=8)
    paired = (
        tables["Run_Errors"]
        .merge(runs[["run", "family"]], on="run")
        .sort_values("QACT_minus_Persistence")
    )
    axes[1].barh(
        paired.run, paired.QACT_minus_Persistence, color=paired.family.map(COLORS)
    )
    axes[1].axvline(0, color="#555", lw=1)
    axes[1].tick_params(axis="y", labelsize=8)
    axes[1].set(
        xlabel="QACT minus persistence MAE (mN/m)", title="Paired differences by run"
    )
    save(fig, "09_family_transfer_and_paired_errors")

    data = bins.query("0 <= t < 60").pivot(index="run", columns="t", values="median")
    centered = data.sub(data.iloc[:, -3:].median(axis=1), axis=0)
    tree = linkage(pdist(centered.to_numpy()), method="average")
    fig, axes = plt.subplots(
        1,
        2,
        figsize=(9, 4.7),
        layout="constrained",
        gridspec_kw={"width_ratios": [1, 1.45]},
    )
    branch = dendrogram(
        tree,
        orientation="left",
        ax=axes[0],
        no_labels=True,
        color_threshold=0,
        above_threshold_color="#225985",
    )
    ordered = centered.iloc[branch["leaves"]]
    matrix = axes[1].imshow(ordered, aspect="auto", origin="lower", cmap="RdBu_r")
    axes[1].set(
        xticks=range(len(data.columns)),
        xticklabels=[f"{t+5}" for t in data.columns],
        yticks=range(len(ordered)),
        yticklabels=ordered.index,
        xlabel="Early block midpoint (s)",
        title="Early trajectory after centering",
    )
    axes[1].tick_params(axis="y", labelsize=8)
    axes[0].set(xlabel="Euclidean distance", title="Exploratory hierarchy")
    fig.colorbar(matrix, ax=axes[1], label="Deviation from early anchor (mN/m)")
    save(fig, "10_hierarchical_trajectory_heatmap")
