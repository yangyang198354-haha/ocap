"""MOD-403 / IFC-414: bounded document extraction, executed by worker child."""
import io
import os
import time
import zipfile
import multiprocessing
from contextlib import closing
from pathlib import Path
from xml.etree import ElementTree

from PIL import Image, ImageOps

from . import providers
from .conf import MAX_FILE_BYTES


class ParseError(Exception):
    pass


# 扫描件图像预处理参数（可用环境变量覆盖；阈值由真实备案扫描件标定）。
# 树莓派本地 OCR 子进程 RSS 上限 640MB，密集表格在约 390 万像素时会触发
# LOCAL_RESOURCE_LIMIT；180 万像素（约 1600 宽）在表格页验证可读且稳定。
OCR_MAX_PIXELS = int(os.environ.get("CYBER_OCR_MAX_PIXELS", "1800000"))
# 暗像素占比低于该值且 OCR 无文本时，判定为空白页（实测纯边框空白页约 0.02%，
# 文字页不低于 1%）。必须与 OCR 空结果同时成立，避免误删有内容但识别失败的页。
BLANK_DARK_RATIO = float(os.environ.get("CYBER_BLANK_DARK_RATIO", "0.004"))
# 行/列投影间隙率比值：>=1.2 文字行水平排列；<=0.8 文字行竖直排列（需旋转 90°）；
# 中间区间不做旋转，交给 OCR 自带的 0/180 方向分类。实测真实样本分离度为
# 侧躺 0.21~0.50、正立 1.46~3.70。
ORIENTATION_H_RATIO = 1.2
ORIENTATION_V_RATIO = 0.8
_PROFILE_WIDTH = 1000
_INK_THRESHOLD = 160
_MIN_INK_PIXELS = 20
# 单页 PDFium 子进程超时：侧躺页最坏要顺/逆时针各 OCR 一次，默认放宽到 90 秒。
PDF_PAGE_TIMEOUT = int(os.environ.get("CYBER_PDF_PAGE_TIMEOUT", "90"))


def _gray_profile_ratio(image):
    """行投影间隙率 / 列投影间隙率；无法判定（极小图/无墨迹）返回 None。"""
    import numpy as np
    gray = image.convert("L")
    if gray.width > _PROFILE_WIDTH:
        gray = gray.resize((_PROFILE_WIDTH, round(gray.height * _PROFILE_WIDTH / gray.width)))
    mask = np.asarray(gray) < _INK_THRESHOLD
    if int(mask.sum()) < _MIN_INK_PIXELS:
        return None
    rows = mask.sum(axis=1).astype(float)
    cols = mask.sum(axis=0).astype(float)

    def gap_rate(profile):
        mean = profile.mean()
        return float((profile < mean * 0.15).mean()) if mean > 0 else 1.0

    col_gap = gap_rate(cols)
    if col_gap <= 0:
        return None
    return gap_rate(rows) / col_gap


def _is_blank_image(image):
    """暗像素占比低于阈值视为空白（调用方需同时确认 OCR 无文本）。"""
    import numpy as np
    gray = image.convert("L")
    if gray.width > _PROFILE_WIDTH:
        gray = gray.resize((_PROFILE_WIDTH, round(gray.height * _PROFILE_WIDTH / gray.width)))
    return float((np.asarray(gray) < _INK_THRESHOLD).mean()) < BLANK_DARK_RATIO


def _ocr_quality(text):
    """两个旋转方向的 OCR 结果质量分：有效中日韩字符与字母数字数量。"""
    return sum(1 for ch in text if ("\u4e00" <= ch <= "\u9fff") or ch.isalnum())


def _prepare_image(data):
    """格式校验 + EXIF 方向转正 + 像素安全缩放，返回 RGB PIL 图像。"""
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ("PNG", "JPEG"):
                raise ParseError("IMAGE_LIMIT")
            image.verify()
        with Image.open(io.BytesIO(data)) as image:
            image = ImageOps.exif_transpose(image).convert("RGB")
            width, height = image.size
            pixels = width * height
            if pixels > OCR_MAX_PIXELS:
                scale = (OCR_MAX_PIXELS / pixels) ** 0.5
                image = image.resize(
                    (max(1, round(width * scale)), max(1, round(height * scale))),
                    Image.LANCZOS)
            return image
    except ParseError:
        raise
    except Exception:
        # 损坏文件、PIL 解压炸弹（DecompressionBomb）等统一为格式/尺寸错误。
        raise ParseError("IMAGE_LIMIT") from None


def recognize_image(data):
    """预处理并 OCR 一张图片。

    返回 (text, blank)：blank=True 表示 OCR 无文本且像素证据表明是空白页，
    调用方应跳过该页；有墨迹但 OCR 为空时 blank=False，保留上层失败语义。
    扫描件内容侧躺（投影判定为竖直文字行）时，对顺/逆时针两个方向各 OCR 一次，
    取有效字符更多的结果。
    """
    image = _prepare_image(data)
    ratio = _gray_profile_ratio(image)
    candidates = (90, -90) if ratio is not None and ratio <= ORIENTATION_V_RATIO else (0,)
    best_text, best_score = "", -1
    for angle in candidates:
        candidate = image if angle == 0 else image.rotate(angle, expand=True)
        buffer = io.BytesIO()
        candidate.save(buffer, format="PNG")
        text = providers.ocr(buffer.getvalue(), "image/png")
        if not isinstance(text, str):
            text = ""
        score = _ocr_quality(text)
        if score > best_score:
            best_text, best_score = text, score
    if best_text.strip():
        return best_text.strip(), False
    return "", _is_blank_image(image)


