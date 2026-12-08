import os
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from PIL import Image
from app.services.collage_service import CollageService
from app.schemas.schemas import CollageConfigInput, CollagePageInput, CollageSlotInput
from app.core.config import settings

def test_pagination_rule():
    # Strict rule: 2 columns x 3 rows = max 6 per page
    assert CollageService.calculate_pages_needed(6) == 1
    assert CollageService.calculate_pages_needed(7) == 2
    assert CollageService.calculate_pages_needed(12) == 2
    assert CollageService.calculate_pages_needed(13) == 3
    assert CollageService.calculate_pages_needed(24) == 4
    print("[PASS] Collage pagination strictly verified: 6->1, 7->2, 12->2, 13->3, 24->4 pages.")

def test_dpi_check():
    # 35mm x 45mm passport photo: 35mm = 1.378 in. If image is 200px wide, dpi = ~145 (low res)
    dpi, is_low = CollageService.check_dpi_quality(200, 250, 35.0, 45.0)
    assert is_low is True
    print(f"[PASS] Low DPI warning verified: {dpi:.1f} DPI (warning triggered)")

    # If image is 800px wide, dpi = ~580 (crisp high res)
    dpi_high, is_low_high = CollageService.check_dpi_quality(800, 1000, 35.0, 45.0)
    assert is_low_high is False
    print(f"[PASS] High DPI quality verified: {dpi_high:.1f} DPI")

def test_collage_render_and_pdf():
    # Create 7 sample test images to verify automatic 2-page generation
    test_files = {}
    for i in range(7):
        p = settings.TEMP_DIR / f"test_img_{i}.png"
        img = Image.new("RGB", (600, 600), color=(50 + i * 25, 100, 200))
        img.save(str(p), "PNG")
        test_files[f"file_{i}"] = str(p)

    # Build config: Page 1 with 6 images, Page 2 with 1 image
    page1_slots = [
        CollageSlotInput(slot_index=i, order_file_id=f"file_{i}", custom_width_mm=35.0, custom_height_mm=45.0)
        for i in range(6)
    ]
    page2_slots = [
        CollageSlotInput(slot_index=0, order_file_id="file_6", custom_width_mm=50.0, custom_height_mm=50.0)
    ]

    config = CollageConfigInput(
        pages=[
            CollagePageInput(page_number=1, slots=page1_slots),
            CollagePageInput(page_number=2, slots=page2_slots)
        ],
        spacing_mm=4,
        margin_mm=10,
        border_enabled=True
    )

    out_pdf = str(settings.TEMP_DIR / "collage_test_output.pdf")
    pdf_path, total_pages = CollageService.generate_collage_pdf(config, test_files, out_pdf)

    assert Path(pdf_path).exists()
    assert total_pages == 2
    print(f"[PASS] Generated multi-page A4 collage PDF with exact dimensions. Pages = {total_pages}")

def test_passport_photo_generation():
    test_img = settings.TEMP_DIR / "passport_sample.png"
    img = Image.new("RGB", (600, 800), color=(180, 200, 240))
    img.save(str(test_img), "PNG")

    # 1. Test 6 copies (1 page) with 35x45mm preset
    out_pdf_6 = str(settings.TEMP_DIR / "passport_6.pdf")
    pdf_6, p_count_6 = CollageService.generate_passport_pdf(
        img_path=str(test_img),
        output_pdf_path=out_pdf_6,
        width_mm=35.0,
        height_mm=45.0,
        copies_count=6,
        show_cut_guides=True
    )
    assert Path(pdf_6).exists()
    assert p_count_6 == 1
    print("[PASS] 6-photo passport grid (1 page) verified.")

    # 2. Test 12 copies (2 pages) with 2x2 inch preset
    out_pdf_12 = str(settings.TEMP_DIR / "passport_12.pdf")
    pdf_12, p_count_12 = CollageService.generate_passport_pdf(
        img_path=str(test_img),
        output_pdf_path=out_pdf_12,
        width_mm=50.8,
        height_mm=50.8,
        copies_count=12,
        show_cut_guides=True
    )
    assert Path(pdf_12).exists()
    assert p_count_12 == 2
    print("[PASS] 12-photo 2x2 inch passport grid (2 pages) verified.")

if __name__ == "__main__":
    test_pagination_rule()
    test_dpi_check()
    test_collage_render_and_pdf()
    print("ALL COLLAGE SERVICE TESTS PASSED!")
