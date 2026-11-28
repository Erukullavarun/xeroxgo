import os
import hashlib
import secrets
import re
from datetime import datetime, timedelta, timezone
from typing import Optional, Union, Dict, Any
from jose import jwt, JWTError
from passlib.context import CryptContext
from app.core.config import settings

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Magic bytes signature verification (Defense-in-depth against malicious uploads)
MAGIC_SIGNATURES: Dict[str, list[bytes]] = {
    "pdf": [b"%PDF-"],
    "png": [b"\x89PNG\r\n\x1a\n"],
    "jpg": [b"\xff\xd8\xff"],
    "jpeg": [b"\xff\xd8\xff"],
    "webp": [b"RIFF"], # followed by WEBP
    "txt": [], # text has no fixed header, checked via UTF-8/ASCII decoding
    "doc": [b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"], # OLE CF
    "docx": [b"PK\x03\x04"], # ZIP archive
    "xls": [b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"],
    "xlsx": [b"PK\x03\x04"],
    "ppt": [b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"],
    "pptx": [b"PK\x03\x04"],
}

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plain password against the stored bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    """Generates a secure bcrypt password hash."""
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Creates a signed JWT access token for staff."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "iat": datetime.now(timezone.utc)})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)

def decode_access_token(token: str) -> Optional[dict]:
    """Decodes and validates a JWT access token."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except JWTError:
        return None

def generate_tracking_secret() -> str:
    """Generates an unguessable high-entropy tracking secret for customer order status."""
    return secrets.token_urlsafe(32)

def generate_session_token() -> str:
    """Generates a secure customer session token."""
    return f"xgs_{secrets.token_hex(24)}"

def calculate_sha256(file_path: Union[str, os.PathLike], chunk_size: int = 65536) -> str:
    """Calculates SHA-256 hash of a file for printer agent and storage integrity."""
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(chunk_size):
            sha256.update(chunk)
    return sha256.hexdigest()

def sanitize_filename(filename: str) -> str:
    """
    Sanitizes original filename, stripping directory traversal characters,
    null bytes, and shell metacharacters.
    """
    # Remove path components
    basename = os.path.basename(filename)
    # Strip null bytes and non-printable chars
    clean_name = re.sub(r"[\x00-\x1f\x7f]", "", basename)
    # Replace dangerous shell characters
    clean_name = re.sub(r'[\<\>\:\"\/\\\|\?\*;&$`]', "_", clean_name)
    # Limit length
    if len(clean_name) > 120:
        name_part, ext = os.path.splitext(clean_name)
        clean_name = name_part[:100] + ext
    return clean_name or "document"

def generate_stored_filename(original_filename: str) -> tuple[str, str]:
    """
    Generates a secure random stored filename:
    Prevents file overwrites, directory traversal, and direct script execution.
    Returns: (stored_filename, extension)
    """
    clean_original = sanitize_filename(original_filename)
    _, ext = os.path.splitext(clean_original)
    ext = ext.lower().lstrip(".")
    if ext not in settings.ALLOWED_EXTENSIONS:
        ext = "bin"
    stored_name = f"{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(8)}.{ext}"
    return stored_name, ext

def validate_magic_bytes(header_bytes: bytes, ext: str) -> bool:
    """
    Validates file headers (magic bytes) against the extension.
    Rejects disguised executables, scripts, or corrupt files.
    """
    ext = ext.lower().lstrip(".")
    if ext not in MAGIC_SIGNATURES:
        return False
    signatures = MAGIC_SIGNATURES[ext]
    if not signatures: # Text files
        try:
            header_bytes.decode('utf-8')
            return True
        except UnicodeDecodeError:
            try:
                header_bytes.decode('latin-1')
                return True
            except UnicodeDecodeError:
                return False
    
    for sig in signatures:
        if header_bytes.startswith(sig):
            if ext == "webp":
                # RIFF header must contain WEBP at offset 8
                return len(header_bytes) >= 12 and header_bytes[8:12] == b"WEBP"
            return True
    return False
