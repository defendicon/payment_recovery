from html import escape
from io import BytesIO
from shutil import which

from payment_recovery.configuration.scope import company_endpoint
import frappe

from frappe.utils import now_datetime
from frappe.utils.pdf import get_pdf

from openpyxl import Workbook
from openpyxl.styles import (
    Font,
    PatternFill,
    Alignment,
    Border,
    Side,
)

from payment_recovery.customer360 import (
    ledger,
    ledger_api,
)


MAX_EXPORT_ROWS = ledger.MAX_LEDGER_ROWS

HEADERS = [
    "Posting Date",
    "Voucher Type",
    "Voucher Number",
    "Account",
    "Entry Type",
    "Debit",
    "Credit",
    "Running Balance",
]


def safe(value):

    return escape(str(value or ""), quote=True)


def money(value):

    return format(float(value), ",.2f")


def load_export_statement(
    customer,
    from_date,
    to_date,
    expected_fingerprint,
    payment_view="consolidated",
):

    fingerprint = (
        ledger_api.validate_fingerprint(
            expected_fingerprint
        )
    )

    if not fingerprint:

        frappe.throw(
            "Load the statement before exporting."
        )

    statement = ledger.load_statement(
        customer,
        from_date,
        to_date,
        payment_view,
    )

    actual = ledger_api.statement_fingerprint(
        statement
    )

    if actual != fingerprint:

        frappe.throw(
            "Statement changed. Refresh before exporting."
        )

    if len(statement["records"]) > MAX_EXPORT_ROWS:

        frappe.throw(
            "Export exceeds supported row limit."
        )

    return statement


