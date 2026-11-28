"""
XeroxGo Digital Token Service
Generates sequential daily digital tokens (e.g. X001, X002)
with atomic SQLite transactions and random tracking credentials.
"""

import secrets
from datetime import date
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.models import QueueToken

class TokenService:
    @staticmethod
    async def generate_next_token(db: AsyncSession, prefix: str = "X") -> str:
        """
        Atomically increments and retrieves the next sequential token for today.
        Formats as X001, X002, etc.
        """
        today = date.today()
        
        # Select existing daily token record
        stmt = select(QueueToken).filter_by(date_key=today, prefix=prefix).with_for_update()
        res = await db.execute(stmt)
        token_record = res.scalar_one_or_none()

        if not token_record:
            token_record = QueueToken(
                date_key=today,
                prefix=prefix,
                current_sequence=1
            )
            db.add(token_record)
            seq = 1
        else:
            token_record.current_sequence += 1
            seq = token_record.current_sequence

        await db.flush()
        return f"{prefix}{seq:03d}"

    @staticmethod
    def generate_tracking_secret() -> str:
        """Generates a cryptographic 32-character random tracking secret."""
        return secrets.token_urlsafe(24)
