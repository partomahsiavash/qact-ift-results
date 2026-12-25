import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from model import audit, aggregate, evaluate, performance, learning, scale

ROOT = Path(__file__).resolve().parent


def run(input_zip, output):
    output.mkdir(parents=True, exist_ok=True)
    runs, frames, inventory, columns = audit(input_zip)
    bins = pd.concat(
        [aggregate(frames), aggregate(frames, offset=5)], ignore_index=True
    )
    jobs = [
        (30, 0, False),
        (60, 0, False),
        (90, 0, False),
        (60, 5, False),
        (60, 0, True),
    ]
    records = [[] for _ in range(6)]
    for cut, shift, stress in jobs:
        print(
            f"Evaluate cutoff {cut}s, shifted target {shift}s, family holdout {stress}",
            flush=True,
        )
        for all_rows, job_rows in zip(
            records, evaluate(runs, bins, cut, shift, stress)
        ):
            all_rows.extend(job_rows)
    descriptors = [
        (
            "Predictions",
            "cut_s shift_s protocol run family model block_s observed predicted obs_scaled pred_scaled config",
        ),
        ("Intervals", "run family model block_s level observed predicted lower upper"),
        ("Train_Validation", "test_run run split block_s observed predicted"),
        ("Tuning", "test_run config inner_mae selected"),
        ("Shapley", "run group contribution scaled_color reference correction"),
        (
            "Fold_Normalization",
            "test_run run split feature scaled train_median train_iqr",
        ),
    ]
    tables = {
        key: pd.DataFrame(rows, columns=cols.split())
        for (key, cols), rows in zip(descriptors, records)
    }
    mae = performance(tables["Predictions"])
    interval = tables["Intervals"]
    interval["covered"] = interval.observed.between(interval.lower, interval.upper)
    interval["width"] = interval.upper - interval.lower
    cal = (
        interval.groupby(["model", "level", "run"])
        .agg(
            all_blocks=("covered", "all"),
            block_coverage=("covered", "mean"),
            width=("width", "mean"),
        )
        .reset_index()
    )
    cal = (
        cal.groupby(["model", "level"])
        .agg(
            n_runs=("run", "size"),
            whole_window_coverage=("all_blocks", "mean"),
            point_coverage=("block_coverage", "mean"),
            mean_width=("width", "mean"),
        )
        .reset_index()
    )
    primary = (
        tables["Predictions"]
        .query("cut_s==60 and shift_s==0 and protocol=='Run-out'")
        .copy()
    )
    primary["absolute_error"] = (primary.observed - primary.predicted).abs()
    paired = primary.pivot_table(
        index="run", columns="model", values="absolute_error"
    ).reset_index()
    paired["QACT_minus_Persistence"] = paired.QACT - paired.Persistence
    select = (
        interval.query("level==0.80 and model=='QACT'")
        .groupby("run")
        .width.mean()
        .to_frame()
        .join(paired.set_index("run")[["QACT", "Persistence"]])
        .sort_values("width")
    )
    selective = pd.DataFrame(
        [
            [
                n,
                n / len(select),
                select.iloc[:n].QACT.mean(),
                select.iloc[:n].Persistence.mean(),
                select.iloc[n - 1].width,
            ]
            for n in range(1, len(select) + 1)
        ],
        columns=[
            "retained_runs",
            "retention",
            "QACT_MAE",
            "Persistence_MAE",
            "max_interval_width",
        ],
    )
    by_family = pd.concat(
        [
            performance(group).assign(family=family)
            for family, group in tables["Predictions"].groupby("family")
        ],
        ignore_index=True,
    )
    numeric = frames.select_dtypes(include="number").columns.difference(["warning"])
    features = frames[numeric].to_numpy()
    scaled, _, center, spread = scale(features, features[:1])
    descriptive = pd.DataFrame(scaled, columns=numeric).assign(
        run=frames.run.to_numpy()
    )
    descriptive.to_csv(
        output / "Descriptive_Normalized_Frames.csv.gz", index=False, compression="gzip"
    )
    descriptive_scale = pd.DataFrame(
        {"column": numeric, "median": center, "iqr_or_fallback": spread}
    )
    primary_tables = {
        "Main_Metrics": mae.query("cut_s==60 and shift_s==0 and protocol=='Run-out'"),
        "All_Metrics": mae,
        "Family_Metrics": by_family,
        "Descriptive_Scale": descriptive_scale,
        "Runs": runs,
        "Column_Audit": columns,
        "Archive_Inventory": inventory,
        "Time_Blocks": bins,
        "Calibration": cal,
        "Run_Errors": paired,
        "Width_Retention": selective,
        "Learning_Curve": learning(runs, bins),
    }
    tables = {**primary_tables, **tables}
    for name, table in tables.items():
        table.to_csv(output / (name + ".csv"), index=False)
    frames.to_csv(output / "Accepted_Frames.csv.gz", index=False, compression="gzip")
    export(tables, output / "QACT_Results.xlsx")
    from plots import render

    render(tables, output)
    print(primary_tables["Main_Metrics"].to_string(index=False), flush=True)


def export(tables, path):
    with pd.ExcelWriter(path, engine="xlsxwriter") as writer:
        book = writer.book
        header = book.add_format(
            {
                "font_name": "Times New Roman",
                "bold": True,
                "bg_color": "#233B50",
                "font_color": "white",
            }
        )
        body = book.add_format({"font_name": "Times New Roman"})
        number = book.add_format(
            {"font_name": "Times New Roman", "num_format": "0.0000"}
        )
        for name, df in tables.items():
            df.to_excel(writer, index=False, sheet_name=name)
            sheet = writer.sheets[name]
            sheet.freeze_panes(1, 1)
            sheet.autofilter(0, 0, len(df), len(df.columns) - 1)
            for i, column in enumerate(df):
                sheet.write(0, i, column, header)
                width = max(
                    len(column) + 3,
                    min(57, int(df[column].astype(str).str.len().max()) + 2),
                )
                sheet.set_column(
                    i, i, width, number if df[column].dtype.kind == "f" else body
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run the full benchmark and export workbook and figures."
    )
    parser.add_argument("--input", type=Path, default=ROOT / "input" / "ift.zip")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    run(args.input, args.output)
