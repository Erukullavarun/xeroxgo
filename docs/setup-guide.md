# XeroxGo — Raspberry Pi Setup & Hardware Deployment Guide

## 1. Hardware Requirements

- **Server:** Raspberry Pi 4 Model B (2GB or 4GB) or Raspberry Pi 5.
- **MicroSD Card:** 32GB+ Class 10 / Application Class A2.
- **Printer:** **HP Smart Tank 585 All-in-One Printer**.
- **Local Network Router:** Any standalone 2.4GHz/5GHz Wi-Fi router (e.g. TP-Link, D-Link). Active internet connection is **NOT** required during daily operation.
- **Cables:** Standard USB-B to USB-A cable (for optional USB connection) or local Wi-Fi connection.

---

## 2. Operating System Preparation

1. Download and open **Raspberry Pi Imager** on your computer.
2. Select **Raspberry Pi OS (64-bit)** (Debian Bookworm).
3. In OS Customization settings:
   - Hostname: `xeroxgo`
   - Username: `pi`
   - Set a strong local administrator password.
   - Enable SSH for initial headless setup.
4. Flash the MicroSD card and insert it into the Raspberry Pi.

---

## 3. Physical Installation & Wiring

```
[Customer Mobile]
       │ (Wi-Fi)
       ▼
[Local Wi-Fi Router: XeroxGo-Local]
       │ (Ethernet / Static IP: 192.168.50.10)
       ▼
[Raspberry Pi 4 / 5 Server]
       │ (Driverless IPP / USB)
       ▼
[HP Smart Tank 585 Printer]
```

1. Connect the Raspberry Pi's Ethernet port (`eth0`) to the local Wi-Fi router LAN port.
2. Connect the HP Smart Tank 585 to the same router via Wi-Fi or directly to the Raspberry Pi using a USB cable.
3. Power on the HP Smart Tank 585 and load standard **A4 plain paper** into the input tray. Ensure ink tanks are filled.
4. Power on the Raspberry Pi.

---

## 4. Software Installation

Log into the Raspberry Pi via SSH:

```bash
ssh pi@192.168.50.10
```

Clone or copy the XeroxGo repository:

```bash
cd /opt
sudo git clone <repository_url> xeroxgo
cd /opt/xeroxgo
```

Run the master automated installer:

```bash
sudo bash scripts/install.sh
```

The script will automatically:
- Install CUPS, LibreOffice, Nginx, ClamAV, Python 3.
- Create the dedicated non-root `xeroxgo` system user.
- Configure driverless IPP for HP Smart Tank 585.
- Build and bundle the React TypeScript frontend locally.
- Apply local network firewall rules (blocking SSH and CUPS from customer devices).
- Enable and start systemd automatic boot services.
- Generate physical QR codes for in-shop display.

---

## 5. Printing the In-Shop Posters

Print the two generated QR codes located in `/opt/xeroxgo/storage/previews/`:

1. **QR Code 1 (Wi-Fi):** `qr_1_wifi_connect.png`
   - Customers scan to join `XeroxGo-Local` network automatically.
2. **QR Code 2 (Website):** `qr_2_open_website.png`
   - Customers scan to open `http://192.168.50.10` in their browser.

Display these posters clearly beside the HP Smart Tank 585 printer.

---

## 6. Daily Operation (Zero Administration)

- **Power On:** Simply plug in the Raspberry Pi and printer. All services start automatically in under 40 seconds.
- **No Laptop / Desktop:** Neither a laptop nor an administrator computer is needed.
- **No Internet:** Operates 100% offline.
- **Unattended Customer Flow:**
  1. Customer scans QR code and joins Wi-Fi.
  2. Mobile browser opens XeroxGo website.
  3. Customer uploads document, chooses B&W or Color, and clicks **Print Now**.
  4. Digital token (e.g., `X001`) is issued.
  5. HP Smart Tank 585 prints automatically.
  6. Customer collects document from the output tray.
