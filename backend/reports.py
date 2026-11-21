"""
backend/reports.py
------------------
Provides dashboard summary counts and detailed reports for the Admin.
  - Quick counts used by the dashboard (total items, available, borrowed, etc.)
  - Full borrowing report as a pandas DataFrame
  - CSV export of all borrowing records
"""

import io
import pandas as pd
from backend.pricing import calculate_rental_total
from backend.database import get_connection
from backend.auth import require_role
from backend.borrowing import get_overdue_items   # triggers overdue flip


# ======================================================================
# DASHBOARD SUMMARY COUNTS
# (These are intentionally simple — no role check needed for counts
#  since they are called by the admin dashboard in a protected page.)
# ======================================================================

def get_total_items() -> int:
    """Return the total number of distinct item types in the inventory."""
    conn = get_connection()
    result = conn.execute("SELECT COUNT(*) as cnt FROM items").fetchone()
    conn.close()
    return result["cnt"]


def get_available_items_count() -> int:
    """
    Return the sum of available_quantity across all items.
    Represents how many individual units can still be borrowed right now.
    """
    conn = get_connection()
    result = conn.execute("SELECT COALESCE(SUM(available_quantity), 0) as total FROM items").fetchone()
    conn.close()
    return result["total"]


def get_borrowed_items_count() -> int:
    """
    Return the total number of item units currently out (Borrowed + Overdue).
    Triggers overdue detection first so the count is always accurate.
    """
    get_overdue_items()   # auto-flip overdue before counting
    conn = get_connection()
    result = conn.execute(
        """
        SELECT COALESCE(SUM(quantity), 0) as total
        FROM borrowing_records
        WHERE borrowing_status IN ('Borrowed', 'Overdue')
        """
    ).fetchone()
    conn.close()
    return result["total"]


def get_pending_requests_count() -> int:
    """Return the number of borrowing requests still waiting for Admin approval."""
    conn = get_connection()
    result = conn.execute(
        "SELECT COUNT(*) as cnt FROM borrowing_requests WHERE request_status = 'Pending'"
    ).fetchone()
    conn.close()
    return result["cnt"]


def get_overdue_items_count() -> int:
    """
    Return the number of borrowing records that are currently overdue.
    Triggers overdue detection first.
    """
    overdue_list = get_overdue_items()   # triggers flip and returns list
    return len(overdue_list)


