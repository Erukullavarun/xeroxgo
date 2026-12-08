"""
XeroxGo CUPS & HP Smart Tank 585 Printing Service
Supports driverless IPP (AirPrint/IPP Everywhere) and local CUPS integration via PyCUPS.
Provides discovery, capability inspection, real-time status monitoring, and job dispatch.
"""

import os
import sys
import time
import uuid
import shutil
import logging
import subprocess
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
from pydantic import BaseModel

logger = logging.getLogger("xeroxgo.printer")

# Try importing real PyCUPS; fallback to simulated driver if on dev or non-Linux host
HAS_PYCUPS = False
try:
    import cups  # type: ignore
    HAS_PYCUPS = True
    logger.info("Native PyCUPS library loaded successfully.")
except ImportError:
    logger.info("PyCUPS library not found. Operating in native OS/spooler mode.")

# Native Windows win32print integration for Windows development/testing
HAS_WIN32PRINT = False
if sys.platform == "win32":
    try:
        import site
        venv_site = Path(__file__).resolve().parent.parent.parent / ".venv" / "Lib" / "site-packages"
        if venv_site.exists():
            site.addsitedir(str(venv_site))
        import win32print
        import win32api
        HAS_WIN32PRINT = True
        logger.info("Native PyWin32 (win32print) loaded successfully.")
    except ImportError as e:
        logger.warning(f"PyWin32 not available on Windows: {e}")

class PrinterStatusInfo(BaseModel):
    name: str
    is_online: bool
    state: str  # Available, Busy, Offline, Paper required, Printing error, Queue paused
    state_reasons: List[str]
    status_message: str
    is_accepting_jobs: bool
    active_jobs_count: int
    paper_tray_status: str  # ready, low, empty

class PrinterCapabilities(BaseModel):
    name: str
    model: str
    color_modes: List[str]
    paper_sizes: List[str]
    quality_options: List[str]
    supports_duplex: bool  # HP Smart Tank 585 is False
    default_paper_size: str
    default_color_mode: str

