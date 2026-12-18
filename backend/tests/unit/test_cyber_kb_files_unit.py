"""TC-UNIT-KB: knowledge-base folder/document organization pure validators."""
from django.test import SimpleTestCase, tag

from apps.core.errors import ApiError
from apps.cyber import kb_folders


@tag("unit")
class CyberKbFileUnitTests(SimpleTestCase):
    def test_tc_unit_kb_001_validate_folder_name(self):
        """US-426,429 / AC-426-03,429-02: folder names must be non-blank 1-200 chars."""
        self.assertEqual(kb_folders.validate_folder_name("  法律法规  "), "法律法规")
        self.assertEqual(kb_folders.validate_folder_name("a" * 200), "a" * 200)
        for value in ("", "   ", "a" * 201, None, 12, ["x"]):
            with self.assertRaises(ApiError) as caught:
                kb_folders.validate_folder_name(value)
            self.assertEqual(caught.exception.code, "FOLDER_INVALID")
            self.assertEqual(caught.exception.status_code, 400)

    def test_tc_unit_kb_002_parse_folder_id(self):
        """US-426,428,435 / AC-426-02,428-03,435-03: folder ids accept int or decimal strings."""
        self.assertIsNone(kb_folders.parse_folder_id(None))
        self.assertEqual(kb_folders.parse_folder_id(7), 7)
        self.assertEqual(kb_folders.parse_folder_id("7"), 7)
        self.assertIsNone(kb_folders.parse_folder_id("root", allow_root_token=True))
        for value in (True, False, 0, -1, "0", "abc", "", 1.5):
            with self.assertRaises(ApiError) as caught:
                kb_folders.parse_folder_id(value)
            self.assertEqual(caught.exception.code, "FOLDER_INVALID")
        with self.assertRaises(ApiError):
            kb_folders.parse_folder_id("root")

    def test_tc_unit_kb_003_parse_expected_version(self):
        """US-432,435,437 / AC-432-03,435-01,437-02: optimistic version must be an integer."""
        self.assertEqual(kb_folders.parse_expected_version(1), 1)
        self.assertEqual(kb_folders.parse_expected_version("3"), 3)
        for value in (None, True, "", "abc", 1.5, []):
            with self.assertRaises(ApiError) as caught:
                kb_folders.parse_expected_version(value)
            self.assertEqual(caught.exception.code, "VERSION_REQUIRED")
            self.assertEqual(caught.exception.status_code, 400)
