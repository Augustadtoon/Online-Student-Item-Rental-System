"""
views/reports.py
----------------
Admin and Staff reports page.
Minimalist layout for rental analytics, return conditions, and CSV export.
"""

import streamlit as st
import pandas as pd
from datetime import date, timedelta
from views.utils import check_auth, page_header
from backend.reports import (
    export_report_to_excel,
    export_report_to_pdf,
    generate_borrowing_report,
)


def reports_page():
    user = check_auth(["Admin", "Staff"])
    page_header(
        "Reports & Export",
        "Review borrowing history, item trends, return conditions, and borrower activity.",
    )

    tab_report, tab_items, tab_condition, tab_borrowers, tab_export = st.tabs(
        [
            "Borrowing History",
            "Item Analytics",
            "Damaged & Missing",
            "Borrower History",
            "Export",
        ]
    )

    df = generate_borrowing_report(user)
    with st.container(border=True):
        st.markdown("#### Report filters")
        st.caption("Choose a reporting period to update the history, analytics, and downloads below.")
        period = st.selectbox(
            "Report period",
            ["All time", "Today", "Last 7 days", "This month", "Custom range"],
            key="reports_period",
        )
    today = date.today()
    start_date = None
    end_date = today
    if period == "Today":
        start_date = today
    elif period == "Last 7 days":
        start_date = today - timedelta(days=6)
    elif period == "This month":
        start_date = today.replace(day=1)
    elif period == "Custom range":
        date_range = st.date_input(
            "Date range",
            value=(today - timedelta(days=30), today),
            key="reports_custom_date_range",
        )
        if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
            start_date, end_date = date_range
        elif isinstance(date_range, (tuple, list)) and len(date_range) == 1:
            start_date = end_date = date_range[0]
        else:
            start_date = end_date = date_range

    invalid_range = period == "Custom range" and start_date > end_date
    if invalid_range:
        st.error("The start date must be on or before the end date.")

    if not df.empty and period != "All time" and not invalid_range:
        borrowed_dates = pd.to_datetime(df["Date Borrowed"], errors="coerce").dt.date
        df = df.loc[
            (borrowed_dates <= end_date)
            & (borrowed_dates >= (start_date or date.min))
        ].copy()
    if invalid_range:
        df = df.iloc[0:0]

    st.markdown("### Overview")
    overview_cols = st.columns(4)
    total_units = int(df["Qty"].sum()) if not df.empty else 0
    returned_units = int(df.loc[df["Status"] == "Returned", "Qty"].sum()) if not df.empty else 0
    condition_issues = int(df["Condition"].isin(["Damaged", "Missing"]).sum()) if not df.empty else 0
    overview_values = (
        ("Transactions", len(df)),
        ("Units borrowed", total_units),
        ("Units returned", returned_units),
        ("Condition issues", condition_issues),
    )
    for column, (label, value) in zip(overview_cols, overview_values):
        column.metric(label, value)
    st.caption("Overview values reflect the selected reporting period.")

    # ── Tab 1: Rental History ─────────────────────────────────────────
    with tab_report:
        st.caption("The ledger lists borrowers, items, dates, conditions, and status.")

        if df.empty:
            st.info("No borrowing records found.")
        else:
            st.dataframe(df, use_container_width=True, hide_index=True)

            st.divider()
            st.subheader("Summary")

            total_transactions = len(df)
            total_returned     = int((df["Status"] == "Returned").sum())
            total_active       = int((df["Status"] == "Borrowed").sum())
            total_overdue      = int((df["Status"] == "Overdue").sum())

            s1, s2, s3, s4 = st.columns(4)
            with s1:
                st.metric("Total Transactions", total_transactions)
            with s2:
                st.metric("Returned", total_returned)
            with s3:
                st.metric("Currently Borrowed", total_active)
            with s4:
                st.metric("Overdue", total_overdue)

    # ── Tab 2: Item Analytics ─────────────────────────────────────────
    with tab_items:
        if df.empty:
            st.info("No borrowing records are available for item analytics.")
        else:
            st.subheader("Most Borrowed Items")
            item_totals = (
                df.groupby(["Item", "Category"], as_index=False)
                .agg(
                    Units_Rented=("Qty", "sum"),
                    Transactions=("Transaction ID", "count"),
                )
                .sort_values(["Units_Rented", "Transactions"], ascending=False)
                .rename(columns={
                    "Units_Rented": "Units Rented",
                    "Transactions": "Transactions",
                })
            )
            st.bar_chart(
                item_totals.head(10).set_index("Item")[["Units Rented"]],
                horizontal=True,
            )
            st.dataframe(item_totals, use_container_width=True, hide_index=True)

            st.subheader("Borrowing Trend")
            trend_data = df.copy()
            trend_data["Month"] = pd.to_datetime(
                trend_data["Date Borrowed"], errors="coerce"
            ).dt.strftime("%Y-%m")
            monthly_trend = (
                trend_data.dropna(subset=["Month"])
                .groupby("Month", as_index=False)
                .agg(
                    Transactions=("Transaction ID", "count"),
                    Units_Rented=("Qty", "sum"),
                )
                .sort_values("Month")
                .rename(columns={"Units_Rented": "Units Rented"})
            )
            if monthly_trend.empty:
                st.info("No valid borrowing dates are available for trend analysis.")
            else:
                st.line_chart(monthly_trend.set_index("Month")[["Transactions", "Units Rented"]])
                st.dataframe(monthly_trend, use_container_width=True, hide_index=True)

    # ── Tab 3: Damaged and Missing Items ──────────────────────────────
    with tab_condition:
        if df.empty:
            st.info("No rental records are available for condition reporting.")
        else:
            condition_records = df[df["Condition"].isin(["Damaged", "Missing"])]
            if condition_records.empty:
                st.info("No damaged or missing returns have been recorded.")
            else:
                st.dataframe(
                    condition_records[[
                        "Transaction ID", "Borrower Name", "School ID", "Item",
                        "Qty", "Condition", "Actual Return", "Remarks",
                    ]],
                    use_container_width=True,
                    hide_index=True,
                )

    # ── Tab 4: Renter History ─────────────────────────────────────────
    with tab_borrowers:
        if df.empty:
            st.info("No rental records are available for renter history.")
        else:
            borrower_summary = (
                df.groupby(
                    ["Borrower Name", "Username", "School ID"],
                    as_index=False,
                    dropna=False,
                )
                .agg(
                    Transactions=("Transaction ID", "count"),
                    Units_Rented=("Qty", "sum"),
                    Overdue=("Status", lambda values: int((values == "Overdue").sum())),
                )
                .rename(columns={"Units_Rented": "Units Rented"})
                .sort_values(["Transactions", "Borrower Name"], ascending=[False, True])
            )
            st.dataframe(borrower_summary, use_container_width=True, hide_index=True)

    # ── Tab 5: Export ─────────────────────────────────────────────────
    with tab_export:
        st.caption("Download the filtered rental ledger as CSV, Excel, or PDF.")
        if df.empty:
            st.info("No data available to export.")
        else:
            csv_col, excel_col, pdf_col = st.columns(3)
            with csv_col:
                st.download_button(
                    label="Download CSV",
                    data=df.to_csv(index=False),
                    file_name="rental_report.csv",
                    mime="text/csv",
                    use_container_width=True,
                )
            with excel_col:
                st.download_button(
                    label="Download Excel",
                    data=export_report_to_excel(user, df),
                    file_name="rental_report.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                )
            with pdf_col:
                st.download_button(
                    label="Download PDF",
                    data=export_report_to_pdf(user, df),
                    file_name="rental_report.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )

            st.divider()
            st.caption("Preview (recent rows)")
            preview_df = df.head(5)
            st.dataframe(preview_df, use_container_width=True, hide_index=True)


reports_page()
