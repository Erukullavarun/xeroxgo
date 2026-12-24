# Xerox Go — multi-shop demo
This isolated feature branch is a functional local demo. **Do not expose it publicly or store real customer documents.** It does not enable physical printing, use a payment gateway, or change the existing kiosk.

## Run
1. Python 3.12+, install dependencies: `python -m pip install -r requirements.txt`.
2. From this folder run `python -m uvicorn app:app --host 127.0.0.1 --port 8789`.
3. Open http://127.0.0.1:8789/owner; register two fictional stores with distinct emails and passwords.
4. Download each store's QR, open its customer link, upload fictional PDF/JPG/PNG/WebP, select layout, fit/fill, drag/zoom, color and copies. Preview the actual server-generated sheets and submit. Save private tracking ID.
5. In the dashboard, pair the demo agent. In a second terminal run `python demo_agent.py` and enter the generated key. The agent only simulates paper printing.
6. Review the job, click Print once, observe demo status; mark Ready. Track using private ID.

## Current scope
- Per-shop accounts and scoped job lists; preview before submission; 1, 2, 3, 4, 6 per sheet; copies, color, paper and orientation; photo drag, pinch, fit/fill, width in mm; downloadable QR; cash-only; owner approval and claimed-once simulation; locally persistent SQLite demo; private customer tracking.
- Dashboard alerts while page open (permission-based browser notifications, not background web push).
- Windows adapter is included as an unactivated integration scaffold (uses existing loopback kiosk, selects an allowed printer, sends prepared PDF, does not retry uncertain print). Physical printer, live agent endpoints, Word/Office conversion, full push notifications, production durable database and public security/limits/retention verification remain pending.
- The local QR points to the local server, not a public hosted URL. A public production deployment requires HTTPS and a configured public URL.
- Initial settings/preview and real printer hard margins can differ; validate on the actual shop printer before accepting customer jobs.
- Test with `python -m unittest discover -s tests -v`.

UI review follows [Unslop by Damir Sokolovsky](https://github.com/heydamir/unslop), CC BY 4.0.