def get_admin_dashboard_data(admin_user: dict) -> tuple[dict, list[dict], list[dict]]:
    """Return consistent inventory metrics and per-item stock for the admin dashboard."""
    overdue_items = get_overdue_items()
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                i.item_id,
                i.item_name,
                i.category,
                i.total_quantity,
                i.available_quantity,
                COALESCE((
                    SELECT SUM(rec.quantity)
                    FROM borrowing_records rec
                    WHERE rec.item_id = i.item_id
                      AND rec.borrowing_status IN ('Borrowed', 'Overdue')
                ), 0) AS borrowed_quantity,
                COALESCE((
                    SELECT SUM(br.quantity)
                    FROM borrowing_requests br
                    WHERE br.item_id = i.item_id
                      AND br.request_status IN ('Pending', 'Approved')
                      AND br.stock_deducted = 1
                      AND NOT EXISTS (
                          SELECT 1 FROM borrowing_records rec
                          WHERE rec.request_id = br.request_id
                      )
                ), 0) AS reserved_quantity
            FROM items i
            ORDER BY i.item_name
            """
        ).fetchall()
        inventory = [dict(row) for row in rows]
        pending_requests = conn.execute(
            "SELECT COUNT(*) FROM borrowing_requests WHERE request_status = 'Pending'"
        ).fetchone()[0]
        registered_students = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'Student' AND account_status = 'Approved'"
        ).fetchone()[0]
        active_rentals = conn.execute(
            "SELECT COUNT(*) FROM borrowing_records WHERE borrowing_status IN ('Borrowed', 'Overdue')"
        ).fetchone()[0]
    finally:
        conn.close()

    metrics = {
        "item_types": len(inventory),
        "total_units": sum(item["total_quantity"] for item in inventory),
        "available_units": sum(item["available_quantity"] for item in inventory),
        "borrowed_units": sum(item["borrowed_quantity"] for item in inventory),
        "reserved_units": sum(item["reserved_quantity"] for item in inventory),
        "pending_requests": pending_requests,
        "overdue_records": len(overdue_items),
        "registered_students": registered_students,
        "active_rentals": active_rentals,
    }
    return metrics, inventory, overdue_items


def get_recent_transactions(admin_user: dict, limit: int = 10) -> list[dict]:
    """Return recent rental transactions for Admin/Staff dashboards."""
    ok, _ = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return []
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT rec.transaction_id, rec.date_borrowed, rec.borrowing_status,
                   rec.quantity, u.full_name, i.item_name
            FROM borrowing_records rec
            JOIN users u ON u.user_id = rec.user_id
            JOIN items i ON i.item_id = rec.item_id
            ORDER BY rec.date_borrowed DESC, rec.transaction_id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


# ======================================================================
# DETAILED REPORT (Admin and Staff)
# ======================================================================

def generate_borrowing_report(admin_user: dict) -> pd.DataFrame:
    """
    Generate a full borrowing history report as a pandas DataFrame.
    - Admin and Staff only. Returns an empty DataFrame if unauthorized.
    - Includes: borrower info, item info, dates, status.
    - Triggers overdue detection before building the report.
    """
    ok, _ = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return pd.DataFrame()

    get_overdue_items()   # ensure statuses are up-to-date

    conn = get_connection()
    rows = conn.execute(
        """
        SELECT
            rec.transaction_id      AS "Transaction ID",
            u.full_name             AS "Borrower Name",
            u.username              AS "Username",
            u.role                  AS "Role",
            u.school_id             AS "School ID",
            u.grade_department      AS "Grade / Section / Department",
            approver.full_name      AS "Approving Staff",
            i.item_name             AS "Item",
            i.category              AS "Category",
            rec.quantity            AS "Qty",
            rec.rental_price_per_day AS "Daily Rate",
            rec.date_borrowed       AS "Date Borrowed",
            rec.expected_return_date AS "Expected Return",
            rec.actual_return_date  AS "Actual Return",
            rec.borrowing_status    AS "Status",
            rec.return_condition    AS "Condition",
            rec.admin_remarks       AS "Remarks"
        FROM borrowing_records rec
        JOIN users u ON rec.user_id = u.user_id
        JOIN items i ON rec.item_id = i.item_id
        LEFT JOIN users approver ON rec.approved_by = approver.user_id
        ORDER BY rec.date_borrowed DESC
        """
    ).fetchall()
    conn.close()

    if not rows:
        return pd.DataFrame()

    records = [dict(row) for row in rows]
    for record in records:
        rental_end_date = record["Actual Return"] or record["Expected Return"]
        record["Rental Total"] = calculate_rental_total(
            record["Daily Rate"],
            record["Qty"],
            record["Date Borrowed"],
            rental_end_date,
        )
    return pd.DataFrame(records)


# ======================================================================
# CSV EXPORT (Admin and Staff)
# ======================================================================

def export_records_to_csv(admin_user: dict) -> str:
    """
    Export all borrowing records to a CSV-formatted string.
    - Admin and Staff only. Returns an empty string if unauthorized.
    - The returned string can be passed directly to Streamlit's
      st.download_button(data=...) for file downloads.
    """
    ok, _ = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return ""

    df = generate_borrowing_report(admin_user)

    if df.empty:
        return ""

    # Write to an in-memory buffer so we don't need a temporary file
    buffer = io.StringIO()
    df.to_csv(buffer, index=False)
    return buffer.getvalue()


def export_report_to_excel(admin_user: dict, df: pd.DataFrame) -> bytes:
    """Export a filtered borrowing report to an in-memory Excel workbook."""
    ok, _ = require_role(admin_user, ["Admin", "Staff"])
    if not ok or df.empty:
        return b""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Rental Report", index=False)
    return buffer.getvalue()


def export_report_to_pdf(admin_user: dict, df: pd.DataFrame) -> bytes:
    """Export a filtered borrowing report as a readable, paginated PDF."""
    ok, _ = require_role(admin_user, ["Admin", "Staff"])
    if not ok or df.empty:
        return b""

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import landscape, letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )
    from xml.sax.saxutils import escape

    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        rightMargin=0.35 * inch,
        leftMargin=0.35 * inch,
        topMargin=0.4 * inch,
        bottomMargin=0.4 * inch,
    )
    styles = getSampleStyleSheet()
    title = Paragraph("Rental Report", styles["Title"])
    subtitle = Paragraph(f"Generated {pd.Timestamp.now():%Y-%m-%d %H:%M}", styles["Normal"])
    cell_style = ParagraphStyle(
        "ReportCell",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=6,
        leading=7,
        spaceAfter=0,
    )
    header_style = ParagraphStyle(
        "ReportHeader",
        parent=cell_style,
        fontName="Helvetica-Bold",
        textColor=colors.white,
    )
    cell_data = df.fillna("").astype(str).values.tolist()
    data = [[Paragraph(escape(str(value)), header_style) for value in df.columns]]
    data.extend(
        [Paragraph(escape(value), cell_style) for value in row]
        for row in cell_data
    )
    available_width = landscape(letter)[0] - document.leftMargin - document.rightMargin
    col_widths = [available_width / len(df.columns)] * len(df.columns)
    table = Table(data, colWidths=col_widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2f6848")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("LEADING", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#c8d7c3")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f7f2")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    document.build([title, Spacer(1, 6), subtitle, Spacer(1, 10), table])
    return buffer.getvalue()
