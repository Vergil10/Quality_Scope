import pandas as pd
import warnings

from pathlib import Path


def load_csv(path):

    file_path = Path(path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"CSV file not found: {file_path.name}"
        )

    if file_path.stat().st_size == 0:
        raise ValueError(
            f"CSV file is empty: {file_path.name}"
        )

    df = pd.read_csv(file_path)

    if df.empty:
        raise ValueError(
            f"CSV contains no records: {file_path.name}"
        )

    df.columns = (
        df.columns
        .astype(str)
        .str.strip()
        .str.lower()
        .str.replace(" ", "_")
    )

    return df


def add_missing_columns(df, defaults, dataset_name):

    for column, default_value in defaults.items():

        if column not in df.columns:

            df[column] = default_value

            warnings.warn(
                f"{dataset_name}: Missing column '{column}'. "
                f"Using default value: {default_value}"
            )

    return df


def prepare_batch_ids(batch, machine, inspection):

    if "batch_id" not in batch.columns:

        if (
            "batch_id" in machine.columns
            and len(machine) == len(batch)
        ):

            batch["batch_id"] = (
                machine["batch_id"].reset_index(drop=True)
            )

        elif (
            "batch_id" in inspection.columns
            and len(inspection) == len(batch)
        ):

            batch["batch_id"] = (
                inspection["batch_id"].reset_index(drop=True)
            )

        else:

            batch["batch_id"] = [
                f"BATCH_{i + 1:06d}"
                for i in range(len(batch))
            ]

            warnings.warn(
                "Batch IDs were generated because no matching "
                "batch_id column was available."
            )

    if "batch_id" not in machine.columns:

        if len(machine) == len(batch):

            machine["batch_id"] = (
                batch["batch_id"].reset_index(drop=True)
            )

            warnings.warn(
                "Machine records matched to batches by row position."
            )

        else:

            machine["batch_id"] = [
                f"UNMATCHED_MACHINE_{i + 1}"
                for i in range(len(machine))
            ]

            warnings.warn(
                "Machine batch IDs could not be matched. "
                "Machine records will not be linked to batches."
            )

    if "batch_id" not in inspection.columns:

        if len(inspection) == len(batch):

            inspection["batch_id"] = (
                batch["batch_id"].reset_index(drop=True)
            )

            warnings.warn(
                "Inspection records matched to batches by row position."
            )

        else:

            inspection["batch_id"] = [
                f"UNMATCHED_INSPECTION_{i + 1}"
                for i in range(len(inspection))
            ]

            warnings.warn(
                "Inspection batch IDs could not be matched. "
                "Inspection records will not be linked to batches."
            )

    return batch, machine, inspection


def validate_data(batch, machine, inspection):

    batch_defaults = {
        "production_line": "Unknown",
        "shift": "Unknown",
        "operator": "Unknown",
        "product_sku": "Unknown",
        "produced_quantity": 0
    }

    machine_defaults = {
        "temperature": 0,
        "rotational_speed": 0,
        "torque": 0,
        "tool_wear": 0
    }

    inspection_defaults = {
        "inspected_quantity": 0,
        "first_pass_units": 0,
        "defective_units": 0,
        "scrap_quantity": 0,
        "rework_quantity": 0
    }

    batch = add_missing_columns(
        batch,
        batch_defaults,
        "Batch dataset"
    )

    machine = add_missing_columns(
        machine,
        machine_defaults,
        "Machine dataset"
    )

    inspection = add_missing_columns(
        inspection,
        inspection_defaults,
        "Inspection dataset"
    )

    batch, machine, inspection = prepare_batch_ids(
        batch,
        machine,
        inspection
    )

    numeric_columns = {
        "batch": ["produced_quantity"],
        "machine": [
            "temperature",
            "rotational_speed",
            "torque",
            "tool_wear"
        ],
        "inspection": [
            "inspected_quantity",
            "first_pass_units",
            "defective_units",
            "scrap_quantity",
            "rework_quantity"
        ]
    }

    for column in numeric_columns["batch"]:

        batch[column] = pd.to_numeric(
            batch[column],
            errors="coerce"
        ).fillna(0)

    for column in numeric_columns["machine"]:

        machine[column] = pd.to_numeric(
            machine[column],
            errors="coerce"
        ).fillna(0)

    for column in numeric_columns["inspection"]:

        inspection[column] = pd.to_numeric(
            inspection[column],
            errors="coerce"
        ).fillna(0)

    return batch, machine, inspection


def combine_datasets(batch, machine, inspection):

    batch, machine, inspection = validate_data(
        batch,
        machine,
        inspection
    )

    machine_columns = [
        "temperature",
        "rotational_speed",
        "torque",
        "tool_wear"
    ]

    machine_summary = (
        machine.groupby("batch_id")[machine_columns]
        .mean()
        .reset_index()
    )

    machine_count = (
        machine.groupby("batch_id")
        .size()
        .reset_index(name="machine_event_count")
    )

    machine_summary = machine_summary.merge(
        machine_count,
        on="batch_id",
        how="left"
    )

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

    inspection_columns = [
        "inspected_quantity",
        "first_pass_units",
        "defective_units",
        "scrap_quantity",
        "rework_quantity"
    ]

    inspection_summary = (
        inspection.groupby("batch_id")[inspection_columns]
        .sum()
        .reset_index()
    )

    for column in ["defect_type", "supplier_id"]:

        if (
            column in inspection.columns
            and column not in batch.columns
        ):

            extra = (
                inspection.groupby("batch_id")[column]
                .first()
                .reset_index()
            )

            inspection_summary = inspection_summary.merge(
                extra,
                on="batch_id",
                how="left"
            )

    combined = batch.merge(
        machine_summary,
        on="batch_id",
        how="left"
    )

    combined = combined.merge(
        inspection_summary,
        on="batch_id",
        how="left"
    )

    fill_columns = [
        "temperature",
        "rotational_speed",
        "torque",
        "tool_wear",
        "machine_event_count",
        "inspected_quantity",
        "first_pass_units",
        "defective_units",
        "scrap_quantity",
        "rework_quantity"
    ]

    for column in fill_columns:

        if column in combined.columns:
            combined[column] = combined[column].fillna(0)

    if "production_date" in combined.columns:

        combined["production_date"] = pd.to_datetime(
            combined["production_date"],
            errors="coerce"
        )

    return combined


def load_optional_csv(path):

    file_path = Path(path)

    if not file_path.exists():
        return pd.DataFrame()

    if file_path.stat().st_size == 0:
        return pd.DataFrame()

    try:

        df = pd.read_csv(file_path)

        if df.empty:
            return pd.DataFrame()

        df.columns = (
            df.columns
            .astype(str)
            .str.strip()
            .str.lower()
            .str.replace(" ", "_")
        )

        return df

    except Exception:

        warnings.warn(
            f"Could not read optional file: {file_path.name}"
        )

        return pd.DataFrame()
