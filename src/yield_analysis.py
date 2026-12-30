import pandas as pd


PARAMETERS = [
    "temperature",
    "rotational_speed",
    "torque",
    "tool_wear"
]


def get_defect_rate(df):

    if {
        "defective_units",
        "inspected_quantity"
    }.issubset(df.columns):

        inspected = pd.to_numeric(
            df["inspected_quantity"],
            errors="coerce"
        )

        defective = pd.to_numeric(
            df["defective_units"],
            errors="coerce"
        )

        return (
            defective / inspected.replace(0, float("nan"))
        ) * 100

    if "Defect_Rate" in df.columns:

        rate = pd.to_numeric(
            df["Defect_Rate"],
            errors="coerce"
        )

        if rate.dropna().empty:
            return rate

        if rate.dropna().max() <= 1:
            rate = rate * 100

        return rate

    return pd.Series(float("nan"), index=df.index)


def parameter_correlations(df):

    if df.empty:
        return pd.DataFrame()

    available = [
        parameter
        for parameter in PARAMETERS
        if parameter in df.columns
    ]

    if not available:
        return pd.DataFrame()

    data = df[available].copy()

    data["Defect_Rate_Percent"] = get_defect_rate(df)

    results = []

    for parameter in available:

        pair = data[
            [parameter, "Defect_Rate_Percent"]
        ].apply(pd.to_numeric, errors="coerce").dropna()

        if len(pair) < 3:
            continue

        if pair[parameter].nunique() < 2:
            continue

        if pair["Defect_Rate_Percent"].nunique() < 2:
            continue

        pearson = pair[parameter].corr(
            pair["Defect_Rate_Percent"],
            method="pearson"
        )

        spearman = pair[parameter].corr(
            pair["Defect_Rate_Percent"],
            method="spearman"
        )

        if pd.isna(pearson):
            continue

        strength = (
            "Strong" if abs(pearson) >= 0.7
            else "Moderate" if abs(pearson) >= 0.4
            else "Weak"
        )

        relationship = (
            "Positive" if pearson > 0
            else "Negative" if pearson < 0
            else "No Relationship"
        )

        results.append({
            "Parameter": parameter,
            "Pearson_Correlation": round(pearson, 3),
            "Spearman_Correlation": round(spearman, 3),
            "Relationship": relationship,
            "Strength": strength,
            "Sample_Size": len(pair)
        })

    return (
        pd.DataFrame(results).sort_values(
            "Pearson_Correlation",
            key=lambda values: values.abs(),
            ascending=False
        ).reset_index(drop=True)
        if results
        else pd.DataFrame()
    )


def detect_abnormal_runs(
    df,
    warning_defect_rate=5.0,
    critical_defect_rate=10.0
):

    if df.empty:
        return pd.DataFrame()

    results = df.copy()

    available = [
        parameter
        for parameter in PARAMETERS
        if parameter in results.columns
    ]

    if not available:
        return pd.DataFrame()

    for parameter in available:

        results[parameter] = pd.to_numeric(
            results[parameter],
            errors="coerce"
        )

    results["Defect_Rate_Percent"] = get_defect_rate(results)

    results["Abnormal_Parameters"] = ""
    results["Risk_Level"] = "Normal"
    results["Escalation_Required"] = False

    for parameter in available:

        values = results[parameter].dropna()

        if len(values) < 4:
            continue

        q1 = values.quantile(0.25)
        q3 = values.quantile(0.75)

        iqr = q3 - q1

        lower_limit = q1 - (1.5 * iqr)
        upper_limit = q3 + (1.5 * iqr)

        abnormal = (
            (results[parameter] < lower_limit)
            | (results[parameter] > upper_limit)
        )

        results.loc[
            abnormal,
            "Abnormal_Parameters"
        ] += parameter + ","

    results["Abnormal_Parameters"] = (
        results["Abnormal_Parameters"]
        .str.rstrip(",")
    )

    warning = (
        (results["Defect_Rate_Percent"] >= warning_defect_rate)
        | (results["Abnormal_Parameters"] != "")
    )

    results.loc[warning, "Risk_Level"] = "Warning"

    critical = (
        results["Defect_Rate_Percent"] >= critical_defect_rate
    )

    if "machine_failure" in results.columns:
        critical |= results["machine_failure"].eq(1)

    results.loc[critical, "Risk_Level"] = "Critical"

    results["Escalation_Required"] = (
        results["Risk_Level"] == "Critical"
    )

    return results
