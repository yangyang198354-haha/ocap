"""GROUP_D 签字专项夹具；原始客户端不自动注入签字。"""
from copy import deepcopy
from apps.approval.models import ApprovalFlow, ApprovalStep, StepApprover
from apps.approval.services import ApprovalEngine
from apps.resolutions.models import Resolution
from tests.support import ApiTestBase

DRAWING = {"version": 1, "width": 600, "height": 240,
           "strokes": [[[30, 40], [80, 90], [150, 45]], [[170, 35], [200, 110]]]}


class SignatureCase(ApiTestBase):
    def setUp(self):
        super().setUp()
        self.chair, self.chair_token, _ = self.make_owner()
        self.make_seat(self.chair, "CHAIR")
        self.a, self.a_token, _ = self.make_owner()
        self.make_seat(self.a)
        self.b, self.b_token, _ = self.make_owner()
        self.make_seat(self.b)
        self.outsider, self.out_token = self.make_user()
        self.admin, self.admin_token = self.make_admin()

    def request(self, method, path, data=None, token=None):
        return getattr(self.client_for(token), method)(f"/api/v1{path}", data or {}, format="json")

    def flow(self, steps=None, scope="RESOLUTION"):
        flow = ApprovalFlow.objects.create(scope=scope, name="签字专项流程")
        for order, (strategy, users) in enumerate(steps or [("ANY", [self.a])], 1):
            step = ApprovalStep.objects.create(flow=flow, order=order, name=f"审核{order}", strategy=strategy)
            for user in users:
                StepApprover.objects.create(step=step, user=user)
        return flow

    def resolution(self, steps=None, title="中文签字测试单", content="正文内容"):
        flow = self.flow(steps)
        row = Resolution.objects.create(title=title, content=content, initiator=self.chair)
        instance = ApprovalEngine.submit(scope="RESOLUTION", subject_type="resolution", subject_id=row.id,
                                         flow_id=flow.id, submitter=self.chair)
        return row, instance

    def signed(self, instance, token=None, action="APPROVE", **overrides):
        instance.refresh_from_db()
        payload = {"action": action, "signature_confirmed": True, "step_order": instance.current_step_order,
                   "drawing": deepcopy(DRAWING), **overrides}
        return self.request("post", f"/approval/instances/{instance.id}/decision", payload, token or self.a_token)

    def template(self, token=None, drawing=None, expected=None):
        return self.request("put", "/approval/signature-template",
                            {"drawing": drawing or deepcopy(DRAWING), "expected_version": expected}, token or self.a_token)
