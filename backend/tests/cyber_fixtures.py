"""Spawn-importable external OCR fake; actual PDFium/parser code remains real."""
def pdf_page_with_offline_ocr(data, index, output):
    from unittest.mock import patch
    from apps.cyber.parsers import _pdf_page
    with patch('apps.cyber.providers.ocr', return_value='PDF UNIQUE FACT 947'):
        _pdf_page(data, index, output)
