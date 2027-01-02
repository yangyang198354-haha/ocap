"""扫描件上传预处理：EXIF 转正、安全缩放、方向检测、空白页跳过。

真实 OCR 服务在所有用例中被 mock；图像几何与编排逻辑均为真实代码。
"""
import io
import queue
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase
from PIL import Image, ImageDraw

from apps.cyber import parsers
from apps.cyber.parsers import ParseError, recognize_image, _gray_profile_ratio, _ocr_quality


def png_bytes(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def text_lines_page(width=1200, height=800, lines=22, line_height=10, gap=18):
    """白底 + 多条水平黑条模拟横排印刷文字行。"""
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    y = 30
    for _ in range(lines):
        draw.rectangle((40, y, width - 60, y + line_height), fill="black")
        y += line_height + gap
    return image


def pdf_with_pages(path, images):
    images[0].save(path, "PDF", save_all=True, append_images=images[1:], resolution=108.0)


class ProjectionOrientationTests(SimpleTestCase):
    def test_horizontal_lines_classified_horizontal(self):
        ratio = _gray_profile_ratio(text_lines_page())
        self.assertIsNotNone(ratio)
        self.assertGreaterEqual(ratio, parsers.ORIENTATION_H_RATIO)

    def test_vertical_lines_classified_vertical(self):
        vertical = text_lines_page().rotate(90, expand=True)
        ratio = _gray_profile_ratio(vertical)
        self.assertIsNotNone(ratio)
        self.assertLessEqual(ratio, parsers.ORIENTATION_V_RATIO)

    def test_blank_or_tiny_image_has_no_orientation(self):
        self.assertIsNone(_gray_profile_ratio(Image.new("RGB", (200, 200), "white")))
        self.assertIsNone(_gray_profile_ratio(Image.new("RGB", (10, 10), "white")))


class PrepareImageTests(SimpleTestCase):
    def test_exif_orientation_is_applied_before_ocr(self):
        source = Image.new("RGB", (400, 200), "white")
        exif = source.getexif()
        exif[274] = 6  # 顺时针 90° 才能正立
        buffer = io.BytesIO()
        source.save(buffer, format="JPEG", exif=exif)
        captured = []

        def fake_ocr(data, mime):
            captured.append(Image.open(io.BytesIO(data)))
            return "ok"

        with patch("apps.cyber.providers.ocr", side_effect=fake_ocr):
            text, blank = recognize_image(buffer.getvalue())
        self.assertEqual(text, "ok")
        self.assertFalse(blank)
        self.assertEqual(captured[0].size, (200, 400))

    def test_oversized_image_is_downscaled_to_safe_pixels(self):
        image = Image.new("RGB", (1600, 1200), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((100, 100, 1500, 1100), fill="black")
        captured = []

        def fake_ocr(data, mime):
            captured.append(Image.open(io.BytesIO(data)))
            return "ok"

        with patch("apps.cyber.providers.ocr", side_effect=fake_ocr):
            recognize_image(png_bytes(image))
        width, height = captured[0].size
        self.assertLessEqual(width * height, parsers.OCR_MAX_PIXELS)
        # 宽高比保持
        self.assertAlmostEqual(width / height, 1600 / 1200, places=2)

    def test_invalid_format_rejected(self):
        gif = io.BytesIO()
        Image.new("RGB", (4, 4), "white").save(gif, format="GIF")
        with self.assertRaisesRegex(ParseError, "IMAGE_LIMIT"):
            recognize_image(gif.getvalue())


class RecognizeImageTests(SimpleTestCase):
    def test_horizontal_page_ocr_once(self):
        with patch("apps.cyber.providers.ocr", return_value="横排文本") as ocr:
            text, blank = recognize_image(png_bytes(text_lines_page()))
        self.assertEqual(text, "横排文本")
        self.assertFalse(blank)
        self.assertEqual(ocr.call_count, 1)

    def test_vertical_page_ocr_both_directions_and_picks_best(self):
        vertical = text_lines_page().rotate(90, expand=True)
        answers = ["x", "这是方向正确的完整识别文本内容，包含足够多的有效字符"]
        with patch("apps.cyber.providers.ocr", side_effect=answers) as ocr:
            text, blank = recognize_image(png_bytes(vertical))
        self.assertEqual(ocr.call_count, 2)
        self.assertEqual(text, answers[1])
        self.assertFalse(blank)

    def test_blank_requires_empty_ocr_and_blank_pixels(self):
        white = png_bytes(Image.new("RGB", (800, 1100), "white"))
        with patch("apps.cyber.providers.ocr", return_value=""):
            text, blank = recognize_image(white)
        self.assertEqual(text, "")
        self.assertTrue(blank)

    def test_inked_page_with_empty_ocr_is_not_blank(self):
        image = Image.new("RGB", (800, 1100), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((100, 100, 700, 200), fill="black")  # 明显墨迹但模拟 OCR 失败
        with patch("apps.cyber.providers.ocr", return_value=""):
            text, blank = recognize_image(png_bytes(image))
        self.assertEqual(text, "")
        self.assertFalse(blank)

    def test_nonempty_ocr_on_white_image_is_accepted(self):
        # 像素空白但 OCR（如测试替身/异常检测）给出文本时，不静默丢弃。
        with patch("apps.cyber.providers.ocr", return_value="PDF UNIQUE FACT"):
            text, blank = recognize_image(png_bytes(Image.new("RGB", (10, 10), "white")))
        self.assertEqual(text, "PDF UNIQUE FACT")
        self.assertFalse(blank)

    def test_quality_score_counts_cjk_and_alnum_only(self):
        self.assertEqual(_ocr_quality("备案ABC123，。"), 8)


class ExtractPdfBlankTests(SimpleTestCase):
    def _extract(self, pages_spec):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scan.pdf"
            pdf_with_pages(path, [Image.new("RGB", (600, 840), "white") for _ in pages_spec])
            with patch("apps.cyber.parsers.isolated_pdf_page", side_effect=pages_spec):
                return parsers.extract(path)

    def test_blank_page_skipped_with_real_page_locator(self):
        pages = self._extract([{"blank": True}, "第二页正文内容"])
        self.assertEqual([locator for locator, _ in pages], ["page:2"])
        self.assertEqual(pages[0][1], "第二页正文内容")

    def test_all_blank_pages_raises_empty(self):
        with self.assertRaisesRegex(ParseError, "DOCUMENT_EMPTY_OR_LIMIT"):
            self._extract([{"blank": True}, {"blank": True}])

    def test_real_blank_pdf_child_returns_blank_marker(self):
        # 不经 mock 进程边界：直接在当前进程跑 _pdf_page，OCR 替身返回空。
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "blank.pdf"
            pdf_with_pages(path, [Image.new("RGB", (600, 840), "white")])
            output = queue.Queue()
            with patch("apps.cyber.providers.ocr", return_value=""):
                parsers._pdf_page(path.read_bytes(), 0, output)
            success, value = output.get_nowait()
        self.assertTrue(success)
        self.assertEqual(value, {"blank": True})


class ExtractImageTests(SimpleTestCase):
    def test_blank_image_skipped_and_document_empty_raises(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "blank.png"
            Image.new("RGB", (800, 1100), "white").save(path)
            with patch("apps.cyber.providers.ocr", return_value=""):
                with self.assertRaisesRegex(ParseError, "DOCUMENT_EMPTY_OR_LIMIT"):
                    parsers.extract(path)
