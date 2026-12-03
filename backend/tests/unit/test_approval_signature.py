"""GROUP_D unit / US382,386,387：严格笔画与真实图像输出。"""
import copy
import io
from unittest.mock import patch
from django.test import SimpleTestCase, override_settings, tag
from PIL import Image
from apps.approval.signatures import validate_drawing, render_signature_png
from apps.approval.pdf import resolve_pdf_font, render_approval_pdf
from apps.core.errors import ApiError
from tests.signature_support import DRAWING


@tag("unit", "approval_signature")
class SignatureDrawingTests(SimpleTestCase):
    def test_tc_unit_7001_valid_drawing_is_copied_and_normalized(self):
        """US382 / AC-382-04：规范化副本不修改输入。"""
        source = copy.deepcopy(DRAWING)
        source["strokes"][0][0][0] = 30.1234
        result = validate_drawing(source)
        self.assertEqual(result["strokes"][0][0][0], 30.12)
        result["strokes"][0][0][0] = 99
        self.assertEqual(source["strokes"][0][0][0], 30.1234)

    def test_tc_unit_7002_blank_single_click_zero_length_rejected(self):
        """US382 / AC-382-03。"""
        for strokes in [[], [[[1, 1]]], [[[1, 1], [1, 1]]], [[[1, 1], [2, 1]]]]:
            with self.subTest(strokes=strokes), self.assertRaises(ApiError):
                validate_drawing({**DRAWING, "strokes": strokes})

    def test_tc_unit_7003_nonfinite_bool_string_and_outside_rejected(self):
        """US382 / AC-382-03：畸形数据不成为签字。"""
        for coordinate in [float("nan"), float("inf"), True, "30", -1, 601, 10 ** 400]:
            value = copy.deepcopy(DRAWING); value["strokes"][0][0][0] = coordinate
            with self.subTest(value=str(coordinate)), self.assertRaises(ApiError):
                validate_drawing(value)

    def test_tc_unit_7004_schema_version_and_resource_limits(self):
        """US382 / AC-382-03。"""
        invalid = [{**DRAWING, "width": True}, {**DRAWING, "version": 2}, {**DRAWING, "url": "x"},
                   {**DRAWING, "strokes": [DRAWING["strokes"][0]] * 101},
                   {**DRAWING, "strokes": [[[1, 1]] * 2001]}]
        for value in invalid:
            with self.subTest(keys=list(value)), self.assertRaises(ApiError): validate_drawing(value)
        with self.assertRaises(ApiError) as caught:
            validate_drawing({**DRAWING, "strokes": [[p for _ in range(1000) for p in [[1, 1], [10, 10]]]] * 6})
        self.assertEqual(caught.exception.code, "SIGNATURE_TOO_LARGE")

    def test_tc_unit_7005_png_contains_actual_black_ink(self):
        """US383 / AC-383-02：预览是实际字迹，非空白成功。"""
        with Image.open(io.BytesIO(render_signature_png(DRAWING))) as image:
            self.assertEqual(image.size, (600, 240))
            self.assertEqual(image.crop((35, 40, 100, 100)).getextrema()[0][0], 0)
            self.assertEqual(image.getpixel((590, 230)), (255, 255, 255))

    @override_settings(APPROVAL_PDF_FONT_PATH="nonexistent-signature-font.ttf")
    def test_tc_unit_7006_missing_font_is_explicit_error(self):
        """US386 / AC-386-05：不降级成缺字PDF。"""
        with self.assertRaises(ApiError) as caught: resolve_pdf_font()
        self.assertEqual(caught.exception.code, "PDF_FONT_UNAVAILABLE")

    def test_tc_unit_7007_pdf_render_failure_returns_explicit_error(self):
        """US386 / AC-386-05。仅注入底层图像分配失败。"""
        with patch("PIL.Image.new", side_effect=OSError("test image allocation")):
            with self.assertRaises(ApiError) as caught: render_approval_pdf({})
        self.assertEqual(caught.exception.code, "PDF_EXPORT_FAILED")
