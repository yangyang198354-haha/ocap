"""MOD-SIG-04 / IFC-SIG-07：受限单据投影与逐页中文 A4 PDF。"""
import copy
import io
import os
import tempfile

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont

from apps.core.errors import ApiError
from .models import ApprovalInstance
from .signatures import render_signature_png


def build_approval_document(instance_id: int, viewer) -> dict:
    from .services import ApprovalEngine
    with transaction.atomic():
        instance = ApprovalInstance.objects.select_for_update().filter(id=instance_id).first()
        if instance is None:
            raise ApiError("NOT_FOUND", "审批实例不存在", 404)
        if not ApprovalEngine.can_view(instance, viewer):
            raise ApiError("FORBIDDEN", "无权下载该审批单", 403)
        timeline = ApprovalEngine.timeline(instance_id, viewer)
        if not timeline["has_signatures"]:
            raise ApiError("NO_SIGNED_ACTION", "此审批单尚未采集签字", 409)
        if not instance.document_snapshot:
            raise ApiError("PDF_EXPORT_FAILED", "签字单据快照缺失，无法导出", 503)
        document = copy.deepcopy(instance.document_snapshot)
        document.update({"instance_id": instance.id, "revision": instance.revision,
                         "status": instance.status, "submitted_at": instance.submitted_at,
                         "steps": timeline["steps"], "actions": timeline["actions"]})
        return document


def resolve_pdf_font() -> str:
    configured = getattr(settings, "APPROVAL_PDF_FONT_PATH", "")
    paths = [configured] if configured else [
        "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simsun.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    ]
    for path in paths:
        if not path or not os.path.isfile(path):
            continue
        try:
            font = ImageFont.truetype(path, 30)
            # 缺中文字库不能悄悄输出方框。
            if bytes(font.getmask("中文审批")) == bytes(font.getmask("\u0378" * 4)):
                continue
            return path
        except (OSError, ValueError):
            continue
    raise ApiError("PDF_FONT_UNAVAILABLE", "PDF中文字体不可用，请联系管理员配置字体", 503)


def _time(value):
    if value is None:
        return "未处理"
    if hasattr(value, "tzinfo"):
        return timezone.localtime(value).strftime("%Y-%m-%d %H:%M:%S")
    return str(value)


class _Pages:
    width, height, margin = 1654, 2339, 110

    def __init__(self, stream, font_path):
        self.stream, self.page, self.image = stream, 0, None
        self.font = ImageFont.truetype(font_path, 30)
        self.heading = ImageFont.truetype(font_path, 38)
        self.new()

    def new(self):
        self.image = Image.new("RGB", (self.width, self.height), "white")
        self.draw = ImageDraw.Draw(self.image)
        self.y = self.margin

    def flush(self):
        self.page += 1
        self.draw.text((self.margin, self.height - 70), f"审批记录  |  第 {self.page} 页",
                       font=self.font, fill="black")
        # [WEB: Pillow image-file-formats.html#pdf] append/resolution为现有Pillow公开参数。
        self.stream.seek(0)
        self.image.save(self.stream, format="PDF", resolution=200.0, append=self.page > 1)
        self.image.close()
        self.image = None

    def room(self, height):
        if self.y + height > self.height - self.margin:
            self.flush()
            self.new()

    def lines(self, value, font=None):
        font = font or self.font
        for paragraph in str(value if value is not None else "").split("\n"):
            line = ""
            for char in paragraph:
                candidate = line + char
                if line and self.draw.textlength(candidate, font=font) > self.width - 2 * self.margin:
                    yield line
                    line = char
                else:
                    line = candidate
            yield line

    def text(self, value, heading=False):
        font = self.heading if heading else self.font
        spacing = 58 if heading else 46
        for line in self.lines(value, font):
            self.room(spacing)
            self.draw.text((self.margin, self.y), line, font=font, fill="black")
            self.y += spacing

    def signature(self, action, step_name):
        label = (f"{step_name} | {action.get('signed_actor_label') or action['actor_label']} | "
                 f"{dict(APPROVAL_ACTIONS).get(action['action'], action['action'])} | {_time(action['acted_at'])}")
        label_lines = list(self.lines(label))
        # 固定签字块与签字人/动作/步骤同页；长意见已在块前完整输出。
        self.room(len(label_lines) * 46 + 245)
        self.text(label)
        if action.get("signature"):
            with Image.open(io.BytesIO(render_signature_png(action["signature"]))) as signature:
                self.image.paste(signature, (self.margin, self.y))
            self.y += 240
        elif action.get("signature_status") == "LEGACY_UNSIGNED":
            self.text("历史记录未采集签字")
        self.y += 14


APPROVAL_ACTIONS = [("SUBMIT", "提交"), ("APPROVE", "通过"), ("REJECT", "拒绝"), ("WITHDRAW", "撤回")]


def render_approval_pdf(document: dict):
    font = resolve_pdf_font()
    stream = tempfile.TemporaryFile(suffix=".pdf")
    pages = None
    try:
        pages = _Pages(stream, font)
        pages.text("赛博红枫 · 平台签字审批记录", heading=True)
        pages.text(document["title"], heading=True)
        statuses = {"PENDING": "审批中", "APPROVED": "已通过", "REJECTED": "已拒绝", "WITHDRAWN": "已撤回"}
        for line in [f"审批单编号：{document['instance_id']}    单据编号：{document['subject_id']}",
                     f"单据类型：{document['type_label']}    审批轮次：{document['revision']}",
                     f"当前状态：{statuses.get(document['status'], document['status'])}",
                     f"发起人：{document['submitter_label']}",
                     f"提交时间：{_time(document['submitted_at'])}"]:
            pages.text(line)
        pages.text("单据内容", heading=True)
        pages.text("业务内容为本轮首次签字时的快照；审批状态及操作记录以导出时的平台数据为准。")
        for key, value in document.get("fields", []):
            pages.text(f"{key}：{value}")
        if document.get("details"):
            pages.text("业务明细", heading=True)
            for index, detail in enumerate(document["details"], 1):
                pages.text(f"明细 {index}", heading=True)
                for key, value in detail:
                    pages.text(f"{key}：{value}")
        pages.text("附件清单（原件另行下载）", heading=True)
        for item in document.get("attachments", []):
            pages.text(f"{item['name']}  |  {item['content_type']}  |  {item['size']} 字节")
        if not document.get("attachments"):
            pages.text("无附件")
        pages.text("审批过程", heading=True)
        steps = {step["order"]: step for step in document.get("steps", [])}
        for step in steps.values():
            pages.text(f"第 {step['order']} 步 · {step['name']} · "
                       f"{dict([('ANY', '或签'), ('ALL', '会签')]).get(step['strategy'], step['strategy'])} · "
                       f"{dict([('PENDING', '未开始'), ('ACTIVE', '进行中'), ('APPROVED', '已通过'), ('REJECTED', '已拒绝')]).get(step['status'], step['status'])}")
        for action in document.get("actions", []):
            step = steps.get(action.get("step_order"))
            if action.get("comment"):
                pages.text(f"审批意见（{action.get('signed_actor_label') or action['actor_label']}）：{action['comment']}")
            pages.signature(action, f"第 {step['order']} 步 · {step['name']}" if step else "审批记录")
        pages.flush()
        stream.seek(0)
        return stream
    except Exception as exc:
        if pages is not None and pages.image is not None:
            pages.image.close()
        stream.close()
        if isinstance(exc, ApiError):
            raise
        raise ApiError("PDF_EXPORT_FAILED", "PDF生成失败，请重试或联系管理员", 503) from exc
