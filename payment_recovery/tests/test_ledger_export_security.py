"""Untrusted ledger labels must remain inert in HTML/PDF and spreadsheets."""
from datetime import datetime
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from openpyxl import load_workbook
from payment_recovery.customer360 import ledger_export as export


class LedgerExportSecurity(TestCase):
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
            with patch.object(export, 'get_pdf', return_value=b'%PDF-synthetic') as renderer:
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
