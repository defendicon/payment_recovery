"""Untrusted ledger labels must remain inert in HTML/PDF and spreadsheets."""
from datetime import datetime
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from openpyxl import load_workbook
from payment_recovery.customer360 import ledger_export as export


class LedgerExportSecurity(TestCase):
    def test_payment_views_and_exports(self):
        from inspect import unwrap
        from payment_recovery.customer360 import ledger, ledger_api

        day = "2024-01-01"
        payment = dict(posting_date=day, voucher_type="Payment Entry", voucher_no="PE-1",
                       account="AR", is_opening="No", debit=0, credit=2300)
        rows = [
            dict(payment, name="G0", creation=0, posting_date="2023-12-31",
                 voucher_type="Sales Invoice", voucher_no="INV-1", debit=6000, credit=0),
            dict(payment, name="G1", creation=1),
            dict(payment, name="G2", creation=2, voucher_no="PE-2", credit=100),
            dict(payment, name="G3", creation=3, credit=2700),
        ]

        def load(customer, start, end, payment_view="detailed"):
            return dict(company="Demo", customer=customer, currency="PKR", finance_book="",
                        from_date=start, to_date=end,
                        **ledger.calculate_statement(rows, start, end, payment_view))

        with patch.object(ledger, "load_statement", side_effect=load):
            get = unwrap(ledger_api.get_full_statement)
            for options, credits, balances in [
                ({}, [5000, 100], [1000, 900]),
                ({"payment_view": "detailed"}, [2300, 100, 2700], [3700, 3600, 900]),
            ]:
                statement = get("C", day, day, **options)
                self.assertEqual([r["credit"] for r in statement["records"]], credits)
                self.assertEqual([r["balance"] for r in statement["records"]], balances)
                self.assertEqual(statement["summary"]["transaction_rows"], len(credits))
                self.assertEqual(statement["summary"]["total_credit"], 5100)
                self.assertEqual(statement["summary"]["closing_balance"], 900)
                result = export.load_export_statement("C", day, day, statement["statement_fingerprint"], **options)
                self.assertEqual(result["records"], statement["records"])
                sheet = load_workbook(BytesIO(export.build_excel(result))).active
                self.assertEqual([sheet.cell(13+i, 7).value for i in range(len(credits))], credits)
                self.assertEqual(export.build_html(result).count("PE-1"), len(credits)-1)

    def statement(self, label):
        return dict(company=label, customer=label, currency='PKR',
            from_date='2026-12-01', to_date='2026-12-05',
            summary=dict(opening_balance=0, total_debit=100, total_credit=0, closing_balance=100),
            records=[dict(posting_date='2026-12-05', voucher_type='Journal Entry',
                voucher_no=label, account=label, is_opening='No', debit=100, credit=0, balance=100)])

    def test_html_labels_cannot_inject_script_meta_options_or_external_images(self):
        label = '<script>alert(1)</script><meta name="pdfkit-enable-local-file-access" content=""><img src="https://example.invalid/x">'
        with patch.object(export, 'now_datetime', return_value=datetime(2026, 12, 5, 12)):
            html = export.build_html(self.statement(label))
            self.assertNotIn('<script>', html)
            self.assertNotIn('<meta name="pdfkit-', html)
            self.assertNotIn('<img', html)
            self.assertIn('&lt;script&gt;', html)
            with (patch.object(export, "which", return_value="/usr/bin/wkhtmltopdf"),
                  patch.object(export, "get_pdf", return_value=b"%PDF-synthetic") as renderer):
                export.build_pdf(self.statement(label))
                options = renderer.call_args.kwargs['options']
                self.assertIn('disable-javascript', options)
                self.assertIn('disable-local-file-access', options)
                self.assertNotIn('enable-local-file-access', options)
                self.assertNotIn('<script>', renderer.call_args.args[0])

    def test_formula_labels_are_literal_strings_and_amounts_remain_numeric(self):
        for label in ('=HYPERLINK("https://example.invalid","synthetic")', '+1+1', '-1+1', '@SUM(1,2)'):
            with self.subTest(label=label):
                workbook = load_workbook(BytesIO(export.build_excel(self.statement(label))), data_only=False)
                sheet = workbook.active
                cells = [cell for row in sheet for cell in row if cell.value == label]
                self.assertGreaterEqual(len(cells), 4)
                self.assertTrue(all(cell.data_type == 's' for cell in cells))
                self.assertFalse(any(cell.data_type == 'f' for row in sheet for cell in row))
                self.assertEqual(sheet['F13'].value, 100)
                self.assertEqual(sheet['F13'].data_type, 'n')

    def test_full_period_pdf_and_xlsx(self):
        from pypdf import PdfReader
        statement = self.statement("Demo")
        statement["records"] = [
            {**statement["records"][0], "voucher_no": f"INV-{i:03d}", "balance": i*100}
            for i in range(1, 106)
        ]
        statement["summary"].update(total_debit=10500, closing_balance=10500)
        with (patch.object(export, "which", return_value=None),
              patch.object(export, "now_datetime", return_value=datetime(2026, 12, 5, 12))):
            pdf = PdfReader(BytesIO(export.build_pdf(statement)))
            sheet = load_workbook(BytesIO(export.build_excel(statement))).active
        self.assertGreater(len(pdf.pages), 1)
        content = " ".join(page.extract_text() for page in pdf.pages)
        for i in range(1, 106):
            self.assertIn(f"INV-{i:03d}", content)
            self.assertEqual(sheet.cell(12+i, 8).value, i*100)
        self.assertIn("10,500.00", content)

    def test_first_entry_and_filtered_opening(self):
        from inspect import unwrap
        from unittest.mock import MagicMock
        import frappe
        from payment_recovery.customer360 import ledger, ledger_api

        rows = [frappe._dict(name=f"G{i}", company="Demo", account="AR", party="C", party_type="Customer",
            finance_book="", is_cancelled=0, account_currency="PKR", voucher_type="Sales Invoice",
            voucher_no=f"INV-{i}", debit=100, credit=0, is_opening="No", creation=day, posting_date=day)
            for i, day in enumerate(["2026-12-05", "2020-01-01"])]
        db = MagicMock()
        db.get_value.side_effect = lambda dt, name, field: "PKR" if field == "default_currency" else ""
        with (patch.object(ledger,"authorize",return_value=frappe._dict(company="Demo")),
              patch.object(ledger,"get_receivable_accounts",return_value=[frappe._dict(name="AR",account_currency="PKR")]),
              patch.object(ledger,"check_voucher_access"), patch.object(ledger,"today",return_value="2026-12-05"),
              patch.object(frappe,"db",db), patch.object(frappe,"get_doc"),
              patch.object(frappe,"has_permission",return_value=True),
              patch.object(frappe,"get_all",return_value=rows),patch.object(frappe,"get_list",return_value=rows)):
            get = unwrap(ledger_api.get_full_statement)
            full = get("C", to_date="2026-12-05")
            self.assertEqual(full["from_date"], "2020-01-01")
            self.assertEqual([r["balance"] for r in full["records"]], [100,200])
            result = export.load_export_statement("C", full["from_date"], full["to_date"],
                                                  full["statement_fingerprint"])
            self.assertEqual(result["records"], full["records"])
            period = get("C", from_date="2026-12-01", to_date="2026-12-05")
            self.assertEqual(period["summary"]["opening_balance"], 100)
            self.assertEqual(period["summary"]["closing_balance"], 200)
            self.assertEqual(len(period["records"]), 1)