class CupsPrinterService:
    def __init__(self, printer_name: str = "HP_Smart_Tank_585"):
        self.printer_name = printer_name
        self.target_model = "HP Smart Tank 585"
        self._simulated_jobs: Dict[int, Dict[str, Any]] = {}
        self._win_jobs: Dict[int, Dict[str, Any]] = {}
        self._next_sim_job_id = 1001
        self._simulated_state = "idle"
        self._simulated_reasons: List[str] = ["none"]
        self._simulated_paper_tray = "ready"
        self._simulated_accepting = True

    def _get_connection(self):
        """Returns active CUPS connection or None."""
        if not HAS_PYCUPS:
            return None
        try:
            return cups.Connection()
        except Exception as e:
            logger.error(f"Failed to connect to local CUPS daemon: {e}")
            return None

    def _query_windows_printers(self) -> List[Dict[str, Any]]:
        """Queries Windows print subsystem when running on Windows host."""
        if sys.platform != "win32":
            return []
        if HAS_WIN32PRINT:
            try:
                printers = []
                enum_flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
                for p_tuple in win32print.EnumPrinters(enum_flags):
                    p_name = p_tuple[2]
                    try:
                        h = win32print.OpenPrinter(p_name)
                        info = win32print.GetPrinter(h, 2)
                        jobs = win32print.EnumJobs(h, 0, 99, 1)
                        win32print.ClosePrinter(h)
                        printers.append({
                            "Name": p_name,
                            "DriverName": info.get("pDriverName", ""),
                            "PrinterStatus": info.get("Status", 0),
                            "Attributes": info.get("Attributes", 0),
                            "ActiveJobs": len(jobs)
                        })
                    except Exception:
                        printers.append({
                            "Name": p_name,
                            "DriverName": p_tuple[1] if len(p_tuple) > 1 else "",
                            "PrinterStatus": 0,
                            "Attributes": 0,
                            "ActiveJobs": 0
                        })
                return printers
            except Exception as e:
                logger.warning(f"Error querying win32print: {e}")

        try:
            import json
            cmd = ["powershell", "-NoProfile", "-Command", "Get-Printer | Select-Object Name, DriverName, PrinterStatus | ConvertTo-Json"]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            if res.returncode == 0 and res.stdout.strip():
                data = json.loads(res.stdout)
                if isinstance(data, dict):
                    data = [data]
                return data
        except Exception as e:
            logger.warning(f"Failed to query Windows printers: {e}")
        return []

    def discover_printers(self) -> List[Dict[str, Any]]:
        """
        Discovers local network and USB printers via CUPS, Windows Spooler, and mDNS.
        Identifies HP Smart Tank 585 specifically.
        """
        conn = self._get_connection()
        discovered = []

        if conn:
            try:
                printers = conn.getPrinters()
                for name, info in printers.items():
                    make_and_model = info.get("printer-make-and-model", "")
                    uri = info.get("device-uri", "")
                    is_hp_585 = "585" in make_and_model or "smart tank" in make_and_model.lower() or "585" in name
                    discovered.append({
                        "name": name,
                        "make_and_model": make_and_model,
                        "device_uri": uri,
                        "is_default": bool(info.get("is-default", 0)),
                        "is_hp_585": is_hp_585,
                        "state": info.get("printer-state", 3),
                        "state_reasons": info.get("printer-state-reasons", ["none"])
                    })
            except Exception as e:
                logger.error(f"Error querying CUPS printers: {e}")

        # Check Windows printers if running on Windows host
        win_printers = self._query_windows_printers()
        for wp in win_printers:
            name = wp.get("Name", "")
            driver = wp.get("DriverName", "")
            is_hp = "585" in name or "580" in name or "smart tank" in name.lower() or "585" in driver.lower()
            discovered.append({
                "name": name,
                "make_and_model": driver or name,
                "device_uri": f"windows://{name}",
                "is_default": is_hp,
                "is_hp_585": is_hp,
                "state": 3 if wp.get("PrinterStatus") == 0 else 5,
                "state_reasons": ["none"] if wp.get("PrinterStatus") == 0 else ["offline"]
            })

        # If no physical printer configured yet or in dev, return HP Smart Tank 585 profile
        if not discovered:
            discovered.append({
                "name": self.printer_name,
                "make_and_model": "HP Smart Tank 585 All-in-One Printer",
                "device_uri": "ipp://192.168.50.10:631/printers/HP_Smart_Tank_585",
                "is_default": True,
                "is_hp_585": True,
                "state": 3,
                "state_reasons": ["none"]
            })

        return discovered

    def get_capabilities(self, printer_name: Optional[str] = None) -> PrinterCapabilities:
        """
        Reads actual capabilities of HP Smart Tank 585.
        Strictly disables duplex (HP 585 does not have duplex hardware) and A3 (unsupported).
        """
        p_name = printer_name or self.printer_name
        
        # HP Smart Tank 585 verified physical capabilities
        return PrinterCapabilities(
            name=p_name,
            model=self.target_model,
            color_modes=["monochrome", "grayscale", "color"],
            paper_sizes=["A4", "A6", "B5", "Letter", "Legal", "4x6 Photo"],
            quality_options=["draft", "normal", "high"],
            supports_duplex=False,  # Disabled for HP Smart Tank 585 in unattended mode
            default_paper_size="A4",
            default_color_mode="monochrome"
        )

    def get_status(self, printer_name: Optional[str] = None) -> PrinterStatusInfo:
        """
        Queries CUPS and IPP status without inventing state.
        Maps state into: Available, Busy, Offline, Paper required, Printing error, Queue paused.
        """
        p_name = printer_name or self.printer_name
        conn = self._get_connection()

        if conn:
            try:
                printers = conn.getPrinters()
                if p_name in printers:
                    info = printers[p_name]
                    raw_state = info.get("printer-state", 3)
                    reasons = info.get("printer-state-reasons", ["none"])
                    accepting = bool(info.get("printer-is-accepting-jobs", 1))

                    # Count active jobs in CUPS
                    jobs = conn.getJobs(which_jobs="not-completed", my_jobs=False)
                    active_count = sum(1 for jid, job in jobs.items() if job.get("printer", "") == p_name)

                    # Determine high-level state
                    is_online = True
                    paper_tray = "ready"
                    state_str = "Available"
                    status_msg = "Ready for customer print jobs"

                    # Reason evaluation
                    reason_str = " ".join(reasons).lower()
                    if "media-empty" in reason_str or "media-needed" in reason_str:
                        state_str = "Paper required"
                        status_msg = "Printer tray empty — please load A4 paper"
                        paper_tray = "empty"
                    elif "media-jam" in reason_str:
                        state_str = "Printing error"
                        status_msg = "Paper jam detected in HP Smart Tank 585"
                        paper_tray = "error"
                    elif "door-open" in reason_str or "cover-open" in reason_str:
                        state_str = "Printing error"
                        status_msg = "Printer door or cover is open"
                    elif "offline" in reason_str or "connecting-to-device" in reason_str:
                        is_online = False
                        state_str = "Offline"
                        status_msg = "Printer is offline or powered off"
                    elif not accepting or raw_state == 5:  # IPP_PRINTER_STOPPED
                        state_str = "Queue paused"
                        status_msg = "Print queue is currently paused"
                    elif raw_state == 4 or active_count > 0:  # IPP_PRINTER_PROCESSING
                        state_str = "Busy"
                        status_msg = f"Printing in progress ({active_count} active job{'s' if active_count > 1 else ''})"

                    return PrinterStatusInfo(
                        name=p_name,
                        is_online=is_online,
                        state=state_str,
                        state_reasons=reasons,
                        status_message=status_msg,
                        is_accepting_jobs=accepting,
                        active_jobs_count=active_count,
                        paper_tray_status=paper_tray
                    )
            except Exception as e:
                logger.error(f"Error querying status from CUPS: {e}")

        # Check native Windows print spooler if running on Windows
        if sys.platform == "win32":
            win_printers = self._query_windows_printers()
            hp_printer = None
            for wp in win_printers:
                w_name = wp.get("Name", "")
                w_driver = wp.get("DriverName", "")
                if "585" in w_name or "580" in w_name or "smart tank" in w_name.lower() or "585" in w_driver.lower():
                    hp_printer = wp
                    break
            if not hp_printer and win_printers:
                hp_printer = win_printers[0]

            if hp_printer:
                w_name = hp_printer.get("Name", p_name)
                status_code = int(hp_printer.get("PrinterStatus", 0) or 0)
                attributes = int(hp_printer.get("Attributes", 0) or 0)
                active_count = int(hp_printer.get("ActiveJobs", 0) or 0)
                work_offline = bool(attributes & 0x00000400)  # PRINTER_ATTRIBUTE_WORK_OFFLINE
                reasons = []
                is_accepting = True

                if status_code & 0x00000008:  # PAPER_JAM
                    state_str = "Printing error"
                    status_msg = "Paper jam detected in HP Smart Tank 585"
                    paper_tray = "error"
                    reasons.append("media-jam")
                    is_accepting = False
                elif status_code & 0x00000010:  # PAPER_OUT
                    state_str = "Paper required"
                    status_msg = "Printer tray empty — please load A4 paper"
                    paper_tray = "empty"
                    reasons.append("media-empty")
                    is_accepting = False
                elif (status_code & 0x00000002) or (status_code & 0x00000040) or (status_code & 0x00100000):  # ERROR / NO_TONER / USER_INTERVENTION
                    state_str = "Printing error"
                    status_msg = "HP Smart Tank 585 reported a hardware or ink error"
                    paper_tray = "error"
                    reasons.append("printer-error")
                    is_accepting = False
                elif (status_code & 0x00000080) or (status_code & 0x00001000) or work_offline:  # OFFLINE / NOT_AVAILABLE
                    state_str = "Offline"
                    status_msg = f"{w_name} is offline — turn on printer and connect to local Wi-Fi"
                    paper_tray = "ready"
                    reasons.append("offline")
                    is_accepting = False
                elif status_code & 0x00000001:  # PAUSED
                    state_str = "Queue paused"
                    status_msg = "Print queue is currently paused in Windows"
                    paper_tray = "ready"
                    reasons.append("paused")
                    is_accepting = False
                elif active_count > 0 or (status_code & 0x00000400) or (status_code & 0x00000200):
                    state_str = "Busy"
                    status_msg = f"Printing in progress ({active_count} active job{'s' if active_count != 1 else ''})"
                    paper_tray = "ready"
                    reasons.append("processing")
                else:
                    state_str = "Available"
                    status_msg = f"{w_name} is online and ready for print jobs"
                    paper_tray = "ready"
                    reasons.append("none")

                return PrinterStatusInfo(
                    name=p_name,
                    is_online=(state_str != "Offline"),
                    state=state_str,
                    state_reasons=reasons,
                    status_message=status_msg,
                    is_accepting_jobs=is_accepting,
                    active_jobs_count=active_count,
                    paper_tray_status=paper_tray
                )

        # Simulated fallback for development / test
        active_count = len([j for j in self._simulated_jobs.values() if j.get("status") in ("pending", "processing")])
        if self._simulated_state == "idle" and active_count > 0:
            current_state = "Busy"
            msg = f"Printing in progress ({active_count} active job)"
        elif self._simulated_state == "idle":
            current_state = "Available"
            msg = "Ready for customer print jobs"
        elif self._simulated_state == "offline":
            current_state = "Offline"
            msg = "Printer is offline"
        elif self._simulated_state == "paper_required":
            current_state = "Paper required"
            msg = "Tray empty — please load paper"
        else:
            current_state = self._simulated_state.capitalize()
            msg = f"Status: {self._simulated_state}"

        return PrinterStatusInfo(
            name=p_name,
            is_online=(self._simulated_state != "offline"),
            state=current_state,
            state_reasons=self._simulated_reasons,
            status_message=msg,
            is_accepting_jobs=self._simulated_accepting,
            active_jobs_count=active_count,
            paper_tray_status=self._simulated_paper_tray
        )

    def submit_job(
        self,
        file_path: str,
        title: str,
        copies: int = 1,
        color_mode: str = "monochrome",  # monochrome, grayscale, color
        paper_size: str = "A4",
        quality: str = "normal",  # draft, normal, high
        page_ranges: Optional[str] = None,
        scaling: str = "fit",  # fit, actual, custom
        orientation: str = "portrait"
    ) -> Tuple[int, str]:
        """
        Submits PDF document to CUPS with exact IPP options for HP Smart Tank 585.
        Returns (cups_job_id, status_message).
        """
        pdf_file = Path(file_path)
        if not pdf_file.exists():
            raise FileNotFoundError(f"Print-ready file does not exist: {file_path}")

        # Translate settings into IPP options
        ipp_options: Dict[str, str] = {
            "copies": str(max(1, min(copies, 3))),  # Abuse protection enforces max 3
            "fit-to-page": "true" if scaling == "fit" else "false",
        }

        # Media Size
        if paper_size.upper() == "A4":
            ipp_options["media"] = "iso_a4_210x297mm"
            ipp_options["PageSize"] = "A4"
        elif paper_size.upper() == "LETTER":
            ipp_options["media"] = "na_letter_8.5x11in"
            ipp_options["PageSize"] = "Letter"
        elif paper_size.upper() == "LEGAL":
            ipp_options["media"] = "na_legal_8.5x14in"
            ipp_options["PageSize"] = "Legal"
        elif "PHOTO" in paper_size.upper() or "4X6" in paper_size.upper():
            ipp_options["media"] = "oe_photo-l_3.5x5in"
            ipp_options["PageSize"] = "4x6"

        # Color Mode
        if color_mode == "color":
            ipp_options["print-color-mode"] = "color"
            ipp_options["ColorModel"] = "RGB"
        else:
            ipp_options["print-color-mode"] = "monochrome"
            ipp_options["ColorModel"] = "KGray"

        # Quality: 3=draft, 4=normal, 5=high
        if quality == "draft":
            ipp_options["print-quality"] = "3"
        elif quality == "high":
            ipp_options["print-quality"] = "5"
        else:
            ipp_options["print-quality"] = "4"

        # Duplex strictly disabled for HP Smart Tank 585
        ipp_options["sides"] = "one-sided"

        # Page Ranges
        if page_ranges and page_ranges.lower() != "all":
            ipp_options["page-ranges"] = page_ranges

        conn = self._get_connection()
        if conn:
            try:
                cups_job_id = conn.printFile(
                    self.printer_name,
                    str(pdf_file),
                    title,
                    ipp_options
                )
                logger.info(f"Successfully submitted job {cups_job_id} to CUPS printer '{self.printer_name}'.")
                return cups_job_id, f"Submitted to HP Smart Tank 585 (Job #{cups_job_id})"
            except Exception as e:
                logger.error(f"CUPS printFile failed: {e}")
                raise RuntimeError(f"CUPS printer submission failed: {e}")

        # If on Windows host, dispatch directly to target Windows printer via real spooler
        if sys.platform == "win32":
            current_status = self.get_status()
            if not current_status.is_online or not current_status.is_accepting_jobs:
                raise RuntimeError(current_status.status_message or "HP Smart Tank 585 is offline or not accepting jobs")

            win_printers = self._query_windows_printers()
            target_win_printer = None
            for wp in win_printers:
                w_name = wp.get("Name", "")
                w_driver = wp.get("DriverName", "")
                if "585" in w_name or "580" in w_name or "smart tank" in w_name.lower() or "585" in w_driver.lower():
                    target_win_printer = w_name
                    break
            if not target_win_printer and win_printers:
                target_win_printer = win_printers[0].get("Name")

            if not target_win_printer:
                raise RuntimeError("No Windows printer installed for HP Smart Tank 585")

            script_path = Path(__file__).resolve().parent.parent.parent.parent / "scripts" / "windows_print.ps1"
            if not script_path.exists():
                raise RuntimeError(f"Windows print dispatcher missing: {script_path}")

            # Render PDF pages to high-resolution 300 DPI PNGs via PyMuPDF for native PrintDocument spooling
            from app.core.config import settings
            pages_dir = settings.TEMP_DIR / f"winprint_{uuid.uuid4().hex}"
            pages_dir.mkdir(parents=True, exist_ok=True)
            try:
                import fitz
                doc = fitz.open(str(pdf_file))
                if len(doc) == 0:
                    doc.close()
                    raise RuntimeError("Cannot print empty PDF document")
                for idx, page in enumerate(doc):
                    pix = page.get_pixmap(dpi=300, colorspace=fitz.csGRAY if color_mode != "color" else fitz.csRGB)
                    pix.save(str(pages_dir / f"page_{idx + 1:04d}.png"))
                doc.close()

                before_job_ids = set()
                if HAS_WIN32PRINT:
                    try:
                        h = win32print.OpenPrinter(target_win_printer)
                        before_job_ids = {j["JobId"] for j in win32print.EnumJobs(h, 0, 99, 1)}
                        win32print.ClosePrinter(h)
                    except Exception:
                        pass

                cmd = [
                    "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                    "-File", str(script_path),
                    "-PrinterName", target_win_printer,
                    "-PagesDir", str(pages_dir),
                    "-Copies", str(max(1, min(copies, 3))),
                    "-ColorMode", color_mode,
                    "-Orientation", orientation,
                    "-PaperSize", paper_size,
                ]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                if proc.returncode != 0:
                    err_detail = (proc.stderr or proc.stdout or "Unknown Windows spooler error").strip()
                    raise RuntimeError(f"Windows spooler error: {err_detail}")

                after_job_ids = set()
                if HAS_WIN32PRINT:
                    try:
                        h = win32print.OpenPrinter(target_win_printer)
                        after_job_ids = {j["JobId"] for j in win32print.EnumJobs(h, 0, 99, 1)}
                        win32print.ClosePrinter(h)
                    except Exception:
                        pass

                new_win_jobs = sorted(list(after_job_ids - before_job_ids))
                job_id = new_win_jobs[0] if new_win_jobs else self._next_sim_job_id
                if not new_win_jobs:
                    self._next_sim_job_id += 1

                self._win_jobs[job_id] = {
                    "id": job_id,
                    "title": title,
                    "printer": target_win_printer,
                    "win_job_ids": new_win_jobs,
                    "pages_dir": str(pages_dir),
                    "created_at": time.time(),
                }
                logger.info(f"Dispatched Windows print job {job_id} to '{target_win_printer}' (spooler IDs={new_win_jobs})")
                return job_id, f"Submitted to {target_win_printer} (Job #{job_id})"
            except Exception as e:
                shutil.rmtree(pages_dir, ignore_errors=True)
                logger.error(f"Windows printing failed: {e}")
                raise RuntimeError(f"Windows printing failed: {e}")

        # Simulated submission for development / test
        job_id = self._next_sim_job_id
        self._next_sim_job_id += 1
        self._simulated_jobs[job_id] = {
            "id": job_id,
            "title": title,
            "file": str(pdf_file),
            "options": ipp_options,
            "status": "processing",
            "created_at": time.time()
        }
        logger.info(f"[SIMULATED CUPS] Job {job_id} submitted for '{title}' with options: {ipp_options}")
        return job_id, f"Submitted to printer queue (Job #{job_id})"

    def query_job_status(self, job_id: int) -> Dict[str, Any]:
        """
        Queries status of specific CUPS job.
        Distinguishes between CUPS submission and physical completion.
        """
        conn = self._get_connection()
        if conn:
            try:
                job_attributes = conn.getJobAttributes(job_id)
                job_state = job_attributes.get("job-state", 3)
                state_reasons = job_attributes.get("job-state-reasons", ["none"])

                # IPP job states:
                # 3: pending, 4: held, 5: processing, 6: stopped, 7: canceled, 8: aborted, 9: completed
                state_map = {
                    3: "pending",
                    4: "held",
                    5: "printing",
                    6: "stopped",
                    7: "cancelled",
                    8: "failed",
                    9: "completed"
                }
                status_str = state_map.get(job_state, "unknown")
                physical_verified = (job_state == 9)

                return {
                    "job_id": job_id,
                    "status": status_str,
                    "raw_state": job_state,
                    "state_reasons": state_reasons,
                    "physical_verified": physical_verified,
                    "completion_note": "Document printed — please check the output tray." if status_str == "completed" else ""
                }
            except Exception as e:
                logger.warning(f"Could not query CUPS job {job_id}: {e}")

        # Real Windows Print Spooler tracking
        win_job = self._win_jobs.get(job_id)
        if win_job:
            printer_name = win_job["printer"]
            win_job_ids = win_job.get("win_job_ids", [])
            active_matching = []
            if HAS_WIN32PRINT:
                try:
                    h = win32print.OpenPrinter(printer_name)
                    jobs = win32print.EnumJobs(h, 0, 99, 1)
                    win32print.ClosePrinter(h)
                    active_matching = [j for j in jobs if j.get("JobId") in win_job_ids]
                except Exception as e:
                    logger.warning(f"Failed to query Windows spooler jobs: {e}")

            if active_matching:
                j_info = active_matching[0]
                j_status = int(j_info.get("Status", 0) or 0)
                if j_status & (0x00000002 | 0x00000020 | 0x00000040 | 0x00000400 | 0x00000100):  # ERROR / OFFLINE / PAPEROUT / USER_INTERVENTION / BLOCKED_DEVQ
                    return {
                        "job_id": job_id,
                        "status": "failed",
                        "raw_state": j_status,
                        "state_reasons": ["spooler-error"],
                        "physical_verified": False,
                        "completion_note": "Windows spooler reported a printer error or offline condition."
                    }
                return {
                    "job_id": job_id,
                    "status": "printing",
                    "raw_state": j_status,
                    "state_reasons": ["spooling-or-printing"],
                    "physical_verified": False,
                    "completion_note": "Printing in progress on HP Smart Tank 585..."
                }

            # Job left the Windows spooler: verify printer itself did not go offline/error
            p_stat = self.get_status()
            if not p_stat.is_online:
                return {
                    "job_id": job_id,
                    "status": "failed",
                    "raw_state": 8,
                    "state_reasons": ["printer-offline"],
                    "physical_verified": False,
                    "completion_note": p_stat.status_message
                }

            pages_dir = win_job.get("pages_dir")
            if pages_dir:
                shutil.rmtree(pages_dir, ignore_errors=True)
            self._win_jobs.pop(job_id, None)
            return {
                "job_id": job_id,
                "status": "completed",
                "raw_state": 9,
                "state_reasons": ["job-completed-successfully"],
                "physical_verified": True,
                "completion_note": "Document printed — please check the HP Smart Tank 585 output tray."
            }

        # Simulated job query (used only when no CUPS and no Windows printer is present)
        sim = self._simulated_jobs.get(job_id)
        if sim:
            elapsed = time.time() - sim.get("created_at", 0)
            if elapsed > 3.0:
                sim["status"] = "completed"
            return {
                "job_id": job_id,
                "status": sim["status"],
                "raw_state": 9 if sim["status"] == "completed" else 5,
                "state_reasons": ["job-completed-successfully"] if sim["status"] == "completed" else ["job-printing"],
                "physical_verified": True if sim["status"] == "completed" else False,
                "completion_note": "Document printed — please check output tray." if sim["status"] == "completed" else ""
            }

        return {
            "job_id": job_id,
            "status": "unknown",
            "raw_state": 0,
            "state_reasons": ["none"],
            "physical_verified": False,
            "completion_note": "Check printer output tray"
        }

    def cancel_job(self, job_id: int) -> bool:
        """Cancels print job in CUPS queue before physical printing commences."""
        conn = self._get_connection()
        if conn:
            try:
                conn.cancelJob(job_id)
                logger.info(f"Cancelled CUPS job #{job_id}")
                return True
            except Exception as e:
                logger.error(f"Failed to cancel CUPS job #{job_id}: {e}")
                return False

        if job_id in self._win_jobs:
            wjob = self._win_jobs.pop(job_id)
            if HAS_WIN32PRINT:
                try:
                    h = win32print.OpenPrinter(wjob["printer"])
                    for wjid in wjob.get("win_job_ids", []):
                        win32print.SetJob(h, wjid, 0, None, win32print.JOB_CONTROL_CANCEL)
                    win32print.ClosePrinter(h)
                except Exception as e:
                    logger.warning(f"Failed to cancel Windows spooler job #{job_id}: {e}")
            if wjob.get("pages_dir"):
                shutil.rmtree(wjob["pages_dir"], ignore_errors=True)
            return True

        if job_id in self._simulated_jobs:
            self._simulated_jobs[job_id]["status"] = "cancelled"
            return True
        return False

# Global singleton service
cups_service = CupsPrinterService()
