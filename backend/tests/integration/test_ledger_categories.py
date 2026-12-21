import json
from datetime import date

from apps.ledger.models import LedgerCategory, LedgerEntry
from tests.integration.test_multi_account_ux_api import MultiAccountBase, income_csv, invoice


class LedgerCategoryTests(MultiAccountBase):
    def test_dictionary_and_access(self):
        url = "/admin/ledger/categories"
        _, token = self.make_admin()
        rows = self.assert_ok(self.api("get", "/ledger/categories", token=self.chair_token)).json()
        self.assertEqual(len(rows), 21)
        self.assertEqual(sum(r["direction"] == "EXPENSE" for r in rows), 11)
        self.assertEqual(rows[0]["name"], "办公及日常费用")
        payload = {"name": "其他测试", "direction": "INCOME"}
        self.assert_error(self.api("post", url, payload, token=self.chair_token), 403)
        rows = self.assert_ok(self.api("post", url, payload, token=token)).json()
        self.assert_error(self.api("post", url, payload, token=token), 400)
        pk = rows[-1]["id"]
        rows = self.assert_ok(self.api("patch", f"{url}/{pk}", {"move": "up"}, token=token)).json()
        self.assertEqual(rows[-2]["id"], pk)
        self.assert_ok(self.api("patch", f"{url}/{pk}", {"enabled": False}, token=token))
        self.assertNotIn(pk, [r["id"] for r in self.api("get", "/ledger/categories", token=self.chair_token).json()])
        self.assert_error(self.api("post", "/admin/income/sheets", {"records": [
            {"category": payload["name"], "amount": "1.00", "occurred_on": "2025-02-01"}
        ]}, token=self.chair_token), 400)

    def test_claim_validation_and_snapshot(self):
        data = {"amount": "90.00", "reason": "维修", "occurred_on": str(date.today()),
                "invoice_ids": [str(invoice(self.chair).pk)], "approval_flow_id": self.expense_flow.pk}
        for bad in ["", "利息收入", "任意类型"]:
            self.assert_error(self.api("post", "/claims/reimbursements", {**data, "category": bad},
                                       token=self.chair_token), 400)
        data["category"] = "公共设施维修"
        row = self.assert_ok(self.api("post", "/claims/reimbursements", data, token=self.chair_token), 201).json()
        LedgerCategory.objects.filter(name=data["category"]).update(enabled=False)
        self.approve(row["approval_instance_id"])
        self.assertEqual(LedgerEntry.objects.get(source_type="claim", source_id=row["id"]).entry_type,
                         data["category"])

    def test_income_map_rechecked(self):
        def upload(path, mapping, **extra):
            rows = [["2025-02-01", "11.00", "旧分类", "经营", ""]]
            return self.upload("/admin/income/sheets/" + path, {"file": income_csv(rows),
                               "account_id": self.account_b.pk, "category_map": json.dumps(mapping), **extra},
                               token=self.chair_token)

        self.assertEqual(self.assert_ok(upload("preview", {})).json()["unmatched"], ["旧分类"])
        self.assert_error(upload("import", {}), 400)
        selected = {"旧分类": "公共收益"}
        preview = self.assert_ok(upload("preview", selected)).json()
        self.assert_error(upload("import", {"旧分类": "利息收入"}, preview_id=preview["preview_id"]), 409)
        body = self.assert_ok(upload("import", selected, preview_id=preview["preview_id"]), 201).json()
        self.assertEqual(body["total_amount"], "11.00")
