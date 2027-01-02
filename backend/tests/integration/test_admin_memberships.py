from apps.residency.models import Membership
from tests.support import ApiTestBase


class AdminMembershipTests(ApiTestBase):
    path = "/admin/memberships"
    revoke = path + "/revoke"

    def setUp(self):
        super().setUp()
        _, self.admin = self.make_admin()
        self.head, self.token, self.unit = self.make_owner()
        self.row = Membership.objects.get(user=self.head)
        self.row.registry_owner = self.unit.owners.first()
        self.row.save()
        self.owner, _, _ = self.make_owner(unit=self.unit, role="OWNER")
        self.resident, _ = self.make_resident(self.unit)

    def get(self, **params):
        return self.assert_ok(self.api("get", self.path, params, token=self.admin)).json()

    def preview(self, row):
        return self.assert_ok(self.api("get", self.revoke, {"membership_id": row.id}, token=self.admin)).json()

    def submit(self, expected):
        return self.api("post", self.revoke, {"user_id": self.head.id, "unit_id": self.unit.id,
                                             "expected": expected}, token=self.admin)

    def test_group_paging_and_context(self):
        other = self.make_unit()
        Membership.objects.create(user=self.head, unit=other, role="HEAD", head_slot=1, source="REGISTRY")
        data = self.get(group_by="unit", page_size=1, page=2)
        self.assertEqual(data["totals"], {"relations": 4, "users": 3, "units": 2})
        self.assertEqual(data["count"], 2)
        group, = data["results"]
        self.assertEqual(group["total"], 3)
        self.assertEqual([m["role"] for m in group["members"]], ["HEAD", "OWNER", "RESIDENT"])
        self.assertEqual(self.get(user_id=self.head.id)["count"], 2)
        self.assertEqual(self.get(unit_id=self.unit.id)["count"], 3)
        data = self.get(name=self.row.registry_owner.name, role="RESIDENT", group_by="unit")
        self.assertEqual(data["role_counts"], {"HEAD": 2, "OWNER": 1, "RESIDENT": 1, "all": 4})
        self.assertEqual(data["totals"], {"relations": 1, "users": 1, "units": 1})
        group, = data["results"]
        self.assertEqual(group["total"], 3)
        resident, = group["members"]
        self.assertTrue(resident["same_unit_match"])
        self.assertEqual(resident["user"]["phone"], self.resident.phone)
        head, = self.get(q=self.row.registry_owner.name, unit_id=self.unit.id, role="HEAD")["results"]
        self.assertFalse(head["same_unit_match"])

    def test_preview_successor_and_seat(self):
        self.make_seat(self.head)
        self.make_owner(unit=self.unit, role="OWNER")
        expected = self.preview(self.row)["expected"]
        self.assertTrue(expected["seat_invalidated"])
        self.assertEqual(expected["new_head_id"], self.owner.id)
        self.assertEqual(self.get()["count"], 4)
        result = self.assert_ok(self.submit(expected)).json()
        self.assertEqual(result["new_head_id"], self.owner.id)
        self.assertTrue(result["seat_invalidated"])

    def test_changed_impact_or_replaced_relation_stops_write(self):
        expected = self.preview(self.row)["expected"]
        Membership.objects.get(user=self.owner).delete()
        self.assert_error(self.submit(expected), 409, "MEMBERSHIP_CHANGED")
        expected = self.preview(self.row)["expected"]
        self.assertIsNone(expected["new_head_id"])
        self.row.delete()
        Membership.objects.create(user=self.head, unit=self.unit, role="HEAD", head_slot=1, source="REGISTRY")
        self.assert_error(self.submit(expected), 409, "MEMBERSHIP_CHANGED")
        self.assertEqual(self.get(role="HEAD")["count"], 1)

    def test_preview_is_admin_only_and_resident_has_no_side_effects(self):
        resident = Membership.objects.get(user=self.resident)
        self.assertIn(self.api("get", self.revoke, {"membership_id": resident.id},
                               token=self.token).status_code, (401, 403))
        expected = self.preview(resident)["expected"]
        self.assertFalse(expected["seat_invalidated"])
        self.assertIsNone(expected["new_head_id"])
        self.assertEqual(self.get()["count"], 3)
