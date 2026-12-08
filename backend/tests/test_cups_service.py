import os
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.printer.cups_service import cups_service

def test_cups_capabilities():
    caps = cups_service.get_capabilities()
    assert caps.model == "HP Smart Tank 585"
    assert caps.supports_duplex is False
    assert "A4" in caps.paper_sizes
    assert "A3" not in caps.paper_sizes
    assert "monochrome" in caps.color_modes
    assert "color" in caps.color_modes
    print("[PASS] HP Smart Tank 585 capabilities verified:", caps.model)

def test_cups_status():
    status = cups_service.get_status()
    assert status.name == "HP_Smart_Tank_585"
    assert status.state in ["Available", "Busy", "Offline", "Paper required", "Queue paused", "Printing error"]
    print("[PASS] Status verified:", status.state, "-", status.status_message)

def test_job_submission():
    # Create a dummy test file
    test_pdf = Path(__file__).parent / "dummy.pdf"
    test_pdf.write_text("%PDF-1.4 ... test dummy")

    try:
        status = cups_service.get_status()
        if not status.is_online:
            try:
                cups_service.submit_job(
                    str(test_pdf),
                    title="Test Print Document",
                    copies=1,
                    color_mode="monochrome",
                    paper_size="A4",
                    quality="normal"
                )
                assert False, "Offline printer must reject direct job submission"
            except RuntimeError as e:
                print(f"[PASS] Offline printer safety verified (rejected with: {e})")
            return

        job_id, msg = cups_service.submit_job(
            str(test_pdf),
            title="Test Print Document",
            copies=1,
            color_mode="monochrome",
            paper_size="A4",
            quality="normal"
        )
        assert job_id > 0
        print(f"[PASS] Job submitted: ID={job_id}, msg={msg}")

        status_info = cups_service.query_job_status(job_id)
        assert "status" in status_info
        print(f"[PASS] Job status queried: {status_info['status']}")

        cancelled = cups_service.cancel_job(job_id)
        assert cancelled is True
        print("[PASS] Job cancellation verified.")
    finally:
        if test_pdf.exists():
            test_pdf.unlink()

if __name__ == "__main__":
    test_cups_capabilities()
    test_cups_status()
    test_job_submission()
    print("ALL CUPS SERVICE TESTS PASSED!")
