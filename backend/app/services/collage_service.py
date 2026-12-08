import os
import math
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from PIL import Image, ImageOps, ImageDraw, ImageEnhance
from app.core.config import settings
from app.schemas.schemas import CollageConfigInput, CollagePageInput, CollageSlotInput, CollageCropInput

logger = logging.getLogger("xeroxgo.collage")

# Defense-in-depth: Set safe PIL decompression bomb limit (100 Megapixels)
Image.MAX_IMAGE_PIXELS = 100_000_000

# Constants for A4 at 300 DPI
DPI = 300
MM_TO_PIXELS = DPI / 25.4 # ~11.811 pixels per mm
A4_WIDTH_PX = int(round(210 * MM_TO_PIXELS))   # 2480 px
A4_HEIGHT_PX = int(round(297 * MM_TO_PIXELS))  # 3508 px

# Fixed grid layout: 2 columns x 3 rows = strictly 6 slots per page
GRID_COLS = 2
GRID_ROWS = 3
SLOTS_PER_PAGE = 6

class CollageService:
    @staticmethod
    def calculate_pages_needed(total_images: int) -> int:
        """
        Calculates number of A4 collage pages needed:
        1-6 images -> 1 page
        7-12 images -> 2 pages
        13-18 images -> 3 pages
        19-24 images -> 4 pages
        25-30 images -> 5 pages. Max 6 per page.
        """
        if total_images <= 0:
            return 1
        return math.ceil(total_images / SLOTS_PER_PAGE)

    @staticmethod
    def check_dpi_quality(img_w_px: int, img_h_px: int, target_w_mm: float, target_h_mm: float) -> Tuple[float, bool]:
        """
        Calculates effective DPI for requested physical dimensions.
        Returns (effective_dpi, is_low_res) where is_low_res is True if DPI < 150.
        """
        w_inches = target_w_mm / 25.4
        h_inches = target_h_mm / 25.4
        if w_inches <= 0 or h_inches <= 0:
            return 300.0, False
        dpi_x = img_w_px / w_inches
        dpi_y = img_h_px / h_inches
        effective_dpi = min(dpi_x, dpi_y)
        return effective_dpi, effective_dpi < 150.0

    @classmethod
    def render_single_page(
        cls,
        page_input: CollagePageInput,
        file_path_map: Dict[str, str],
        spacing_mm: int = 4,
        margin_mm: int = 10,
        border_enabled: bool = False
    ) -> Image.Image:
        """
        Renders a single 2x3 A4 300DPI collage page with support for
        custom physical dimensions per slot, aspect ratio lock, and exact millimeter placement.
        Enforces that images NEVER overlap or extend outside their cell.
        """
        canvas = Image.new("RGB", (A4_WIDTH_PX, A4_HEIGHT_PX), (255, 255, 255))
        draw = ImageDraw.Draw(canvas)

        margin_px = int(round(margin_mm * MM_TO_PIXELS))
        spacing_px = int(round(spacing_mm * MM_TO_PIXELS))

        avail_width = A4_WIDTH_PX - (2 * margin_px) - spacing_px
        avail_height = A4_HEIGHT_PX - (2 * margin_px) - (2 * spacing_px)

        cell_width = int(avail_width // GRID_COLS)
        cell_height = int(avail_height // GRID_ROWS)

        # Physical cell limits in mm
        cell_width_mm = cell_width / MM_TO_PIXELS
        cell_height_mm = cell_height / MM_TO_PIXELS

        slot_map: Dict[int, CollageSlotInput] = {s.slot_index: s for s in page_input.slots}

        for row in range(GRID_ROWS):
            for col in range(GRID_COLS):
                slot_index = row * GRID_COLS + col
                cell_x = margin_px + col * (cell_width + spacing_px)
                cell_y = margin_px + row * (cell_height + spacing_px)

                # Optional cell border guidelines
                if border_enabled:
                    border_color = (203, 213, 225) # Slate 300
                    draw.rectangle(
                        [cell_x, cell_y, cell_x + cell_width, cell_y + cell_height],
                        outline=border_color,
                        width=2
                    )

                slot = slot_map.get(slot_index)
                if not slot or slot.order_file_id not in file_path_map:
                    # Unused slot remains clean blank background
                    continue

                img_path = file_path_map[slot.order_file_id]
                if not os.path.exists(img_path):
                    continue

                try:
                    img = Image.open(img_path)
                    img = ImageOps.exif_transpose(img)

                    # 1. Apply user rotation (arbitrary angle or 90° increments)
                    if slot.rotation != 0:
                        img = img.rotate(-slot.rotation, expand=True)

                    # 2. Apply non-destructive crop if specified
                    if slot.crop and slot.crop.width > 0 and slot.crop.height > 0:
                        iw, ih = img.size
                        left = int((slot.crop.x / 100.0) * iw)
                        top = int((slot.crop.y / 100.0) * ih)
                        right = int(left + (slot.crop.width / 100.0) * iw)
                        bottom = int(top + (slot.crop.height / 100.0) * ih)
                        left = max(0, min(left, iw - 1))
                        top = max(0, min(top, ih - 1))
                        right = max(left + 1, min(right, iw))
                        bottom = max(top + 1, min(bottom, ih))
                        img = img.crop((left, top, right, bottom))

                    # 3. Brightness, Contrast and Grayscale
                    brightness_val = getattr(slot, 'brightness', 0.0) or 0.0
                    if brightness_val != 0.0:
                        b_factor = max(0.1, min(2.5, 1.0 + (brightness_val / 100.0)))
                        img = ImageEnhance.Brightness(img).enhance(b_factor)

                    contrast_val = getattr(slot, 'contrast', 0.0) or 0.0
                    if contrast_val != 0.0:
                        c_factor = max(0.1, min(2.5, 1.0 + (contrast_val / 100.0)))
                        img = ImageEnhance.Contrast(img).enhance(c_factor)

                    if getattr(slot, 'grayscale', False):
                        img = ImageOps.grayscale(img).convert("RGB")

                    img_w, img_h = img.size
                    orig_ratio = img_w / img_h

                    # 3. Handle Custom Physical Sizing vs Fit vs Fill
                    if slot.custom_width_mm and slot.custom_height_mm:
                        # Target exact physical dimensions, clamped to cell bounds
                        req_w_mm = min(slot.custom_width_mm, cell_width_mm)
                        req_h_mm = min(slot.custom_height_mm, cell_height_mm)

                        if slot.lock_aspect_ratio:
                            # Maintain original ratio within requested bounds
                            req_ratio = req_w_mm / req_h_mm
                            if orig_ratio > req_ratio:
                                req_h_mm = req_w_mm / orig_ratio
                            else:
                                req_w_mm = req_h_mm * orig_ratio

                        target_w_px = int(round(req_w_mm * MM_TO_PIXELS))
                        target_h_px = int(round(req_h_mm * MM_TO_PIXELS))

                        # High-quality Lanczos scaling targeting 300 DPI
                        resized = img.resize((target_w_px, target_h_px), Image.Resampling.LANCZOS)
                        final_img = resized

                        # Center with user repositioning offsets within cell limits
                        offset_x_px = int(round(slot.offset_x_mm * MM_TO_PIXELS))
                        offset_y_px = int(round(slot.offset_y_mm * MM_TO_PIXELS))

                        base_x = cell_x + (cell_width - target_w_px) // 2
                        base_y = cell_y + (cell_height - target_h_px) // 2

                        paste_x = max(cell_x, min(base_x + offset_x_px, cell_x + cell_width - target_w_px))
                        paste_y = max(cell_y, min(base_y + offset_y_px, cell_y + cell_height - target_h_px))

                    elif slot.fit_mode == "fill":
                        # Cover cell and center-crop excess
                        cell_ratio = cell_width / cell_height
                        if orig_ratio > cell_ratio:
                            new_h = cell_height
                            new_w = int(round(cell_height * orig_ratio))
                        else:
                            new_w = cell_width
                            new_h = int(round(cell_width / orig_ratio))
                        resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
                        crop_x = (new_w - cell_width) // 2
                        crop_y = (new_h - cell_height) // 2
                        final_img = resized.crop((crop_x, crop_y, crop_x + cell_width, crop_y + cell_height))
                        paste_x, paste_y = cell_x, cell_y

                    else:
                        # Standard "fit" (contain within cell preserving ratio)
                        cell_ratio = cell_width / cell_height
                        if orig_ratio > cell_ratio:
                            new_w = cell_width
                            new_h = int(round(cell_width / orig_ratio))
                        else:
                            new_h = cell_height
                            new_w = int(round(cell_height * orig_ratio))
                        resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
                        final_img = resized
                        paste_x = cell_x + (cell_width - new_w) // 2
                        paste_y = cell_y + (cell_height - new_h) // 2

                    # Strip EXIF metadata by converting strictly to clean RGB
                    if final_img.mode != "RGB":
                        final_img = final_img.convert("RGB")

                    # Paste strictly within cell boundaries
                    canvas.paste(final_img, (paste_x, paste_y))

                    # 5. Draw border if specified
                    border_w_mm = getattr(slot, 'border_width_mm', 0.0) or 0.0
                    if border_w_mm > 0:
                        border_px = max(1, int(round(border_w_mm * MM_TO_PIXELS)))
                        b_col_name = (getattr(slot, 'border_color', 'black') or 'black').lower()
                        b_color = (0, 0, 0) if b_col_name == 'black' else (255, 255, 255) if b_col_name == 'white' else (148, 163, 184)
                        draw.rectangle(
                            [paste_x, paste_y, paste_x + final_img.width, paste_y + final_img.height],
                            outline=b_color,
                            width=border_px
                        )

                except Exception as e:
                    logger.error(f"Error rendering collage slot {slot_index}: {e}")

        return canvas

    @classmethod
    def generate_collage_pdf(
        cls,
        collage_config: CollageConfigInput,
        file_path_map: Dict[str, str],
        output_pdf_path: str
    ) -> Tuple[str, int]:
        """
        Generates a multi-page A4 300DPI PDF containing the rendered collage pages.
        Strips EXIF, preserves exact millimeters, and prevents overlapping.
        Returns: (output_pdf_path, page_count)
        """
        rendered_images: List[Image.Image] = []

        for page_data in collage_config.pages:
            page_img = cls.render_single_page(
                page_input=page_data,
                file_path_map=file_path_map,
                spacing_mm=collage_config.spacing_mm,
                margin_mm=collage_config.margin_mm,
                border_enabled=collage_config.border_enabled
            )
            rendered_images.append(page_img)

        if not rendered_images:
            blank = Image.new("RGB", (A4_WIDTH_PX, A4_HEIGHT_PX), (255, 255, 255))
            rendered_images.append(blank)

        first_img = rendered_images[0]
        other_images = rendered_images[1:] if len(rendered_images) > 1 else []

        # Save print-ready PDF at 300 DPI without EXIF
        first_img.save(
            output_pdf_path,
            "PDF",
            resolution=300.0,
            save_all=True,
            append_images=other_images,
            quality=95
        )

        return output_pdf_path, len(rendered_images)

    @classmethod
    def generate_passport_pdf(
        cls,
        img_path: str,
        output_pdf_path: str,
        width_mm: float = 35.0,
        height_mm: float = 45.0,
        copies_count: int = 6,
        crop: Optional[CollageCropInput] = None,
        rotation: int = 0,
        brightness: float = 0.0,
        contrast: float = 0.0,
        grayscale: bool = False,
        show_cut_guides: bool = True
    ) -> Tuple[str, int]:
        """
        Renders passport photo grid (2 columns x 3 rows = max 6 photos per A4 page).
        Supports standard presets (35x45mm, 2x2in 50.8x50.8mm, or custom dimensions).
        Paginates into multiple A4 pages when copies > 6.
        Adds cut lines and HP Smart Tank 585 compliance verification advisory.
        """
        total_pages = max(1, math.ceil(copies_count / SLOTS_PER_PAGE))
        rendered_pages: List[Image.Image] = []

        # Target dimensions in px at 300 DPI
        target_w_px = int(round(width_mm * MM_TO_PIXELS))
        target_h_px = int(round(height_mm * MM_TO_PIXELS))

        remaining_copies = copies_count

        for p in range(total_pages):
            page_canvas = Image.new("RGB", (A4_WIDTH_PX, A4_HEIGHT_PX), (255, 255, 255))
            draw = ImageDraw.Draw(page_canvas)

            # Center a 2x3 grid on A4
            spacing_px = int(round(12 * MM_TO_PIXELS))  # 12mm spacing between passport photos
            grid_total_w = (GRID_COLS * target_w_px) + ((GRID_COLS - 1) * spacing_px)
            grid_total_h = (GRID_ROWS * target_h_px) + ((GRID_ROWS - 1) * spacing_px)

            start_x = max(0, (A4_WIDTH_PX - grid_total_w) // 2)
            start_y = max(0, (A4_HEIGHT_PX - grid_total_h) // 2)

            copies_on_this_page = min(SLOTS_PER_PAGE, remaining_copies)

            for slot_idx in range(copies_on_this_page):
                row = slot_idx // GRID_COLS
                col = slot_idx % GRID_COLS

                px = start_x + col * (target_w_px + spacing_px)
                py = start_y + row * (target_h_px + spacing_px)

                # Process photo
                try:
                    img = Image.open(img_path)
                    img = ImageOps.exif_transpose(img)

                    if rotation != 0:
                        img = img.rotate(-rotation, expand=True)

                    if crop and crop.width > 0 and crop.height > 0:
                        iw, ih = img.size
                        left = int((crop.x / 100.0) * iw)
                        top = int((crop.y / 100.0) * ih)
                        right = int(left + (crop.width / 100.0) * iw)
                        bottom = int(top + (crop.height / 100.0) * ih)
                        left = max(0, min(left, iw - 1))
                        top = max(0, min(top, ih - 1))
                        right = max(left + 1, min(right, iw))
                        bottom = max(top + 1, min(bottom, ih))
                        img = img.crop((left, top, right, bottom))

                    if brightness != 0.0:
                        b_factor = max(0.1, min(2.5, 1.0 + (brightness / 100.0)))
                        img = ImageEnhance.Brightness(img).enhance(b_factor)

                    if contrast != 0.0:
                        c_factor = max(0.1, min(2.5, 1.0 + (contrast / 100.0)))
                        img = ImageEnhance.Contrast(img).enhance(c_factor)

                    if grayscale:
                        img = ImageOps.grayscale(img).convert("RGB")

                    # Center crop to exact passport aspect ratio
                    orig_ratio = img.width / img.height
                    req_ratio = target_w_px / target_h_px
                    if orig_ratio > req_ratio:
                        new_h = target_h_px
                        new_w = int(round(target_h_px * orig_ratio))
                    else:
                        new_w = target_w_px
                        new_h = int(round(target_w_px / orig_ratio))

                    resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
                    crop_x = (new_w - target_w_px) // 2
                    crop_y = (new_h - target_h_px) // 2
                    final_photo = resized.crop((crop_x, crop_y, crop_x + target_w_px, crop_y + target_h_px))

                    if final_photo.mode != "RGB":
                        final_photo = final_photo.convert("RGB")

                    page_canvas.paste(final_photo, (px, py))

                    # Cut guides
                    if show_cut_guides:
                        cut_col = (203, 213, 225)
                        tick = int(round(3 * MM_TO_PIXELS))
                        draw.line([(px - tick, py), (px + target_w_px + tick, py)], fill=cut_col, width=1)
                        draw.line([(px - tick, py + target_h_px), (px + target_w_px + tick, py + target_h_px)], fill=cut_col, width=1)
                        draw.line([(px, py - tick), (px, py + target_h_px + tick)], fill=cut_col, width=1)
                        draw.line([(px + target_w_px, py - tick), (px + target_w_px, py + target_h_px + tick)], fill=cut_col, width=1)

                except Exception as e:
                    logger.error(f"Error rendering passport slot: {e}")

            remaining_copies -= copies_on_this_page

            # Bottom Advisory
            advisory_text = f"Passport Photo Print ({width_mm:.0f}×{height_mm:.0f} mm) • HP Smart Tank 585 • Page {p+1} of {total_pages}"
            draw.text((start_x, A4_HEIGHT_PX - int(round(15 * MM_TO_PIXELS))), advisory_text, fill=(148, 163, 184))

            rendered_pages.append(page_canvas)

        if not rendered_pages:
            blank = Image.new("RGB", (A4_WIDTH_PX, A4_HEIGHT_PX), (255, 255, 255))
            rendered_pages.append(blank)

        first_p = rendered_pages[0]
        rest = rendered_pages[1:] if len(rendered_pages) > 1 else []
        first_p.save(
            output_pdf_path,
            "PDF",
            resolution=300.0,
            save_all=True,
            append_images=rest,
            quality=95
        )

        return output_pdf_path, len(rendered_pages)
