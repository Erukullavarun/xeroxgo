# XeroxGo Customer Privacy Policy

## 1. Zero Personal Data Collection

XeroxGo is designed with privacy-by-default:
- **No Customer Accounts:** Customers never need to register, log in, or provide usernames.
- **No Phone Numbers or Emails:** No phone numbers, email addresses, or identifying personal data are collected or required.
- **No Trackers or Analytics:** The frontend contains zero Google Analytics, Meta pixels, or third-party tracking scripts.
- **No AI Document Analysis:** Customer documents are never sent to external AI services, language models, or cloud processors.

---

## 2. Local-Only Processing

All document conversions, collage compositions, page counts, and printing workflows execute **100% locally on the offline Raspberry Pi server**. At no point do customer documents leave the local shop premises.

---

## 3. Strict Automated Document Deletion Schedule

Customer files are automatically purged by the XeroxGo background cleanup worker:

1. **Abandoned Uploads:** If a customer uploads a file but does not submit a print order within **1 hour**, the file is permanently deleted from storage.
2. **Completed Print Orders:** Once a print order has been processed through the HP Smart Tank 585, the print-ready PDF and original uploads are automatically and permanently deleted after the configured retention period (default: **60 minutes**).
3. **Cancelled Orders:** If a customer cancels an order before printing starts, the files are deleted immediately.
4. **Temporary Conversion Artifacts:** Ephemeral files in `/storage/temporary/` older than 2 hours are purged on every cleanup cycle.
5. **CUPS Spooler Retention:** CUPS is configured with `PreserveJobFiles No` to ensure print job payloads are not retained on disk after printing.

---

## 4. Local Network Disclosures

When connecting via standard HTTP on the local Wi-Fi network, local network traffic is encrypted by the Wi-Fi network's WPA2/WPA3 passphrase. Because XeroxGo operates exclusively on a closed local subnet without public internet access, customer documents cannot be accessed from outside the shop premises.
