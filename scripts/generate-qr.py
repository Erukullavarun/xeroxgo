#!/usr/bin/env python3
"""
XeroxGo Offline QR Code Generator
Generates scannable physical QR codes for in-shop customer display:
- QR Code 1: Wi-Fi Auto-Connection (WPA2/WPA3: SSID & Password)
- QR Code 2: Local Web Server Access URL (e.g. http://10.110.89.80:8000 or http://192.168.50.10)
- Poster: Combined printable customer instructional poster with QR codes and step-by-step instructions.
"""

import os
import sys
import io
import socket
import qrcode
from pathlib import Path
from PIL import Image, ImageDraw

def get_local_ip() -> str:
    """Detects active local network IPv4 address."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

# Configuration
LOCAL_DETECTED_IP = get_local_ip()
SERVER_IP = os.getenv("XG_SERVER_IP", LOCAL_DETECTED_IP if LOCAL_DETECTED_IP != "127.0.0.1" else "10.110.89.80")
SERVER_PORT = os.getenv("XG_SERVER_PORT", "8000")

WIFI_SSID = os.getenv("XG_WIFI_SSID", "XeroxGo-Local")
WIFI_PASSWORD = os.getenv("XG_WIFI_PASSWORD", "printoffline")
WIFI_SECURITY = os.getenv("XG_WIFI_SECURITY", "WPA")

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "storage" / "previews"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def generate_wifi_qr(ssid: str, password: str, security: str = "WPA") -> Path:
    payload = f"WIFI:S:{ssid};T:{security};P:{password};;"
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(payload)
    qr.make(fit=True)

    img = qr.make_image(fill_color="#0a192f", back_color="#ffffff")
    out_path = OUTPUT_DIR / "qr_1_wifi_connect.png"
    img.save(str(out_path))
    return out_path

def generate_url_qr(server_ip: str, port: str = "8000"):
    url = f"http://{server_ip}" if port in ("80", "") else f"http://{server_ip}:{port}"
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=12,
        border=4,
    )
    qr.add_data(url)
    qr.make(fit=True)

    img = qr.make_image(fill_color="#1d4ed8", back_color="#ffffff")
    out_path = OUTPUT_DIR / "qr_2_open_website.png"
    img.save(str(out_path))
    
    # Also generate ascii version for terminal display
    buf = io.StringIO()
    qr.print_ascii(out=buf, invert=True)
    ascii_qr = buf.getvalue()
    
    return out_path, url, ascii_qr

def generate_poster(url: str, url_qr_path: Path) -> Path:
    """Generates an attractive A4 printable in-shop customer poster."""
    width, height = 1240, 1754
    poster = Image.new("RGB", (width, height), "#ffffff")
    draw = ImageDraw.Draw(poster)

    # Top header bar (Navy)
    draw.rectangle([(0, 0), (width, 240)], fill="#0a192f")
    draw.text((60, 50), "XeroxGo", fill="#ffffff")
    draw.text((60, 130), "Scan. Customize. Print. Collect.", fill="#93c5fd")
    draw.text((60, 180), "Self-Service Offline Printing — HP Smart Tank 585", fill="#cbd5e1")

    # Step instructions
    steps = [
        "1. Scan the QR code below with your phone camera.",
        "2. Open the XeroxGo printing page (No app or login needed).",
        "3. Upload your document or photo & customize print settings.",
        "4. Tap 'Print Now' to collect your printouts instantly."
    ]
    y_step = 290
    for s in steps:
        draw.text((80, y_step), s, fill="#1e293b")
        y_step += 50

    # Draw QR code in center
    qr_img = Image.open(str(url_qr_path)).resize((600, 600), Image.Resampling.LANCZOS)
    poster.paste(qr_img, ((width - 600) // 2, 540))

    # Border around QR code
    draw.rectangle([((width - 600) // 2 - 10, 530), ((width + 600) // 2 + 10, 1150)], outline="#cbd5e1", width=3)

    # Manual URL display
    draw.text(((width - 500) // 2, 1180), "Or open directly in your mobile browser:", fill="#64748b")
    draw.text(((width - 450) // 2, 1220), url, fill="#1d4ed8")

    # Bottom notice
    draw.rectangle([(60, 1340), (width - 60, 1650)], fill="#f8fafc", outline="#e2e8f0", width=2)
    draw.text((90, 1370), "FEATURES & SECURITY:", fill="#0a192f")
    features = [
        "• Automatic high-speed printing directly to HP Smart Tank 585.",
        "• 6-Image collage editor with physical dimensions (35x45mm, 2x2 in, etc.).",
        "• Complete local privacy — all customer files shredded after 60 minutes.",
        "• 100% offline — no cloud servers, no account registration, no tracking."
    ]
    y_feat = 1420
    for f in features:
        draw.text((110, y_feat), f, fill="#475569")
        y_feat += 45

    poster_path = OUTPUT_DIR / "qr_scan_to_print_poster.png"
    poster.save(str(poster_path))
    return poster_path

if __name__ == "__main__":
    print("==================================================")
    print("  XeroxGo Local Offline QR Code Generator")
    print("  Scan. Customize. Print. Collect.")
    print("==================================================")
    
    wifi_path = generate_wifi_qr(WIFI_SSID, WIFI_PASSWORD, WIFI_SECURITY)
    url_path, target_url, ascii_qr = generate_url_qr(SERVER_IP, SERVER_PORT)
    poster_path = generate_poster(target_url, url_path)

    print(f"\n[OK] Server URL: {target_url}")
    print(f"[OK] Website QR Code: {url_path}")
    print(f"[OK] Customer Poster: {poster_path}")
    print("\n--- SCAN TO OPEN XEROXGO ---")
    print(ascii_qr)
