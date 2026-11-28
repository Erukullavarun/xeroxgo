# XeroxGo — Fully Offline Self-Service Printing System

> **Tagline:** *Scan. Customize. Print. Collect.*

A production-oriented, fully offline self-service printing system specifically engineered for the **HP Smart Tank 585 printer**, hosted on a **Raspberry Pi local server**.

Customers simply scan a QR code, connect to the shop's local Wi-Fi, upload documents, customize their printing preferences, and automatically print **without requiring administrator approval, internet access, laptops, or online payments**.

---

## 1. System Architecture

```
[ Customer Mobile Browser ]
             │ (Wi-Fi 2.4/5 GHz)
             ▼
[ Local Wi-Fi Router: XeroxGo-Local ]
             │ (Static LAN: 192.168.50.10)
             ▼
[ Raspberry Pi Web Server (Nginx) ]
             │ (HTTP / WebSocket)
             ▼
[ FastAPI Backend (Python 3.12 / SQLite WAL) ]
             │ (Background Printing Worker)
             ▼
[ Local CUPS Spooling Service (PyCUPS / IPP Everywhere) ]
             │ (Driverless IPP / USB)
             ▼
[ HP Smart Tank 585 All-in-One Printer ]
             │
             ▼
[ Printed Documents in Output Tray ]
```

---

## 2. Core Capabilities

- **Zero Administrator Approval:** Customer print requests are validated automatically by server-side abuse checks and enqueued directly to CUPS.
- **No Laptop or Desktop in Operation:** The entire application stack (Nginx, FastAPI, CUPS, SQLite, and workers) runs autonomously on a headless Raspberry Pi.
- **100% Offline Operation:** No internet connection, cloud APIs, external CDNs, or external fonts are required.
- **HP Smart Tank 585 Driverless IPP:** Native IPP Everywhere integration via CUPS with hardware-specific awareness:
  - Single-sided printing only (HP 585 has no duplex hardware).
  - Supported media: A4 (plain paper default), A6, B5, Letter, Legal, 4×6 Photo paper. Strictly no A3.
  - Color modes: Black & White (Monochrome), Grayscale, Full Color.
  - Quality modes: Draft (3), Normal (4), High Quality (5).
  - Status detection: Available, Busy, Offline, Paper required, Printing error, Queue paused.
- **6-Image Collage Editor (A4):**
  - Strictly 2 columns × 3 rows (maximum 6 images per page).
  - Automatic pagination: 1–6 images = 1 page; 7–12 images = 2 pages; 13–18 images = 3 pages; 24 images = 4 pages.
  - Unused slots remain clean blank background.
  - Physical sizing: Exact width & height in mm, cm, or inches with aspect ratio locking.
  - Physical presets: 35 × 45 mm (Passport photo), 50 × 50 mm (US Visa / 2×2 in), 50 × 70 mm, 4 × 6 in, 5 × 7 in, custom size, fit to cell.
  - Low resolution DPI warning (< 150 DPI).
- **Comprehensive Document & PDF Conversion:**
  - Formats: PDF, DOC, DOCX, XLS, XLSX, PPT, PPTX, JPG, JPEG, PNG, WEBP, TXT, HEIC.
  - Converted locally using sandboxed headless LibreOffice with disabled macros.
  - PDF tools: Merge, reorder, delete, rotate (90/180/270), and page range selection (`all`, `1-5`, `odd`, `even`).
- **Human-Designed Bilingual Interface:**
  - Clean white background, dark navy text, professional blue accents.
  - English and Telugu language toggle with locally bundled translation dictionaries.
  - Large mobile-friendly buttons and compact controls.
- **Digital Tokens & Queue Transparency:**
  - Sequential tokens like `X001`, `X002` with private 24-byte tracking secrets.
  - Customers can track live queue position, estimated wait time, and cancel before printing starts.
  - Dedicated `/tv` queue display mode for in-shop monitors.
- **Strict Abuse Prevention & Security:**
  - Rate limiting, magic byte header verification, and ClamAV scanning.
  - Default limits: max 25 MB per file, max 100 MB per order, max 20 sheets per order, max 3 copies, max 2 active orders per session.
  - Client Wi-Fi isolation (`ap_isolate=1`) and firewall blocking SSH/CUPS admin from customer phones.
- **Automatic Privacy Deletion:**
  - Abandoned uploads deleted after 1 hour.
  - Completed print documents permanently purged after 60 minutes.

---

## 3. Project Structure

