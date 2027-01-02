"""MOD-403 / IFC-414: bounded document extraction, executed by worker child."""
import io
import time
import zipfile
import multiprocessing
from contextlib import closing
from pathlib import Path
from xml.etree import ElementTree

from PIL import Image

from . import providers
from .conf import MAX_FILE_BYTES


class ParseError(Exception):
    pass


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
                visual, partial = "", False
                # Text-only PDFs do not require an OCR engine. Mixed/scanned pages do.
                has_image = any(obj.type == 3 for obj in page.get_objects())
                if not text or has_image:
                    bitmap = page.render(scale=scale)
                    try:
                        rendered = io.BytesIO()
                        bitmap.to_pil().save(rendered, format="PNG")
                        try:
                            visual = image_text(rendered.getvalue())
                        except Exception:
                            if not text:
                                raise
                            partial = True
                    finally:
                        bitmap.close()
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
            success, value = output.get(timeout=30)
        except queue.Empty:
            raise ParseError("PAGE_TIMEOUT") from None
        if not success:
            raise ParseError(value)
        if isinstance(value, dict):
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


def image_text(data):
    with Image.open(io.BytesIO(data)) as image:
        if image.format not in ("PNG", "JPEG") or image.width * image.height > 4_000_000:
            raise ParseError("IMAGE_LIMIT")
        image.verify()
    with Image.open(io.BytesIO(data)) as image:
        target = io.BytesIO()
        image.convert("RGB").save(target, format="PNG")
        return providers.ocr(target.getvalue(), "image/png")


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
                    pages.append(("embedded:" + str(len(pages) + 1), image_text(archive.read(row))))
    else:
        pages.append(("image:1", image_text(data)))
    if not pages or any(not text.strip() for _, text in pages) or sum(len(text) for _, text in pages) > 3_500_000:
        raise ParseError("DOCUMENT_EMPTY_OR_LIMIT")
    return pages