class PageText(str):
    partial = False


class ExtractedPages(list):
    partial = False


def _pdf_page(data, index, output):
    try:
        import pypdfium2 as pdfium
        with pdfium.PdfDocument(data) as document:
            with closing(document[index]) as page:
                with closing(page.get_textpage()) as textpage:
                    text = textpage.get_text_range().strip()
                width, height = page.get_size()
                if width <= 0 or height <= 0:
                    raise ParseError("PAGE_INVALID")
                scale = min(1.5, (3_900_000 / (width * height)) ** 0.5)
                visual, partial, image_blank = "", False, False
                # Text-only PDFs do not require an OCR engine. Mixed/scanned pages do.
                has_image = any(obj.type == 3 for obj in page.get_objects())
                if not text or has_image:
                    bitmap = page.render(scale=scale)
                    try:
                        rendered = io.BytesIO()
                        bitmap.to_pil().save(rendered, format="PNG")
                        try:
                            visual, image_blank = recognize_image(rendered.getvalue())
                        except Exception:
                            if not text:
                                raise
                            partial = True
                    finally:
                        bitmap.close()
                if image_blank and not text.strip():
                    # 纯扫描空白页：OCR 为空且像素证据支持空白，由主进程跳过。
                    output.put((True, {"blank": True}))
                    return
                text = "\n".join(part for part in (text, visual) if part.strip())
                if not text or len(text) > 200000:
                    raise ParseError("PAGE_EMPTY_OR_LIMIT")
                output.put((True, {"text": text, "partial": True} if partial else text))
    except Exception:
        output.put((False, "PAGE_FAILED"))


def isolated_pdf_page(data, index):
    import queue
    context = multiprocessing.get_context("spawn")
    output = context.Queue(maxsize=1)
    process = context.Process(target=_pdf_page, args=(data, index, output))
    process.start()
    try:
        try:
            success, value = output.get(timeout=PDF_PAGE_TIMEOUT)
        except queue.Empty:
            raise ParseError("PAGE_TIMEOUT") from None
        if not success:
            raise ParseError(value)
        if isinstance(value, dict):
            if value.get("blank"):
                return {"blank": True}
            text = PageText(value["text"])
            text.partial = bool(value.get("partial"))
            return text
        return value
    finally:
        if process.is_alive():
            process.terminate()
        process.join(timeout=1)
        if process.is_alive():
            process.kill()
            process.join()
        output.close()


def plain_text(data):
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError as exc:
        raise ParseError("TEXT_INVALID") from exc
    if not text.strip() or chr(0) in text or len(text) > 3_500_000:
        raise ParseError("TEXT_INVALID")
    return text


def docx_body(root):
    """A Word run changes formatting. Only paragraph boundaries start a new paragraph."""
    parts = []
    for node in root.iter():
        tag = node.tag.rsplit('}', 1)[-1]
        if tag == 'p' and parts:
            parts.append('\n')
        elif tag == 't' and node.text:
            parts.append(node.text)
        elif tag in ('br', 'cr', 'tab'):
            parts.append(' ')
    return ''.join(parts)


def extract(path, *, docx_text_only=False):
    source = Path(path)
    if source.stat().st_size > MAX_FILE_BYTES:
        raise ParseError("FILE_LIMIT")
    data = source.read_bytes()
    deadline = time.monotonic() + 280
    pages = ExtractedPages()
    if source.suffix.lower() == '.txt':
        pages.append(('text:1', plain_text(data)))
        return pages
    if docx_text_only and not data.startswith(b"PK"):
        raise ParseError("DOCX_INVALID")
    if data.startswith(b"%PDF-"):
        import pypdfium2 as pdfium
        with pdfium.PdfDocument(data) as document:
            if not 1 <= len(document) <= 100:
                raise ParseError("PAGE_LIMIT")
            for index in range(len(document)):
                if time.monotonic() > deadline:
                    raise ParseError("PARSE_TIMEOUT")
                text = isolated_pdf_page(data, index)
                if isinstance(text, dict) and text.get("blank"):
                    # 空白扫描页不计入页序列，locator 仍保留真实页码。
                    continue
                pages.partial = pages.partial or getattr(text, "partial", False)
                pages.append((f"page:{index + 1}", text))
    elif data.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > 500 or sum(row.file_size for row in entries) > 30 * 1024 * 1024:
                raise ParseError("DOCX_LIMIT")
            if "word/document.xml" not in archive.namelist():
                raise ParseError("DOCX_INVALID")
            for row in entries:
                if row.filename.endswith((".xml", ".rels")):
                    xml = archive.read(row)
                    if b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper():
                        raise ParseError("XML_ENTITY_REJECTED")
                    root = ElementTree.fromstring(xml)
                    if any(node.attrib.get("TargetMode") == "External" for node in root.iter()):
                        raise ParseError("DOCX_EXTERNAL_REJECTED")
                    if row.filename == "word/document.xml":
                        text = docx_body(root)
                        if text.strip():
                            pages.append(("body", text))
                elif not docx_text_only and row.filename.startswith("word/media/"):
                    text, blank = recognize_image(archive.read(row))
                    if not blank:
                        pages.append(("embedded:" + str(len(pages) + 1), text))
    else:
        text, blank = recognize_image(data)
        if not blank:
            pages.append(("image:1", text))
    if not pages or any(not text.strip() for _, text in pages) or sum(len(text) for _, text in pages) > 3_500_000:
        raise ParseError("DOCUMENT_EMPTY_OR_LIMIT")
    return pages
