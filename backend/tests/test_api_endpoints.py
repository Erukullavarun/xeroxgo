import pytest
import os
import sys
import io
import asyncio
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from httpx import AsyncClient, ASGITransport
from app.main import app
from app.core.database import init_db

@pytest.mark.asyncio
async def test_api_workflow():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Health check
        res_health = await client.get("/api/health")
        assert res_health.status_code == 200
        health_data = res_health.json()
        assert health_data["status"] in ("healthy", "degraded")
        print("[PASS] GET /api/health:", health_data["status"])

        # 2. Capabilities
        res_caps = await client.get("/api/printer/capabilities")
        assert res_caps.status_code == 200
        caps = res_caps.json()
        assert caps["model"] == "HP Smart Tank 585"
        assert caps["supports_duplex"] is False
        print("[PASS] GET /api/printer/capabilities verified HP Smart Tank 585:", caps["model"])

        # 3. Printer Status
        res_stat = await client.get("/api/printer/status")
        assert res_stat.status_code == 200
        p_stat = res_stat.json()
        assert p_stat["state"] in ("Available", "Busy", "Offline", "Paper required", "Queue paused", "Printing error")
        print("[PASS] GET /api/printer/status:", p_stat["state"])

        # 4. Session Create
        res_sess = await client.post("/api/session", json={})
        assert res_sess.status_code == 200
        sess_data = res_sess.json()
        session_token = sess_data["session_token"]
        assert session_token.startswith("sess_")
        assert sess_data["tagline"] == "Scan. Customize. Print. Collect."
        print("[PASS] POST /api/session created session:", session_token[:15])

        # 5. File Upload (Text file)
        dummy_txt = io.BytesIO(b"Hello XeroxGo self-service offline printing test document.\nSecond line.\n")
        files = {"file": ("test_doc.txt", dummy_txt, "text/plain")}
        res_upload = await client.post("/api/files/upload", data={"session_token": session_token}, files=files)
        assert res_upload.status_code == 200
        upload_data = res_upload.json()
        file_id = upload_data["file_id"]
        assert upload_data["original_filename"] == "test_doc.txt"
        assert upload_data["page_count"] >= 1
        print("[PASS] POST /api/files/upload:", upload_data["original_filename"], f"(pages={upload_data['page_count']})")

        # 6. Live Print Preview
        res_prev = await client.post("/api/preview", json={
            "session_token": session_token,
            "file_ids": [file_id],
            "print_mode": "standard",
            "settings": {
                "color_mode": "monochrome",
                "paper_size": "A4",
                "copies": 1,
                "page_range": "all"
            }
        })
        assert res_prev.status_code == 200
        prev_data = res_prev.json()
        assert prev_data["total_pages"] >= 1
        assert prev_data["estimated_sheets"] >= 1
        print(f"[PASS] POST /api/preview: pages={prev_data['total_pages']}, sheets={prev_data['estimated_sheets']}")

        # 7. Print Submission (Strictly no admin approval required!)
        res_print = await client.post("/api/print", json={
            "session_token": session_token,
            "file_ids": [file_id],
            "print_mode": "standard",
            "settings": {
                "color_mode": "monochrome",
                "paper_size": "A4",
                "copies": 1,
                "page_range": "all"
            }
        })
        assert res_print.status_code == 200
        print_data = res_print.json()
        order_id = print_data["order_id"]
        token_num = print_data["token_number"]
        tracking_secret = print_data["tracking_secret"]
        assert token_num.startswith("X")
        assert print_data["status"] == "queued"
        print(f"[PASS] POST /api/print automatically queued Token {token_num} (Order ID={order_id[:10]}...)")

        # 8. Order Status Query
        res_order_stat = await client.get(f"/api/print/status/{order_id}?secret={tracking_secret}")
        assert res_order_stat.status_code == 200
        o_stat = res_order_stat.json()
        assert o_stat["token_number"] == token_num
        assert o_stat["status"] in ("queued", "printing", "completed")
        print(f"[PASS] GET /api/print/status/{order_id[:10]}: status={o_stat['status']}, message='{o_stat['status_message']}'")

        # 9. Queue Status Query
        res_q = await client.get("/api/queue/status")
        assert res_q.status_code == 200
        q_data = res_q.json()
        assert q_data["active_queue_length"] >= 1
        print(f"[PASS] GET /api/queue/status: active_queue_length={q_data['active_queue_length']}")

        # 10. Security: Reject unsafe file upload (e.g. .exe)
        bad_exe = io.BytesIO(b"MZ\x90\x00\x03\x00\x00\x00executable content")
        res_bad = await client.post("/api/files/upload", data={"session_token": session_token}, files={"file": ("malware.exe", bad_exe, "application/octet-stream")})
        assert res_bad.status_code in (400, 422), f"Executable file should have been rejected! Status: {res_bad.status_code}"
        print("[PASS] Security validation rejected malicious file upload.")

        # 11. Security & Abuse: Reject excessive copies (> max_copies_per_order)
        res_abuse_copies = await client.post("/api/print", json={
            "session_token": session_token,
            "file_ids": [file_id],
            "print_mode": "standard",
            "settings": {
                "color_mode": "monochrome",
                "paper_size": "A4",
                "copies": 99,  # Limit is 3
                "page_range": "all"
            }
        })
        assert res_abuse_copies.status_code in (400, 422)
        print("[PASS] Abuse protection rejected print order with 99 copies (limit is 3).")

        # 12. Cancel Order (if still in queue)
        if o_stat["status"] == "queued":
            res_cancel = await client.post(f"/api/print/cancel/{order_id}?secret={tracking_secret}")
            assert res_cancel.status_code == 200
            print("[PASS] POST /api/print/cancel successfully cancelled queued order.")

if __name__ == "__main__":
    asyncio.run(test_api_workflow())
    print("ALL API ENDPOINT TESTS PASSED SUCCESSFULLY!")