def build_html(statement):

    summary = statement["summary"]

    currency = safe(statement["currency"])

    customer = safe(statement["customer"])

    company = safe(statement["company"])

    start = safe(statement["from_date"])

    end = safe(statement["to_date"])

    rows = []

    for row in statement["records"]:

        entry_type = (
            "Opening"
            if row["is_opening"] == "Yes"
            else "Regular"
        )

        rows.append(
            "<tr>"
            f"<td>{safe(row['posting_date'])}</td>"
            f"<td>{safe(row['voucher_type'])}</td>"
            f"<td>{safe(row['voucher_no'])}</td>"
            f"<td>{safe(row['account'])}</td>"
            f"<td>{entry_type}</td>"
            f"<td class='amount'>{money(row['debit'])}</td>"
            f"<td class='amount'>{money(row['credit'])}</td>"
            f"<td class='amount balance'>"
            f"{money(row['balance'])}</td>"
            "</tr>"
        )

    cards = []

    for label, key in [
        ("Opening Balance", "opening_balance"),
        ("Total Debit", "total_debit"),
        ("Total Credit", "total_credit"),
        ("Closing Balance", "closing_balance"),
    ]:

        cards.append(
            "<td class='summary-cell'>"
            f"<small>{label}</small><br>"
            f"<strong>{currency} "
            f"{money(summary[key])}</strong>"
            "</td>"
        )

    headers = "".join(
        f"<th>{safe(label)}</th>"
        for label in HEADERS
    )

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>

    body {{
        font-family: Arial, sans-serif;
        font-size: 9pt;
        color: #263442;
    }}

    h1 {{
        font-size: 19pt;
        color: #17324d;
        text-align: center;
        margin-bottom: 5px;
    }}

    h2 {{
        font-size: 12pt;
        text-align: center;
        font-weight: normal;
        margin-top: 0;
    }}

    .rule {{
        border-top: 2px solid #17324d;
        margin: 14px 0;
    }}

    .meta {{
        line-height: 1.7;
        margin-bottom: 15px;
    }}

    table {{
        width: 100%;
        border-collapse: collapse;
    }}

    .summary {{
        margin-bottom: 18px;
    }}

    .summary-cell {{
        width: 25%;
        padding: 12px 8px;
        background: #f1f4f7;
        border: 1px solid #dce3ea;
    }}

    .summary-cell strong {{
        font-size: 11pt;
        line-height: 2;
    }}

    .ledger th {{
        color: white;
        background: #17324d;
        font-size: 8pt;
        text-align: left;
        padding: 7px 5px;
    }}

    .ledger td {{
        border-bottom: 1px solid #dce3ea;
        padding: 6px 5px;
        font-size: 8pt;
        word-wrap: break-word;
    }}

    .ledger tr:nth-child(even) {{
        background: #f7f9fb;
    }}

    .amount {{
        text-align: right;
        white-space: nowrap;
    }}

    .balance {{
        font-weight: bold;
    }}

    thead {{
        display: table-header-group;
    }}

    tr {{
        page-break-inside: avoid;
    }}

    .closing {{
        border-top: 2px solid #17324d;
        padding: 12px 0;
        font-size: 12pt;
        font-weight: bold;
        text-align: right;
    }}

    .footer {{
        color: #64748b;
        font-size: 8pt;
        text-align: center;
        margin-top: 20px;
    }}

    </style>
    </head>
    <body>

    <h1>{company}</h1>
    <h2>Customer Statement of Account</h2>

    <div class="rule"></div>

    <div class="meta">
        <strong>Customer:</strong> {customer}<br>
        <strong>Period:</strong> {start} to {end}<br>
        <strong>Currency:</strong> {currency}<br>
        <strong>Statement rows:</strong>
        {len(statement["records"])}
    </div>

    <table class="summary">
        <tr>{"".join(cards)}</tr>
    </table>

    <table class="ledger">
        <thead><tr>{headers}</tr></thead>
        <tbody>{"".join(rows)}</tbody>
    </table>

    <div class="closing">
        Total Debit: {currency} {money(summary["total_debit"])} &nbsp; · &nbsp;
        Total Credit: {currency} {money(summary["total_credit"])} &nbsp; · &nbsp;
        Closing Balance: {currency}
        {money(summary["closing_balance"])}
    </div>

    <div class="footer">
        Strict posting-date receivable statement.
        Cancelled entries excluded.<br>
        Computer-generated statement of account.
        <br>
        Generated: {safe(now_datetime())}
    </div>

    </body>
    </html>
    """


def build_excel(statement):

    workbook = Workbook()

    sheet = workbook.active

    sheet.title = "Customer Ledger"

    dark = "17324D"

    light = "F1F4F7"

    currency = statement["currency"]

    number_format = '#,##0.00;[Red](#,##0.00)'

    def put(row, column, value):

        cell = sheet.cell(
            row=row,
            column=column,
        )

        cell.value = value

        # Prevent spreadsheet formula injection.
        if isinstance(value, str):

            cell.data_type = "s"

        return cell

    sheet.merge_cells("A1:H1")

    title = put(
        1, 1, statement["company"]
    )

    title.font = Font(
        size=20,
        bold=True,
        color=dark,
    )

    title.alignment = Alignment(
        horizontal="center"
    )

    sheet.row_dimensions[1].height = 32

    sheet.merge_cells("A2:H2")

    subtitle = put(
        2, 1, "Customer Statement of Account"
    )

    subtitle.alignment = Alignment(
        horizontal="center"
    )

    metadata = [
        ("Customer", statement["customer"]),
        ("From Date", statement["from_date"]),
        ("To Date", statement["to_date"]),
        ("Currency", currency),
    ]

    for number, (label, value) in enumerate(
        metadata, 4
    ):

        put(number, 1, label).font = Font(
            bold=True
        )

        sheet.merge_cells(
            start_row=number,
            start_column=2,
            end_row=number,
            end_column=8,
        )

        put(number, 2, value)

    summary = statement["summary"]

    for index, (label, key) in enumerate([
        ("Opening Balance", "opening_balance"),
        ("Total Debit", "total_debit"),
        ("Total Credit", "total_credit"),
        ("Closing Balance", "closing_balance"),
    ]):

        column = index * 2 + 1

        sheet.merge_cells(
            start_row=9,
            start_column=column,
            end_row=9,
            end_column=column + 1,
        )

        sheet.merge_cells(
            start_row=10,
            start_column=column,
            end_row=10,
            end_column=column + 1,
        )

        heading = put(9, column, label)

        heading.font = Font(
            bold=True,
            color=dark,
        )

        cell = put(
            10,
            column,
            summary[key],
        )

        cell.number_format = number_format

        cell.font = Font(
            size=14,
            bold=True,
            color=dark,
        )

        cell.fill = PatternFill(
            "solid",
            fgColor=light,
        )

    sheet.row_dimensions[10].height = 25

    header_row = 12

    for column, label in enumerate(
        HEADERS, 1
    ):

        cell = put(
            header_row,
            column,
            label,
        )

        cell.fill = PatternFill(
            "solid",
            fgColor=dark,
        )

        cell.font = Font(
            color="FFFFFF",
            bold=True,
        )

    for index, row in enumerate(
        statement["records"], 13
    ):

        values = [
            row["posting_date"],
            row["voucher_type"],
            row["voucher_no"],
            row["account"],
            "Opening"
            if row["is_opening"] == "Yes"
            else "Regular",
            row["debit"],
            row["credit"],
            row["balance"],
        ]

        for column, value in enumerate(
            values, 1
        ):

            cell = put(
                index,
                column,
                value,
            )

            if index % 2 == 0:

                cell.fill = PatternFill(
                    "solid",
                    fgColor="F7F9FB",
                )

            if column >= 6:

                cell.number_format = number_format

            if column == 8:

                cell.font = Font(
                    bold=True,
                    color=dark,
                )

    final_row = (
        header_row
        + len(statement["records"])
    )

    closing_row = final_row + 1

    sheet.merge_cells(
        start_row=closing_row,
        start_column=1,
        end_row=closing_row,
        end_column=5,
    )

    put(
        closing_row,
        1,
        "FULL PERIOD TOTALS"
    ).font = Font(bold=True)

    for column, key in [
        (6, "total_debit"),
        (7, "total_credit"),
        (8, "closing_balance"),
    ]:

        cell = put(
            closing_row,
            column,
            summary[key],
        )

        cell.number_format = number_format

        cell.font = Font(
            bold=True,
            color=dark,
        )

        cell.border = Border(
            top=Side(
                style="medium",
                color=dark,
            )
        )

    widths = {
        "A": 16,
        "B": 23,
        "C": 29,
        "D": 30,
        "E": 14,
        "F": 18,
        "G": 18,
        "H": 20,
    }

    for column, width in widths.items():

        sheet.column_dimensions[
            column
        ].width = width

    sheet.freeze_panes = "D13"

    sheet.auto_filter.ref = (
        f"A{header_row}:H{final_row}"
    )

    sheet.print_title_rows = "1:12"

    sheet.print_options.horizontalCentered = True

    sheet.page_setup.orientation = "landscape"

    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4

    sheet.page_setup.fitToWidth = 1

    sheet.page_setup.fitToHeight = 0

    sheet.sheet_properties.pageSetUpPr.fitToPage = True

    sheet.print_area = f"A1:H{closing_row}"

    buffer = BytesIO()

    workbook.save(buffer)

    return buffer.getvalue()


def build_pdf(statement):
    if not which("wkhtmltopdf"):
        # Some v16 benches ship WeasyPrint without the wkhtmltopdf binary.
        from weasyprint import CSS, HTML

        def deny_resource(*args, **kwargs):
            raise ValueError("Ledger PDF does not load external resources.")

        layout = CSS(string="""
            @page {
                size: A4 landscape; margin: 12mm 10mm;
                @bottom-right { content: counter(page) " / " counter(pages); font-size: 8pt; }
            }
            .ledger td { overflow-wrap: anywhere; }
        """)
        return HTML(string=build_html(statement), url_fetcher=deny_resource).write_pdf(stylesheets=[layout])

    return get_pdf(
        build_html(statement),
        options={
            "page-size": "A4",
            "orientation": "Landscape",
            "margin-top": "12mm",
            "margin-bottom": "12mm",
            "margin-left": "10mm",
            "margin-right": "10mm",
            "disable-javascript": None,
            "disable-local-file-access": None,
            "footer-right": "Page [page] of [topage]",
            "footer-font-size": "8",
        },
    )


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def export_statement(
    customer,
    from_date,
    to_date,
    expected_fingerprint,
    export_format="pdf",
    company=None,
    payment_view="consolidated",
):

    if export_format not in (
        "pdf",
        "xlsx",
        "print",
    ):

        frappe.throw("Invalid export format.")

    statement = load_export_statement(
        customer,
        from_date,
        to_date,
        expected_fingerprint,
        payment_view,
    )

    filename = (
        "Customer_Statement_"
        + statement["from_date"]
        + "_"
        + statement["to_date"]
    )

    if export_format == "xlsx":

        content = build_excel(statement)

        filename += ".xlsx"

        content_type = (
            "application/vnd.openxmlformats-"
            "officedocument.spreadsheetml.sheet"
        )

    else:

        content = build_pdf(statement)

        filename += ".pdf"

        content_type = "application/pdf"

    frappe.local.response.update({
        "filename": filename,
        "filecontent": content,
        "type": "download",
        "content_type": content_type,
        "display_content_as": (
            "inline"
            if export_format == "print"
            else "attachment"
        ),
    })
