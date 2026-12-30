import pandas as pd


def top_defects(defect_details):

    required = ["defect_type", "defective_units"]

    if defect_details.empty:
        return pd.DataFrame()

    if not all(column in defect_details.columns for column in required):
        return pd.DataFrame()

    data = defect_details.copy()

    data = data.dropna(subset=["defect_type"])

    data["defect_type"] = (
        data["defect_type"].astype(str).str.strip()
    )

    data = data[data["defect_type"] != ""]

    result = (
        data.groupby("defect_type")["defective_units"]
        .sum()
        .reset_index()
        .sort_values("defective_units", ascending=False)
    )

    return result


def top_defects_by_line(defect_details, batch):

    if defect_details.empty:
        return pd.DataFrame()

    required = ["batch_id", "defect_type", "defective_units"]

    if not all(column in defect_details.columns for column in required):
        return pd.DataFrame()

    data = defect_details.merge(
        batch[["batch_id", "production_line"]],
        on="batch_id",
        how="left"
    )

    data = data.dropna(
        subset=["defect_type", "production_line"]
    )

    result = (
        data.groupby(
            ["production_line", "defect_type"]
        )["defective_units"]
        .sum()
        .reset_index()
        .sort_values("defective_units", ascending=False)
    )

    return result


def top_defects_by_shift(defect_details, batch):

    if defect_details.empty:
        return pd.DataFrame()

    required = ["batch_id", "defect_type", "defective_units"]

    if not all(column in defect_details.columns for column in required):
        return pd.DataFrame()

    data = defect_details.merge(
        batch[["batch_id", "shift"]],
        on="batch_id",
        how="left"
    )

    data = data.dropna(
        subset=["defect_type", "shift"]
    )

    result = (
        data.groupby(
            ["shift", "defect_type"]
        )["defective_units"]
        .sum()
        .reset_index()
        .sort_values("defective_units", ascending=False)
    )

    return result


def machine_patterns(
    batch,
    machine,
    inspection,
    high_defect_threshold=5.0,
    min_repeats=2
):

    parameters = [
        "temperature",
        "rotational_speed",
        "torque",
        "tool_wear"
    ]

    if batch.empty or machine.empty or inspection.empty:
        return pd.DataFrame()

    required = [
        "batch_id",
        "inspected_quantity",
        "defective_units"
    ]

    if not all(column in inspection.columns for column in required):
        return pd.DataFrame()

    available = [
        column for column in parameters
        if column in machine.columns
    ]

    if not available or "batch_id" not in machine.columns:
        return pd.DataFrame()

    machine_summary = machine.groupby("batch_id").agg(
        **{
            column: (column, "mean")
            for column in available
        }
    ).reset_index()

    if "machine_id" in machine.columns:

        machine_ids = (
            machine.groupby("batch_id")["machine_id"]
            .first()
            .reset_index()
        )

        machine_summary = machine_summary.merge(
            machine_ids,
            on="batch_id",
            how="left"
        )

    inspection_summary = (
        inspection.groupby("batch_id")
        .agg(
            inspected_quantity=("inspected_quantity", "sum"),
            defective_units=("defective_units", "sum")
        )
        .reset_index()
    )

    data = batch.merge(
        machine_summary,
        on="batch_id",
        how="inner"
    )

    data = data.merge(
        inspection_summary,
        on="batch_id",
        how="inner"
    )

    data = data[data["inspected_quantity"] > 0].copy()

    if data.empty:
        return pd.DataFrame()

    data["Defect_Rate"] = (
        data["defective_units"] /
        data["inspected_quantity"]
    ) * 100

    high_risk = data[
        data["Defect_Rate"] >= high_defect_threshold
    ].copy()

    if high_risk.empty:
        return pd.DataFrame()

    group_column = (
        "machine_id"
        if "machine_id" in high_risk.columns
        else "production_line"
    )

    patterns = (
        high_risk.groupby(group_column)
        .agg(
            Repeated_Batches=("batch_id", "nunique"),
            Average_Defect_Rate=("Defect_Rate", "mean"),
            Total_Defective_Units=("defective_units", "sum"),
            **{
                column: (column, "mean")
                for column in available
            }
        )
        .reset_index()
    )

    patterns = patterns[
        patterns["Repeated_Batches"] >= min_repeats
    ].copy()

    patterns["Average_Defect_Rate"] = (
        patterns["Average_Defect_Rate"].round(2)
    )

    for column in available:
        patterns[column] = patterns[column].round(2)

    return patterns.sort_values(
        "Average_Defect_Rate",
        ascending=False
    ).reset_index(drop=True)


def supplier_impact(df):

    supplier_column = next(
        (
            column for column in ["supplier_id", "supplier"]
            if column in df.columns
        ),
        None
    )

    if supplier_column is None:
        return pd.DataFrame()

    data = df.copy()

    data = data.dropna(subset=[supplier_column])

    data[supplier_column] = (
        data[supplier_column].astype(str).str.strip()
    )

    data = data[data[supplier_column] != ""]

    if data.empty:
        return pd.DataFrame()

    result = (
        data.groupby(supplier_column)
        .agg(
            Batches=("batch_id", "nunique"),
            Production=("produced_quantity", "sum"),
            Inspected=("inspected_quantity", "sum"),
            Defects=("defective_units", "sum"),
            Scrap=("scrap_quantity", "sum"),
            Rework=("rework_quantity", "sum")
        )
        .reset_index()
    )

    result["Defect_Rate"] = (
        result["Defects"] /
        result["Inspected"].replace(0, float("nan"))
    ) * 100

    result["Scrap_Percent"] = (
        result["Scrap"] /
        result["Production"].replace(0, float("nan"))
    ) * 100

    result["Rework_Rate"] = (
        result["Rework"] /
        result["Inspected"].replace(0, float("nan"))
    ) * 100

    return result.fillna(0).sort_values(
        "Defect_Rate",
        ascending=False
    ).reset_index(drop=True)
