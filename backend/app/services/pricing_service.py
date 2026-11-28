"""
XeroxGo Pricing & Sheet Estimation Service
Calculates sheets and estimated printing cost based on local shop configuration.
"""

from typing import Dict, Tuple

class PricingService:
    @staticmethod
    def calculate_estimate(
        total_pages: int,
        copies: int = 1,
        is_color: bool = False,
        price_per_sheet_bw: float = 2.00,
        price_per_sheet_color: float = 10.00
    ) -> Tuple[int, int, float]:
        """
        Calculates (total_impressions, estimated_sheets, total_amount).
        HP Smart Tank 585 has NO duplex, so 1 impression = 1 sheet.
        """
        copies = max(1, copies)
        total_pages = max(1, total_pages)
        total_impressions = total_pages * copies
        estimated_sheets = total_impressions  # 1 sheet per page (single-sided only)

        rate = price_per_sheet_color if is_color else price_per_sheet_bw
        total_amount = round(estimated_sheets * rate, 2)

        return total_impressions, estimated_sheets, total_amount
