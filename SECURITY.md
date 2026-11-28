# XeroxGo Security Architecture & Threat Model

## 1. Local Network Threat Model

XeroxGo operates on a local, offline wireless network. All customer mobile devices joining the local Wi-Fi router are treated as **untrusted**.

### 1.1 Device Isolation (`ap_isolate=1`)
The local Wi-Fi access point is configured with client isolation (`ap_isolate=1`). Connected mobile phones cannot probe, scan, or communicate with other customers' phones on the subnet.

### 1.2 Firewall Access Controls (iptables)
The Raspberry Pi firewall (`local-server/firewall/iptables.rules`) strictly segments network interfaces:
- **Customer Wi-Fi Interface (`wlan0`):**
  - Allowed: Port 80 (HTTP for XeroxGo web portal), Port 53 (DNS for captive portal), Port 67 (DHCP).
  - **BLOCKED:** Port 22 (SSH), Port 631 (CUPS Administration), Port 8000 (Direct FastAPI backend), and all other management ports.
- **Dedicated Ethernet Interface (`eth0`):**
  - Restricted to shop owner maintenance only.

### 1.3 No Internet & No Cloud Exposure
The system does not expose any router port forwards, UPnP, or cloud connections. External internet attacks are impossible because the system has no WAN gateway.

---

## 2. File Upload Security

All customer uploads are treated as potentially malicious.

### 2.1 File Signature (Magic Bytes) Verification
Files are inspected for real binary header signatures matching their extension before processing:
- **PDF:** Must begin with `%PDF-`.
- **Images:** PNG (`\x89PNG\r\n\x1a\n`), JPEG (`\xff\xd8\xff`), WebP (`RIFF....WEBP`).
- **Office:** ZIP container (`PK\x03\x04`) or OLE compound (`\xd0\xcf\x11\xe0`).
- **Forbidden Binaries:** Files starting with Windows PE (`MZ`), Linux ELF (`\x7fELF`), script shebangs (`#!/bin/sh`), or HTML/script tags are rejected and quarantined immediately.

### 2.2 Sandboxed Document Conversion
LibreOffice runs with:
- Non-root dedicated `xeroxgo` user privileges.
- Execution of Office macros strictly disabled.
- Execution timeout enforced at 30 seconds to prevent denial-of-service hangs.
- Ephemeral sandboxed user profile in `/tmp`.

### 2.3 Antivirus Scanning (ClamAV)
Locally installed ClamAV daemon inspects converted payloads. Signatures can be updated offline via USB stick or trusted maintenance network.

---

## 3. Automatic Abuse Prevention Quotas

Because no online payments or administrator approval exist during daily operation, server-side limits prevent abusive resource consumption:

| Parameter | Limit | Purpose |
| :--- | :--- | :--- |
| **Max File Size** | 25 MB | Prevents storage exhaustion |
| **Max Order Files** | 20 files | Limits document processing load |
| **Max Order Size** | 100 MB | Safeguards system memory |
| **Max Sheets per Order** | 20 sheets | Prevents runaway paper consumption |
| **Max Copies** | 3 copies | Prevents mass unintended printing |
| **Active Orders / Session** | 2 active | Prevents queue monopolization |
| **Max Queue Length** | 50 orders | Protects queue memory |
| **Global Daily Limit** | 500 sheets | Prevents overnight ink depletion |

---

## 4. Digital Token Access Control

Each order generates two distinct identifiers:
1. **Public Digital Token (e.g. `X001`):** Displayed on public in-shop TV screens and queues. Contains zero personal metadata.
2. **Private Tracking Secret (24-byte cryptographically secure random token):** Embedded only in the customer's mobile browser URL. Prevents other customers from viewing, modifying, or cancelling another customer's order.
