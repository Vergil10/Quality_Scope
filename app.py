import sqlite3
import tempfile
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.pipeline import run_pipeline
from src.kpi_analysis import overall_summary, weekly_kpis
from src.database import save_gui_output


st.set_page_config(
    page_title="QualityScope",
    page_icon="🏭",
    layout="wide"
)

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database" / "qualityscope.db"

st.title("🏭 QualityScope")
st.caption("Manufacturing Quality Intelligence Platform")
st.divider()


def display_table(data):
    if isinstance(data, pd.DataFrame) and not data.empty:
        st.dataframe(
            data,
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No data available for this analysis.")


def export_csv(data, filename, key):
    if isinstance(data, pd.DataFrame) and not data.empty:
        st.download_button(
            label="Download CSV",
            data=data.to_csv(index=False).encode("utf-8-sig"),
            file_name=filename,
            mime="text/csv",
            key=key
        )


def calculate_summary(data):
    required = [
        "produced_quantity",
        "inspected_quantity",
        "first_pass_units",
        "defective_units",
        "scrap_quantity",
        "rework_quantity"
    ]

    if not all(column in data.columns for column in required):
        return None

    return overall_summary(data)


def apply_filters(data):
    filtered = data.copy()

    filter_columns = [
        "production_line",
        "shift",
        "product_sku",
        "operator",
        "machine_id"
    ]

    for column in filter_columns:
        if column in filtered.columns:
            values = sorted(
                filtered[column]
                .dropna()
                .astype(str)
                .unique()
            )

            selected = st.sidebar.multiselect(
                column.replace("_", " ").title(),
                values,
                default=values,
                key=f"filter_{column}"
            )

            filtered = filtered[
                filtered[column].astype(str).isin(selected)
            ]

    return filtered


def save_upload(uploaded_file, directory):
    filename = Path(uploaded_file.name).name
    path = Path(directory) / filename

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    path.write_bytes(uploaded_file.getvalue())

    return path


def get_database_tables():
    if not DB_PATH.exists():
        return []

    connection = sqlite3.connect(DB_PATH)

    try:
        tables = pd.read_sql_query(
            """
            SELECT name
            FROM sqlite_master
            WHERE type='table'
            ORDER BY name
            """,
            connection
        )

        return tables["name"].tolist()

    finally:
        connection.close()


st.sidebar.title("QualityScope")
st.sidebar.caption("Navigation and Data Management")
st.sidebar.divider()

st.sidebar.subheader("Import Production Data")

batch_file = st.sidebar.file_uploader(
    "Batch Logs",
    type=["csv"]
)

machine_file = st.sidebar.file_uploader(
    "Machine Events",
    type=["csv"]
)

inspection_file = st.sidebar.file_uploader(
    "Inspection Outcomes",
    type=["csv"]
)

defect_file = st.sidebar.file_uploader(
    "Defect Details (Optional)",
    type=["csv"]
)


if st.sidebar.button(
    "Run Quality Analysis",
    type="primary",
    use_container_width=True
):
    if not all([
        batch_file,
        machine_file,
        inspection_file
    ]):
        st.sidebar.error(
            "Upload all three required datasets."
        )

    else:
        try:
            with st.spinner(
                "Processing production and quality data..."
            ):
                with tempfile.TemporaryDirectory() as directory:
                    batch_path = save_upload(
                        batch_file,
                        directory
                    )

                    machine_path = save_upload(
                        machine_file,
                        directory
                    )

                    inspection_path = save_upload(
                        inspection_file,
                        directory
                    )

                    defect_path = None

                    if defect_file:
                        defect_path = save_upload(
                            defect_file,
                            directory
                        )

                    results = run_pipeline(
                        batch_path,
                        machine_path,
                        inspection_path,
                        defect_path
                    )

                st.session_state["results"] = results
                st.session_state.pop(
                    "sql_table_selection",
                    None
                )

            st.sidebar.success(
                "Analysis completed successfully!"
            )

        except Exception as error:
            st.sidebar.error(
                f"Analysis failed: {error}"
            )


page = st.sidebar.radio(
    "Navigate",
    [
        "Executive Overview",
        "Quality Analytics Data Mart",
        "Defect Root-Cause Analysis",
        "Yield Optimization Intelligence",
        "Yield Improvement Action Report",
        "Plant Quality Control Board",
        "SQL Database Explorer"
    ]
)


if page == "SQL Database Explorer":
    st.header("SQL Database Explorer")

    st.write(
        "Explore the database generated by QualityScope."
    )

    if not DB_PATH.exists():
        st.warning(
            "Database not found. Run a quality analysis first."
        )

    else:
        try:
            tables = get_database_tables()

            if not tables:
                st.warning("No SQL tables available.")

            else:
                st.success(
                    f"Database connected successfully. "
                    f"{len(tables)} tables detected."
                )

                st.divider()
                st.subheader("Available SQL Tables")

                table_list = pd.DataFrame({
                    "Table Name": tables
                })

                display_table(table_list)

                st.divider()
                st.subheader("Explore Table")

                selected_table = st.selectbox(
                    "Select a database table",
                    tables,
                    key="sql_table_selection"
                )

                connection = sqlite3.connect(DB_PATH)

                try:
                    st.subheader("Table Structure")

                    table_info = pd.read_sql_query(
                        f'PRAGMA table_info("{selected_table}")',
                        connection
                    )

                    display_table(
                        table_info[
                            ["name", "type", "notnull", "pk"]
                        ]
                    )

                    row_count = pd.read_sql_query(
                        f'SELECT COUNT(*) AS total '
                        f'FROM "{selected_table}"',
                        connection
                    ).iloc[0]["total"]

                    col1, col2 = st.columns(2)

                    col1.metric(
                        "Total Records",
                        f"{row_count:,}"
                    )

                    col2.metric(
                        "Total Columns",
                        len(table_info)
                    )

                    st.divider()
                    st.subheader("SQL Records")

                    display_limit = st.selectbox(
                        "Number of records",
                        [100, 500, 1000, 5000],
                        index=2
                    )

                    table_data = pd.read_sql_query(
                        f'SELECT * FROM "{selected_table}" LIMIT ?',
                        connection,
                        params=(display_limit,)
                    )

                    display_table(table_data)

                    export_csv(
                        table_data,
                        f"{selected_table}.csv",
                        f"sql_export_{selected_table}"
                    )

                finally:
                    connection.close()

                st.divider()

                if st.button("Refresh Database"):
                    st.rerun()

        except Exception as error:
            st.error(
                f"Database Explorer Error: {error}"
            )


elif "results" not in st.session_state:
    st.info(
        "Upload your production datasets using the sidebar "
        "and click Run Quality Analysis."
    )

    st.markdown("### Required CSV Structures")

    st.markdown("""
    **Batch Logs**
    - batch_id
    - production_line
    - shift
    - operator
    - product_sku
    - produced_quantity

    **Machine Events**
    - batch_id
    - temperature
    - rotational_speed
    - torque
    - tool_wear

    **Inspection Outcomes**
    - batch_id
    - inspected_quantity
    - first_pass_units
    - defective_units
    - scrap_quantity
    - rework_quantity
    """)


else:
    results = st.session_state["results"]
    data = results["data"]

    filtered_data = apply_filters(data)

    try:
        save_gui_output(
            "gui_filtered_production",
            filtered_data
        )

    except Exception as error:
        st.warning(
            f"Could not save filtered production data: {error}"
        )


    if page == "Executive Overview":
        st.header("Executive Overview")

        summary = calculate_summary(filtered_data)

        if summary:
            col1, col2, col3, col4, col5 = st.columns(5)

            col1.metric(
                "Total Production",
                f"{summary['Total Production']:,.0f}"
            )

            col2.metric(
                "First Pass Yield",
                f"{summary['FPY']:.2f}%"
            )

            col3.metric(
                "Defect PPM",
                f"{summary['Defect PPM']:,.0f}"
            )

            col4.metric(
                "Scrap",
                f"{summary['Scrap %']:.2f}%"
            )

            col5.metric(
                "Rework Rate",
                f"{summary['Rework Rate']:.2f}%"
            )

        st.divider()

        col1, col2 = st.columns(2)

        with col1:
            st.subheader("Production by Line")

            if "production_line" in filtered_data.columns:
                chart_data = filtered_data.groupby(
                    "production_line"
                )["produced_quantity"].sum().reset_index()

                fig = px.bar(
                    chart_data,
                    x="production_line",
                    y="produced_quantity",
                    title="Production Distribution"
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

        with col2:
            st.subheader("Production by Shift")

            if "shift" in filtered_data.columns:
                chart_data = filtered_data.groupby(
                    "shift"
                )["produced_quantity"].sum().reset_index()

                fig = px.pie(
                    chart_data,
                    names="shift",
                    values="produced_quantity",
                    title="Shift Production Share"
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

        st.subheader("Production Records")

        display_table(filtered_data)

        export_csv(
            filtered_data,
            "production_data.csv",
            "overview_export"
        )


    elif page == "Quality Analytics Data Mart":
        st.header("Quality Analytics Data Mart")

        st.write(
            "Integrated production, machine and inspection records."
        )

        required_columns = [
            "production_line",
            "shift",
            "product_sku"
        ]

        missing_columns = [
            column
            for column in required_columns
            if column not in filtered_data.columns
        ]

        if missing_columns:
            st.warning(
                f"Missing expected columns: "
                f"{', '.join(missing_columns)}"
            )

        else:
            col1, col2, col3, col4 = st.columns(4)

            col1.metric(
                "Batch Records",
                len(filtered_data)
            )

            col2.metric(
                "Production Lines",
                filtered_data["production_line"].nunique()
            )

            col3.metric(
                "Shifts",
                filtered_data["shift"].nunique()
            )

            col4.metric(
                "Products",
                filtered_data["product_sku"].nunique()
            )

        st.divider()
        st.subheader("Integrated Fact Table")

        display_table(filtered_data)

        export_csv(
            filtered_data,
            "qualityscope_data_mart.csv",
            "mart_export"
        )

        st.divider()
        st.subheader("Database Structure")

        st.markdown("""
        The backend generates the following SQLite tables:

        - dim_line
        - dim_shift
        - dim_operator
        - dim_product
        - fact_batch_quality
        """)


    elif page == "Defect Root-Cause Analysis":
        st.header("Defect Root-Cause Analysis")

        top_defects = results["top_defects"]
        line_defects = results["defects_by_line"]
        shift_defects = results["defects_by_shift"]
        machine_patterns = results["machine_patterns"]
        supplier_impact = results["supplier_impact"]

        st.subheader("Top Defect Categories")

        if not top_defects.empty:
            fig = px.bar(
                top_defects,
                x="defect_type",
                y="defective_units",
                title="Defect Distribution"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

            display_table(top_defects)

        else:
            st.info("Defect category data unavailable.")

        st.divider()
        st.subheader("Defects by Production Line")

        if not line_defects.empty:
            fig = px.bar(
                line_defects,
                x="production_line",
                y="defective_units",
                color="defect_type",
                barmode="stack"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

            display_table(line_defects)

        else:
            st.info("Line defect analysis unavailable.")

        st.divider()
        st.subheader("Defects by Shift")

        if not shift_defects.empty:
            fig = px.bar(
                shift_defects,
                x="shift",
                y="defective_units",
                color="defect_type",
                barmode="stack"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

            display_table(shift_defects)

        else:
            st.info("Shift defect analysis unavailable.")

        st.divider()
        st.subheader("Repeated Machine Failure Patterns")

        display_table(machine_patterns)

        st.subheader("Supplier Quality Impact")

        display_table(supplier_impact)

        export_csv(
            supplier_impact,
            "supplier_impact.csv",
            "supplier_export"
        )


    elif page == "Yield Optimization Intelligence":
        st.header("Yield Optimization Intelligence")

        correlations = results["correlations"]
        abnormal_runs = results["abnormal_runs"]

        st.subheader("Process Parameter Correlations")

        if not correlations.empty:
            fig = px.bar(
                correlations,
                x="Parameter",
                y="Pearson_Correlation",
                color="Relationship",
                title="Process Parameter vs Defect Rate"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

            display_table(correlations)

            st.caption(
                "Correlation indicates association, not causation."
            )

        else:
            st.info("Insufficient data for correlation analysis.")

        st.divider()
        st.subheader("Abnormal Production Runs")

        if not abnormal_runs.empty:
            if "Risk_Level" in abnormal_runs.columns:
                counts = abnormal_runs[
                    "Risk_Level"
                ].value_counts().reset_index()

                counts.columns = [
                    "Risk Level",
                    "Number of Runs"
                ]

                fig = px.bar(
                    counts,
                    x="Risk Level",
                    y="Number of Runs",
                    color="Risk Level"
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

            display_table(abnormal_runs)

            export_csv(
                abnormal_runs,
                "abnormal_runs.csv",
                "abnormal_export"
            )

        else:
            st.success("No abnormal production runs detected.")


    elif page == "Yield Improvement Action Report":
        st.header("Yield Improvement Action Report")

        recommendations = results["recommendations"]
        improvement = results["improvement"]

        st.subheader("Preventive Maintenance Recommendations")

        if not recommendations.empty:
            display_table(recommendations)

            export_csv(
                recommendations,
                "preventive_recommendations.csv",
                "recommendation_export"
            )

        else:
            st.success(
                "No preventive recommendations generated."
            )

        st.divider()
        st.subheader("Continuous Improvement Tracking")

        if not improvement.empty:
            display_table(improvement)

            if "Quality_Loss_Units" in improvement.columns:
                fig = px.line(
                    improvement,
                    x="Week_Start",
                    y="Quality_Loss_Units",
                    markers=True,
                    title="Weekly Quality Loss"
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

            export_csv(
                improvement,
                "improvement_tracking.csv",
                "improvement_export"
            )

        else:
            st.info(
                "Weekly improvement tracking is unavailable."
            )

        st.caption(
            "KPI targets are prototype defaults and should be reviewed "
            "against actual plant quality standards."
        )


    elif page == "Plant Quality Control Board":
        st.header("Plant Quality Control Board")

        shift_board = filtered_data.groupby(
            ["production_line", "shift"]
        ).agg(
            Production=("produced_quantity", "sum"),
            Inspected=("inspected_quantity", "sum"),
            First_Pass=("first_pass_units", "sum"),
            Defects=("defective_units", "sum"),
            Scrap=("scrap_quantity", "sum"),
            Rework=("rework_quantity", "sum")
        ).reset_index()

        shift_board["FPY"] = (
            shift_board["First_Pass"]
            / shift_board["Inspected"].replace(0, float("nan"))
        ) * 100

        shift_board["Defect_PPM"] = (
            shift_board["Defects"]
            / shift_board["Inspected"].replace(0, float("nan"))
        ) * 1_000_000

        save_gui_output(
            "gui_shift_quality_board",
            shift_board
        )

        st.subheader("Shift Quality Performance")

        display_table(shift_board)

        col1, col2 = st.columns(2)

        with col1:
            fig = px.bar(
                shift_board,
                x="production_line",
                y="FPY",
                color="shift",
                barmode="group",
                title="First Pass Yield by Shift"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        with col2:
            fig = px.bar(
                shift_board,
                x="production_line",
                y="Defects",
                color="shift",
                barmode="group",
                title="Defects by Shift"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        st.divider()
        st.subheader("Weekly Quality Performance")

        weekly = weekly_kpis(filtered_data)

        if not weekly.empty:
            save_gui_output(
                "gui_weekly_quality",
                weekly
            )

            display_table(weekly)

            fig = px.line(
                weekly,
                x="Week_Start",
                y="FPY",
                markers=True,
                title="Weekly First Pass Yield"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

            export_csv(
                weekly,
                "weekly_quality_performance.csv",
                "weekly_export"
            )

        else:
            st.info(
                "Weekly analysis requires a valid production_date column."
            )


st.divider()

st.caption(
    "QualityScope | Manufacturing Quality Intelligence Platform"
)