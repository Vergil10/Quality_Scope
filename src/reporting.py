import pandas as pd


def generate_recommendations(df):

    if df.empty:
        return pd.DataFrame()

    recommendations = {
        "temperature": (
            "Inspect cooling systems, temperature sensors "
            "and thermal controls."
        ),
        "rotational_speed": (
            "Inspect motor performance and verify speed-control settings."
        ),
        "torque": (
            "Inspect mechanical load, bearings and lubrication."
        ),
        "tool_wear": (
            "Inspect tooling and replace worn components if necessary."
        )
    }

    results = []

    for _, row in df.iterrows():

        risk = row["Risk_Level"]

        if risk == "Normal":
            continue

        abnormal_parameters = row.get(
            "Abnormal_Parameters", ""
        )

        checks = []

        for parameter, recommendation in recommendations.items():

            if parameter in abnormal_parameters:
                checks.append(recommendation)

        if not checks:

            checks.append(
                "Inspect machine operating conditions and "
                "review recent quality records."
            )

        if risk == "Critical":

            checks.append(
                "Escalate to maintenance and quality personnel immediately."
            )

            checks.append(
                "Hold the affected batch for quality review before release."
            )

        results.append({
            "batch_id": row.get("batch_id", "Unknown"),
            "machine_id": row.get("machine_id", "Unknown"),
            "Risk_Level": risk,
            "Defect_Rate_Percent": round(
                row["Defect_Rate_Percent"], 2
            ),
            "Abnormal_Parameters": abnormal_parameters,
            "Preventive_Checks": " ".join(checks),
            "Escalation_Required": row["Escalation_Required"]
        })

    return pd.DataFrame(results)


def improvement_tracking(weekly):

    if weekly.empty:
        return pd.DataFrame()

    data = weekly.copy()

    data = data.sort_values(
        "Week_Start"
    ).reset_index(drop=True)

    targets = {
        "FPY": 95.0,
        "Defect_PPM": 50000,
        "Scrap_Percent": 2.0,
        "Rework_Rate": 3.0
    }

    results = []

    for index, row in data.iterrows():

        result = {
            "Week_Start": row["Week_Start"],
            "Production": row["Production"]
        }

        if index == 0:

            result["Quality_Loss_Units"] = (
                row["Quality_Loss_Units"]
            )

            result["Recovery_Units"] = 0
            result["Recovery_Percent"] = 0
            result["Tracking_Status"] = "Baseline"

        else:

            previous = data.iloc[index - 1]

            previous_loss = previous["Quality_Loss_Units"]
            current_loss = row["Quality_Loss_Units"]

            recovery = previous_loss - current_loss

            result["Quality_Loss_Units"] = current_loss
            result["Recovery_Units"] = recovery

            if previous_loss > 0:

                result["Recovery_Percent"] = (
                    recovery / previous_loss
                ) * 100

            else:

                result["Recovery_Percent"] = 0

            if recovery > 0:
                result["Tracking_Status"] = "Improving"

            elif recovery < 0:
                result["Tracking_Status"] = "Declining"

            else:
                result["Tracking_Status"] = "Unchanged"

        for kpi, target in targets.items():

            actual = row[kpi]

            result[kpi] = round(actual, 2)
            result[f"{kpi}_Target"] = target

            if kpi == "FPY":

                status = (
                    "Target Met"
                    if actual >= target
                    else "Below Target"
                )

            else:

                status = (
                    "Target Met"
                    if actual <= target
                    else "Above Target"
                )

            result[f"{kpi}_Status"] = status

        results.append(result)

    return pd.DataFrame(results)
