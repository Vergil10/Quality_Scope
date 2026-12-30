import sqlite3
from pathlib import Path
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "database" / "qualityscope.db"


def get_connection():

    DB_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    return sqlite3.connect(DB_PATH)


def save_data_mart(df):

    connection = get_connection()

    try:

        dimensions = {
            "dim_line": ("production_line", "line_id"),
            "dim_shift": ("shift", "shift_id"),
            "dim_operator": ("operator", "operator_id"),
            "dim_product": ("product_sku", "product_id")
        }

        fact = df.copy()

        for table, (column, key) in dimensions.items():

            dimension = (
                df[[column]]
                .drop_duplicates()
                .reset_index(drop=True)
            )

            dimension.insert(
                0,
                key,
                range(1, len(dimension) + 1)
            )

            dimension.to_sql(
                table,
                connection,
                if_exists="replace",
                index=False
            )

            mapping = dict(
                zip(dimension[column], dimension[key])
            )

            fact[key] = fact[column].map(mapping)

        fact.to_sql(
            "fact_batch_quality",
            connection,
            if_exists="replace",
            index=False
        )

    finally:

        connection.close()


def save_analysis_results(results):

    connection = get_connection()

    table_mapping = {
        "data": "final_quality_data",
        "shift_board": "sql_shift_quality",
        "weekly": "sql_weekly_performance",
        "top_defects": "sql_top_defects",
        "defects_by_line": "sql_defects_by_line",
        "defects_by_shift": "sql_defects_by_shift",
        "machine_patterns": "sql_machine_patterns",
        "supplier_impact": "sql_supplier_impact",
        "correlations": "sql_parameter_correlations",
        "abnormal_runs": "sql_abnormal_runs",
        "recommendations": "sql_preventive_recommendations",
        "improvement": "sql_improvement_tracking"
    }

    try:

        for result_key, table_name in table_mapping.items():

            dataframe = results.get(result_key)

            if isinstance(dataframe, pd.DataFrame):

                dataframe.to_sql(
                    table_name,
                    connection,
                    if_exists="replace",
                    index=False
                )

        summary = results.get("summary", {})

        if isinstance(summary, dict):

            summary_df = pd.DataFrame(
                list(summary.items()),
                columns=["Metric", "Value"]
            )

            summary_df.to_sql(
                "sql_executive_summary",
                connection,
                if_exists="replace",
                index=False
            )

        print("All analytical outputs saved to SQL.")

    finally:

        connection.close()


def save_gui_output(table_name, dataframe):

    if not isinstance(dataframe, pd.DataFrame):
        return

    allowed_characters = (
        "abcdefghijklmnopqrstuvwxyz"
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        "0123456789_"
    )

    if not table_name or not all(
        char in allowed_characters
        for char in table_name
    ):
        raise ValueError("Invalid SQL table name.")

    connection = get_connection()

    try:

        dataframe.to_sql(
            table_name,
            connection,
            if_exists="replace",
            index=False
        )

    finally:

        connection.close()
