"""Run with the bench Python environment. No site or database writes."""
from importlib import import_module
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch, MagicMock
from datetime import date

import frappe
from payment_recovery import hooks, summary, upgrade
from payment_recovery.payment_matching import calculate_status, valid_payment


class SimpleRecoveryTests(TestCase):
    def test_installed_routes_and_modules(self):
        base = Path(hooks.__file__).parent
        for path in base.rglob("*.py"):
            if "tests" not in path.parts:
                import_module("payment_recovery." + ".".join(path.relative_to(base).with_suffix("").parts))
        model = base / "payment_recovery"
        sidebar = json.loads((model / "sidebar/payment_recovery/payment_recovery.json").read_text())
        items = sidebar["items"]
        self.assertEqual([r["label"] for r in items if r["type"] == "Section Break"],
                         ["Recovery", "Reports", "Settings"])
        pages = {json.loads(path.read_text())["name"] for path in model.glob("page/*/*.json")}
        self.assertEqual({row["link_to"] for row in items if row["type"] == "Link"}, pages)
        self.assertEqual([row["link_to"] for row in items if row.get("is_default_module")],
                         ["payment-recovery-center"])
        self.assertEqual(hooks.scheduler_events["cron"], {"*/15 * * * *": [
            "payment_recovery.configuration.jobs.scheduled_recovery_cycle"]})
        paths = [*hooks.permission_query_conditions.values(), *hooks.has_permission.values(),
                 *hooks.before_migrate, *hooks.after_migrate, *hooks.after_install,
                 *hooks.scheduler_events["cron"]["*/15 * * * *"]]
        for path in paths:
            module, func = path.rsplit(".", 1)
            self.assertTrue(callable(getattr(import_module(module), func)))

    def test_preflight_blocks_live_legacy_work(self):
        with patch.object(frappe, "db", MagicMock(), create=True) as db, patch.object(
                frappe, "throw", side_effect=ValueError):
            db.table_exists.return_value = False
            upgrade.preflight()
            db.table_exists.return_value = True
            db.exists.side_effect = lambda dt, filters: dt in ("DocType", "Recurring Payment Agreement")
            with self.assertRaises(ValueError):
                upgrade.preflight()
            db.commit.assert_not_called()
            db.set_value.assert_not_called()

    def test_report_separates_receipts_and_conversations(self):
        day = date(2026, 12, 17)
        account = frappe._dict(name="A", customer="C", assigned_user="Owner", recovery_status="Active",
                               next_followup_date=date(2026,12,16), outstanding_balance=400)
        def records(doctype, filters, **kwargs):
            self.assertEqual(filters["company"], "Demo")
            if doctype == "Customer Recovery Account":
                return [account]
            if doctype == "Payment Entry":
                self.assertEqual(filters["party"], ["in", ["C"]])
                self.assertEqual(filters["docstatus"], 1)
                self.assertEqual(filters["payment_type"], "Receive")
                return [dict(party="C",base_paid_amount=30), dict(party="C",base_paid_amount=20)]
            self.assertEqual(filters["recovery_account"], ["in", ["A"]])
            if doctype == "Customer Payment Commitment":
                return [dict(recovery_account="A",remaining_amount=120)]
            self.assertEqual(doctype, "Payment Recovery Follow-up")
            return [frappe._dict(followup_by="Caller",outcome="Payment Received")]
        with (patch.object(summary, "check_access"), patch.object(summary, "get_settings",
              return_value=frappe._dict(company="Demo")), patch.object(summary, "today", return_value=day),
              patch.object(summary, "validate_period", return_value=(day,day)),
              patch.object(summary, "readable", return_value=True) as read,
              patch.object(frappe, "get_list", side_effect=records),
              patch.object(frappe, "db", MagicMock(), create=True)):
            from inspect import unwrap
            run = unwrap(summary.get_summary)
            result = run(day, day)
            row = result["rows"][0]
            self.assertEqual((row["received"],row["promised"],row["missed"]), (50,120,True))
            self.assertEqual(result["activity"], [{"officer":"Caller","followups":1,"promises":0}])
            read.return_value = False
            result = run(day, day)
            self.assertIsNone(result["rows"][0]["received"])
            self.assertIsNone(result["rows"][0]["promised"])
            self.assertEqual(result["activity"], [])

    @patch.object(frappe, "get_system_settings", return_value="Commercial Rounding")
    def test_payment_matching_eligibility_and_reversal(self, rounding):
        day = date(2026, 12, 17)
        promise = frappe._dict(company="A", customer="C", commitment_date=day)
        payment = frappe._dict(company="A",party="C",party_type="Customer",docstatus=1,
            payment_type="Receive",is_opening="No",paid_from="AR",base_received_amount=100,posting_date=day)
        settings = frappe._dict(receivable_account="AR")
        with patch("payment_recovery.payment_matching.today",return_value=day):
            self.assertTrue(valid_payment(payment, promise, settings))
            for value in (dict(docstatus=2),dict(company="B"),dict(party="D"),dict(paid_from="Other")):
                self.assertFalse(valid_payment(frappe._dict({**payment,**value}), promise, settings))
        for paid, status in [(100,"Completed"), (50,"Partially Paid"), (0,"Due Today")]:
            self.assertEqual(calculate_status(100,paid,day,day)["commitment_status"],status)

    @patch.object(frappe, "get_system_settings", return_value="Commercial Rounding")
    def test_submitted_receipt_then_cancel_restores_open_promise(self, rounding):
        from payment_recovery import payment_matching as matching
        day = date(2026, 12, 17)
        prior = date(2026, 12, 16)
        settings = frappe._dict(company="Demo",receivable_account="AR")
        account = frappe._dict(company="Demo",customer="C",recovery_status="Active")
        promise = frappe._dict(name="P",company="Demo",customer="C",recovery_account="A",
            commitment_status="Upcoming",promised_amount=100,commitment_date=prior,promised_date=day)
        receipt = frappe._dict(name="R",company="Demo",party_type="Customer",party="C",docstatus=1,
            paid_from="AR",payment_type="Receive",posting_date=day,is_opening="No",
            paid_from_account_currency="PKR",paid_to_account_currency="PKR",base_received_amount=100)
        allocations = []
        def get_doc(dt, name=None):
            if isinstance(dt, dict):
                self.assertEqual(dt["doctype"], matching.ALLOCATION)
                allocation = frappe._dict(dt, name="Link", insert=MagicMock(), save=MagicMock())
                allocations.append(allocation)
                return allocation
            if dt == matching.ACCOUNT:
                return account
            if dt == matching.ALLOCATION:
                return allocations[0]
            self.assertEqual(dt, matching.COMMITMENT)
            return promise
        db = MagicMock()
        db.get_value.return_value = "PKR"
        db.exists.return_value = False
        with (patch.object(frappe,"db",db), patch.object(frappe,"get_doc",side_effect=get_doc),
              patch.object(frappe,"get_all",side_effect=lambda dt, **kw: allocations if dt == matching.ALLOCATION else []),
              patch.object(matching,"get_payment",return_value=receipt),
              patch.object(matching,"get_candidate_payments",return_value=[receipt]),
              patch.object(matching,"today",return_value=day), patch.object(matching,"now_datetime",return_value=day),
              patch("payment_recovery.commitments.service.save_financial_update",
                    side_effect=lambda doc, values: doc.update(values))):
            matching.process_commitment("P", settings, dry_run=False)
            self.assertEqual(promise.commitment_status, "Completed")
            allocations[0].insert.assert_called_once()
            receipt.docstatus = 2
            matching.process_commitment("P", settings, dry_run=False)
            self.assertEqual(allocations[0].allocation_status, "Reversed")
            self.assertEqual(promise.remaining_amount, 100)
            self.assertEqual(promise.commitment_status, "Due Today")
            db.commit.assert_not_called()

    def test_pending_orders_use_unbilled_company_amount_and_live_balance(self):
        from payment_recovery import dashboard
        account = frappe._dict(company="Demo", customer="C", outstanding_balance=999)
        settings = frappe._dict(company="Demo", receivable_account="AR")
        orders = [frappe._dict(name="SO1", transaction_date="2026-01-01", base_grand_total=10000, per_billed=25),
                  frappe._dict(name="SO2", transaction_date="2026-01-02", base_grand_total=2000, per_billed=0)]
        with (patch.object(frappe, "has_permission", return_value=True) as permitted,
              patch.object(frappe, "get_list", return_value=orders) as visible,
              patch.object(frappe, "get_all", return_value=["SO1", "SO2"]) as names,
              patch.object(dashboard, "get_customer_balances", return_value=[frappe._dict(outstanding=45000)]) as live):
            projection = dashboard._pending_orders(account, settings)
            live.assert_called_once_with(settings, customer="C")
            self.assertEqual(visible.call_args.kwargs["filters"], {"company":"Demo","customer":"C",
                "docstatus":1,"status":["!=","Closed"],"per_billed":["<",100]})
            self.assertEqual(projection["items"][0]["remaining"], 7500)
            self.assertEqual(projection["pending"], 9500)
            self.assertEqual(projection["expected"], 54500)
            visible.return_value = []
            self.assertIsNone(dashboard._pending_orders(account, settings))
            names.return_value = []
            self.assertEqual(dashboard._pending_orders(account, settings)["expected"], 45000)
            permitted.return_value = False
            self.assertIsNone(dashboard._pending_orders(account, settings))
