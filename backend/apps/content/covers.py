"""按已签名裁剪区域生成列表封面；原图不变，小图独立缓存。"""
import hashlib
import io
import json
import os
import tempfile
import warnings
from pathlib import Path

from django.conf import settings
from django.core import signing
from django.http import FileResponse
from django.utils import timezone
from PIL import Image, ImageOps, UnidentifiedImageError

from apps.core.errors import ApiError, NotFound
from .conf import ContentSettings

SALT = "ocap.content.cover.v1"
# 与微信公众号封面首图一致（2.35:1）
COVER_ASPECT = 2.35
COVER_CACHE_VERSION = 2


def normalize_crop(crop):
    if crop is None:
        return None
    if (not isinstance(crop, dict) or set(crop) != {"x", "y", "width", "height"}
            or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 1
                   for v in crop.values())
            or crop["width"] <= 0 or crop["height"] <= 0
            or crop["x"] + crop["width"] > 1 + 1e-8 or crop["y"] + crop["height"] > 1 + 1e-8):
        raise ApiError("INVALID_VALUE", "封面裁剪区域不合法", 400)
    return {key: float(crop[key]) for key in ("x", "y", "width", "height")}


def sign_cover_url(media_id, crop=None, *, ttl_seconds=None):
    expiry = int(timezone.now().timestamp()) + int(ttl_seconds or ContentSettings.get("content.media.url_ttl_seconds"))
    sig = signing.dumps({"m": str(media_id), "e": expiry, "c": normalize_crop(crop)}, salt=SALT, compress=True)
    prefix = settings.CONTENT_MEDIA_PATH_PREFIX.rstrip("/") or ""
    return f"{prefix}/content/media/{media_id}/cover?sig={sig}"


def verify_cover_sig(media_id, sig):
    try:
        if not sig or len(sig) > 1024:
            raise signing.BadSignature()
        payload = signing.loads(sig, salt=SALT)
        if (not isinstance(payload, dict) or payload.get("m") != str(media_id)
                or float(payload.get("e", 0)) < timezone.now().timestamp()):
            raise signing.BadSignature()
        return normalize_crop(payload.get("c"))
    except (signing.BadSignature, ValueError, TypeError, ApiError) as exc:
        raise ApiError("MEDIA_SIGNATURE_INVALID", "链接无效或已过期", 403) from exc


def _encode(image):
    transparent = "A" in image.getbands() and image.getchannel("A").getextrema()[0] < 255
    if not transparent:
        image = image.convert("RGB")
    kind, ext = ("PNG", "png") if transparent else ("JPEG", "jpg")
    for quality in (82, 74, 66):
        stream = io.BytesIO()
        image.save(stream, format=kind, quality=quality, optimize=True)
        data = stream.getvalue()
        if len(data) <= 150 * 1024 or transparent:
            return data, ext
    return data, ext


def serve_cover(request, media, crop):
    if media.media_type != "IMAGE":
        raise NotFound("封面图片不存在")
    original = Path(settings.MEDIA_ROOT) / media.storage_path
    if not original.is_file():
        raise NotFound("文件不存在")
    key = hashlib.sha256(json.dumps([media.sha256, crop, COVER_CACHE_VERSION], sort_keys=True).encode()).hexdigest()
    folder = Path(settings.MEDIA_ROOT) / "content_covers" / str(media.id)
    for ext in ("jpg", "png"):
        cached = folder / f"{key}.{ext}"
        if cached.is_file():
            return _response(cached)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(original) as opened:
                if opened.width * opened.height > 40_000_000:
                    raise ApiError("FILE_TOO_LARGE", "图片像素过大，无法生成封面", 413)
                image = ImageOps.exif_transpose(opened).convert("RGBA")
                image.info.clear()
                if crop:
                    w, h = image.size
                    image = image.crop((crop["x"] * w, crop["y"] * h,
                                        (crop["x"] + crop["width"]) * w,
                                        (crop["y"] + crop["height"]) * h))
                if not image.width or not image.height:
                    raise ApiError("INVALID_VALUE", "封面裁剪区域太小", 400)
                width = max(1, min(960, image.width, int(image.height * COVER_ASPECT)))
                height = max(1, round(width / COVER_ASPECT))
                image = ImageOps.fit(image, (width, height), method=Image.Resampling.LANCZOS)
                data, ext = _encode(image)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ApiError("IMAGE_INVALID", "图片无法读取，请重新上传有效图片", 400) from exc
    folder.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=folder, prefix=".tmp-", delete=False) as output:
            temp = output.name
            output.write(data)
        cached = folder / f"{key}.{ext}"
        os.replace(temp, cached)
    finally:
        if temp and os.path.exists(temp):
            os.remove(temp)
    return _response(cached)


def _response(path):
    response = FileResponse(path.open("rb"), content_type="image/png" if path.suffix == ".png" else "image/jpeg")
    response["Cache-Control"] = "private, max-age=300"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Disposition"] = "inline"
    return response