```
xeroxgo/
├── frontend/                     # React 18, TypeScript Strict, Vite, Tailwind CSS
│   ├── src/
│   │   ├── components/           # Navbar, CollageEditor, ImageResizeEditor, LivePrintPreviewModal, Scanner
│   │   ├── pages/                # CustomerUploadPage, OrderTrackingPage, TvDisplayPage, AdminDashboardPage
│   │   ├── services/             # Typed API client for /api endpoints
│   │   ├── types/                # Strict TypeScript interfaces
│   │   └── utils/                # English and Telugu translation dictionaries
│   ├── dist/                     # Pre-compiled offline production build
│   └── package.json
│
├── backend/                      # Python 3.12, FastAPI, SQLAlchemy, PyCUPS, pypdf
│   ├── app/
│   │   ├── api/                  # All 13 Section 21 REST endpoints
│   │   ├── core/                 # Config, SQLite WAL database, security
│   │   ├── models/               # 12 SQLAlchemy models conforming to Section 20
│   │   ├── printer/              # CUPS & HP Smart Tank 585 driverless IPP service
│   │   ├── schemas/              # Pydantic validation schemas
│   │   ├── services/             # Conversion, Collage, Token, Pricing services
│   │   └── workers/              # Automatic background Print Worker & Privacy Cleanup Worker
│   ├── tests/                    # Comprehensive unit and integration test suite
│   ├── requirements.txt
│   └── xeroxgo.db
│
├── local-server/                 # Raspberry Pi OS Server Configurations
│   ├── nginx/                    # Nginx site config with mobile captive portal detection
│   ├── systemd/                  # xeroxgo-backend.service definition
│   ├── cups/                     # CUPS HP Smart Tank 585 printer template
│   ├── firewall/                 # iptables customer isolation rules
│   └── network/                  # hostapd (Wi-Fi AP) and dnsmasq (DHCP/DNS) configs
│
├── storage/                      # Local ephemeral file storage with restricted permissions
│   ├── uploads/                  # Raw customer uploads
│   ├── quarantine/               # Quarantined malicious files
│   ├── previews/                 # Rendered PDF page thumbnails and posters
│   ├── print-ready/              # Compiled A4 PDFs ready for CUPS
│   └── temporary/                # Ephemeral conversion workspaces
│
├── docs/                         # Raspberry Pi setup and hardware deployment guide
├── scripts/                      # Repeatable deployment, setup, QR, test, and backup scripts
├── .env.example                  # Environment configuration template
├── .gitignore
├── README.md
├── SECURITY.md                   # Security and threat model documentation
└── PRIVACY.md                    # Zero-retention customer privacy policy
```

---

## 4. Quickstart & Installation on Raspberry Pi

### Step 1: Install OS Dependencies & Configure Hardware
Follow the complete guide in [`docs/setup-guide.md`](file:///C:/Users/chint/.gemini/antigravity/scratch/xeroxgo/docs/setup-guide.md).

Run the master installation script:

```bash
sudo bash scripts/install.sh
```

### Step 2: Generate Physical In-Shop QR Code Posters

```bash
python3 scripts/generate-qr.py
```

Outputs:
- `storage/previews/qr_1_wifi_connect.png`: Customers scan to connect to Wi-Fi (`XeroxGo-Local`).
- `storage/previews/qr_2_open_website.png`: Customers scan to open `http://192.168.50.10`.

### Step 3: Run the Verification Test Suite

```bash
bash scripts/run-tests.sh
```

---

## 5. API Reference (Section 21)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/session` | Create or resume customer session (no login required) |
| `POST` | `/api/files/upload` | Upload document with magic bytes validation and page count |
| `DELETE`| `/api/files/{id}` | Delete uploaded document from session |
| `POST` | `/api/documents/convert` | Apply rotation, custom sizing, and page range filtering |
| `POST` | `/api/collage/generate` | Render 2×3 A4 photo collage with physical mm presets |
| `POST` | `/api/preview` | Generate live print preview PDF with sheet count and cost |
| `POST` | `/api/print` | Submit order, receive digital token (X001), auto-enqueue |
| `GET`  | `/api/print/status/{id}`| Live order status, queue position, and completion message |
| `POST` | `/api/print/cancel/{id}`| Cancel print job before physical printing starts |
| `GET`  | `/api/printer/status` | Read real-time HP Smart Tank 585 status from CUPS/IPP |
| `GET`  | `/api/printer/capabilities` | Read verified printer capabilities (color, sizes, qualities) |
| `GET`  | `/api/queue/status` | Public queue status for customer dashboard and in-shop TV |
| `GET`  | `/api/health` | System health check (CPU, RAM, disk, database, printer) |

---

## 6. License & Operation

Designed for autonomous in-shop operation. The system boots directly upon power connection and accepts print jobs unattended.
