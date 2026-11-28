"""The policy balance sums the live DedRem rows only (OP-3355)."""

from django.test import TestCase

from claim.models import ClaimDedRem
from claim.services import processing_claim
from claim.test_helpers import create_test_claim, create_test_claimitem
from core.test_helpers import create_test_interactive_user
from insuree.test_helpers import create_test_insuree
from medical.test_helpers import create_test_item
from policy.services import ByInsureeRequest, ByInsureeService
from policy.test_helpers import create_test_policy2
from product.test_helpers import create_test_product


class PolicyBalanceDedRemTest(TestCase):
    def setUp(self):
        super().setUp()
        self.user = create_test_interactive_user()
        self.insuree = create_test_insuree()
        self.product = create_test_product("BALDR")
        self.policy, _ = create_test_policy2(self.product, self.insuree, link=True)
        item = create_test_item("D")
        self.claim = create_test_claim({"insuree_id": self.insuree.id})
        self.claim.health_facility.care_type = self.claim.health_facility.CARE_TYPE_BOTH
        self.claim.health_facility.save()
        create_test_claimitem(
            self.claim, "D", custom_props={"item_id": item.id}, product=self.product
        )

    def _policy_rows(self):
        request = ByInsureeRequest(chf_id=self.insuree.chf_id)
        return [
            row
            for row in ByInsureeService(self.user).build_query(request)
            if row.id == self.policy.id
        ]

    def test_archived_dedrem_rows_are_not_summed(self):
        self.assertEqual(processing_claim(self.claim, self.user, True), [])
        live_row = ClaimDedRem.objects.get(claim=self.claim, *ClaimDedRem.filter_validity())
        # An archived copy, as earlier versions left on every reprocessing.
        live_row.save_history()
        self.assertEqual(ClaimDedRem.objects.filter(claim=self.claim).count(), 2)

        rows = self._policy_rows()

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].total_rem_g, live_row.rem_g)
        self.assertEqual(rows[0].total_rem_op, live_row.rem_op)
        self.assertEqual(rows[0].total_ded_g, live_row.ded_g)
