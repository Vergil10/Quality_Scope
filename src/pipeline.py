import pandas as pd

from src.database import (
    save_analysis_results,
    save_data_mart
)

from src.data_processing import (
    load_csv,
    load_optional_csv,
    combine_datasets
)

from src.kpi_analysis import (
    calculate_kpis,
    overall_summary,
    shift_quality_board,
    weekly_kpis
)

from src.yield_analysis import (
    parameter_correlations,
    detect_abnormal_runs
)

from src.reporting import (
    generate_recommendations,
    improvement_tracking
)

from src.defect_analysis import (
    top_defects,
    top_defects_by_line,
    top_defects_by_shift,
    machine_patterns,
    supplier_impact
)


def run_pipeline(
    batch_path,
    machine_path,
    inspection_path,
    defect_details_path=None
):

    if isinstance(batch_path, pd.DataFrame):

        batch = batch_path.copy()
        machine = machine_path.copy()
        inspection = inspection_path.copy()

        defect_details = (
            defect_details_path.copy()
            if isinstance(defect_details_path, pd.DataFrame)
            else pd.DataFrame()
        )

    else:

        batch = load_csv(batch_path)
        machine = load_csv(machine_path)
        inspection = load_csv(inspection_path)

        if defect_details_path:
            defect_details = load_optional_csv(
                defect_details_path
            )
        else:
            defect_details = pd.DataFrame()

    df = combine_datasets(
        batch,
        machine,
        inspection
    )

    df = calculate_kpis(df)

    weekly = weekly_kpis(df)

    summary = overall_summary(df)

    shift_board = shift_quality_board(df)

    defect_summary = top_defects(
        defect_details
    )

    line_defects = top_defects_by_line(
        defect_details,
        batch
    )

    shift_defects = top_defects_by_shift(
        defect_details,
        batch
    )

    machine_analysis = machine_patterns(
        batch,
        machine,
        inspection
    )

    supplier_analysis = supplier_impact(
        df
    )

    correlations = parameter_correlations(df)

    abnormal_runs = detect_abnormal_runs(df)

    recommendations = generate_recommendations(
        abnormal_runs
    )

    improvement = improvement_tracking(
        weekly
    )

    save_data_mart(df)

    results = {
        "data": df,
        "summary": summary,
        "shift_board": shift_board,
        "weekly": weekly,
        "top_defects": defect_summary,
        "defects_by_line": line_defects,
        "defects_by_shift": shift_defects,
        "machine_patterns": machine_analysis,
        "supplier_impact": supplier_analysis,
        "correlations": correlations,
        "abnormal_runs": abnormal_runs,
        "recommendations": recommendations,
        "improvement": improvement
    }

    save_analysis_results(results)

    return results
