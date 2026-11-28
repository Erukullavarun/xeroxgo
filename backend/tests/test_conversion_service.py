import os
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.services.conversion_service import ConversionService
from app.core.config import settings

def test_file_safety_checks():
    test_txt = settings.TEMP_DIR / "safe_test.txt"
    test_txt.write_text("Hello XeroxGo print system offline text.", encoding="utf-8")
    
    is_safe, msg = ConversionService.validate_file_safety(str(test_txt), "safe_test.txt")
    assert is_safe is True
    print("[PASS] Safe text file validated:", msg)
    
    # Test malicious executable rejection
    bad_exe = settings.TEMP_DIR / "fake_payload.pdf"
    bad_exe.write_bytes(b"MZ\x90\x00\x03\x00\x00\x00fake_windows_exe")
    is_safe_bad, msg_bad = ConversionService.validate_file_safety(str(bad_exe), "fake_payload.pdf")
    assert is_safe_bad is False
    print("[PASS] Blocked malicious executable pretending to be PDF:", msg_bad)

def test_text_to_pdf_and_page_count():
    test_txt = settings.TEMP_DIR / "sample_doc.txt"
    test_txt.write_text("Line 1\nLine 2\nLine 3\nXeroxGo Print Self-Service\n", encoding="utf-8")
    
    out_pdf = settings.TEMP_DIR / "converted_txt.pdf"
    ConversionService.convert_text_to_pdf(str(test_txt), str(out_pdf))
    assert out_pdf.exists()
    
    pages = ConversionService.get_pdf_page_count(str(out_pdf))
    assert pages >= 1
    print(f"[PASS] Text converted to PDF. Page count = {pages}")

def test_page_range_parsing():
    pages_all = ConversionService.parse_page_range("all", 10)
    assert pages_all == list(range(10))
    
    pages_odd = ConversionService.parse_page_range("odd", 6)
    assert pages_odd == [0, 2, 4]
    
    pages_even = ConversionService.parse_page_range("even", 6)
    assert pages_even == [1, 3, 5]
    
    pages_custom = ConversionService.parse_page_range("1-3, 5", 10)
    assert pages_custom == [0, 1, 2, 4]
    print("[PASS] Page range parsing ('all', 'odd', 'even', '1-3, 5') verified.")

if __name__ == "__main__":
    test_file_safety_checks()
    test_text_to_pdf_and_page_count()
    test_page_range_parsing()
    print("ALL CONVERSION SERVICE TESTS PASSED!")
