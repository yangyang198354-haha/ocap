"""MOD-SIG-02 / IFC-SIG-01～04：受限笔画与本人单份模板。"""
import base64
import io
import json
import math
import uuid

from django.db import transaction
from PIL import Image, ImageDraw

from apps.accounts.models import User
from apps.core.errors import ApiError
from .models import ApprovalSignatureTemplate


def validate_drawing(value: object) -> dict:
    def invalid():
        raise ApiError("INVALID_SIGNATURE", "签字无效，请在签字区域手写姓名")

    if not isinstance(value, dict) or set(value) != {"version", "width", "height", "strokes"}:
        invalid()
    if any(type(value.get(k)) is not int or value[k] != n
           for k, n in (("version", 1), ("width", 600), ("height", 240))):
        invalid()
    strokes = value["strokes"]
    if not isinstance(strokes, list) or not 1 <= len(strokes) <= 100:
        invalid()
    points = 0
    length = 0.0
    result = []
    for stroke in strokes:
        if not isinstance(stroke, list) or not 2 <= len(stroke) <= 2000:
            invalid()
        points += len(stroke)
        if points > 10000:
            raise ApiError("SIGNATURE_TOO_LARGE", "签字笔画过多，请清空重写", 413)
        line = []
        for point in stroke:
            if not isinstance(point, (list, tuple)) or len(point) != 2:
                invalid()
            for coordinate, limit in zip(point, (600, 240)):
                if type(coordinate) not in (int, float):
                    invalid()
                try:
                    if not math.isfinite(coordinate) or not 0 <= coordinate <= limit:
                        invalid()
                except (ValueError, OverflowError):
                    invalid()
            xy = [round(point[0], 2), round(point[1], 2)]
            if line:
                length += math.hypot(xy[0] - line[-1][0], xy[1] - line[-1][1])
            line.append(xy)
        result.append(line)
    drawing = {"version": 1, "width": 600, "height": 240, "strokes": result}
    if len(json.dumps(drawing, separators=(",", ":")).encode()) > 256 * 1024:
        raise ApiError("SIGNATURE_TOO_LARGE", "签字内容过大，请清空重写", 413)
    if length < 8:
        invalid()
    return drawing


def render_signature_png(drawing: dict) -> bytes:
    drawing = validate_drawing(drawing)
    with Image.new("RGB", (600, 240), "white") as image:
        painter = ImageDraw.Draw(image)
        for stroke in drawing["strokes"]:
            painter.line([tuple(p) for p in stroke], fill="black", width=2, joint="curve")
        stream = io.BytesIO()
        image.save(stream, format="PNG")
        return stream.getvalue()


def signature_preview(drawing: dict) -> str:
    return "data:image/png;base64," + base64.b64encode(render_signature_png(drawing)).decode("ascii")


def template_view(row) -> dict:
    if row is None:
        return {"version": None, "drawing": None, "preview": None, "updated_at": None}
    return {"version": str(row.version), "drawing": row.drawing,
            "preview": signature_preview(row.drawing), "updated_at": row.updated_at}


def current_template(user_id: int):
    return ApprovalSignatureTemplate.objects.filter(user_id=user_id).first()


def check_template_version(row, expected_version) -> None:
    actual = str(row.version) if row else None
    if expected_version != actual:
        raise ApiError("SIGNATURE_TEMPLATE_CHANGED", "保存的签字已变更，请重新查看并确认", 409)


def save_template_locked(user_id: int, drawing: dict, expected_version):
    row = ApprovalSignatureTemplate.objects.select_for_update().filter(user_id=user_id).first()
    check_template_version(row, expected_version)
    if row is None:
        row = ApprovalSignatureTemplate(user_id=user_id)
    row.drawing = validate_drawing(drawing)
    row.version = uuid.uuid4()
    row.save()
    return row


def save_template(user_id: int, drawing: dict, expected_version):
    with transaction.atomic():
        User.objects.select_for_update().get(id=user_id)
        return save_template_locked(user_id, drawing, expected_version)


def delete_template(user_id: int, expected_version):
    with transaction.atomic():
        User.objects.select_for_update().get(id=user_id)
        row = ApprovalSignatureTemplate.objects.select_for_update().filter(user_id=user_id).first()
        if row is None:
            raise ApiError("SIGNATURE_TEMPLATE_CHANGED", "保存的签字已变更，请重新查看", 409)
        check_template_version(row, expected_version)
        row.delete()
