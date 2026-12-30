import pandas as pd


def safe_divide(a, b):

    return a / b if b else 0


def calculate_kpis(df):

    df = df.copy()

    df["FPY"] = (
        df["first_pass_units"]
        / df["inspected_quantity"].replace(0, float("nan"))
    ) * 100

    df["Defect_PPM"] = (
        df["defective_units"]
        / df["inspected_quantity"].replace(0, float("nan"))
    ) * 1_000_000

    df["Scrap_Percent"] = (
        df["scrap_quantity"]
        / df["produced_quantity"].replace(0, float("nan"))
    ) * 100

    df["Rework_Rate"] = (
        df["rework_quantity"]
        / df["inspected_quantity"].replace(0, float("nan"))
    ) * 100

    df = df.fillna(0)

    df["Defect_Rate"] = (
        df["defective_units"]
        / df["inspected_quantity"].replace(0, float("nan"))
    ).fillna(0)

    return df


def overall_summary(df):

    produced = df["produced_quantity"].sum()
    inspected = df["inspected_quantity"].sum()

    return {
        "Total Production": produced,

        "FPY": safe_divide(
            df["first_pass_units"].sum(), inspected
        ) * 100,

        "Defect PPM": safe_divide(
            df["defective_units"].sum(), inspected
        ) * 1_000_000,

        "Scrap %": safe_divide(
            df["scrap_quantity"].sum(), produced
        ) * 100,

        "Rework Rate": safe_divide(
            df["rework_quantity"].sum(), inspected
        ) * 100
    }


def shift_quality_board(df):

    return df.groupby(
        ["production_line", "shift"]
    ).agg(
        Production=("produced_quantity", "sum"),
        Inspected=("inspected_quantity", "sum"),
        First_Pass=("first_pass_units", "sum"),
        Defects=("defective_units", "sum"),
        Scrap=("scrap_quantity", "sum"),
        Rework=("rework_quantity", "sum")
    ).reset_index()


def weekly_kpis(df):

    if df.empty or "production_date" not in df.columns:
        return pd.DataFrame()

    data = df.copy()

    data["production_date"] = pd.to_datetime(
        data["production_date"],
        errors="coerce"
    )

    data = data.dropna(subset=["production_date"])

    if data.empty:
        return pd.DataFrame()

    data["Week_Start"] = (
        data["production_date"]
        .dt.to_period("W")
        .apply(lambda period: period.start_time)
    )

    weekly = data.groupby("Week_Start").agg(
        Production=("produced_quantity", "sum"),
        Inspected=("inspected_quantity", "sum"),
        First_Pass=("first_pass_units", "sum"),
        Defects=("defective_units", "sum"),
        Scrap=("scrap_quantity", "sum"),
        Rework=("rework_quantity", "sum")
    ).reset_index()

    weekly["FPY"] = (
        weekly["First_Pass"] /
        weekly["Inspected"].replace(0, float("nan"))
    ) * 100

    weekly["Defect_PPM"] = (
        weekly["Defects"] /
        weekly["Inspected"].replace(0, float("nan"))
    ) * 1_000_000

    weekly["Scrap_Percent"] = (
        weekly["Scrap"] /
        weekly["Production"].replace(0, float("nan"))
    ) * 100

    weekly["Rework_Rate"] = (
        weekly["Rework"] /
        weekly["Inspected"].replace(0, float("nan"))
    ) * 100

    weekly["Quality_Loss_Units"] = (
        weekly["Scrap"] + weekly["Rework"]
    )

    return weekly.fillna(0).sort_values(
        "Week_Start"
    ).reset_index(drop=True)
