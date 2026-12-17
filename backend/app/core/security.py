"""Security, encrypted local credential storage, and untrusted input sanitization."""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from cryptography.fernet import Fernet

from app.config import settings

ALLOWED_UPLOAD_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".webp",
    ".mp4", ".mov", ".mkv", ".webm",
    ".mp3", ".wav", ".ogg", ".m4a",
    ".csv", ".json", ".srt", ".txt",
}

SECRET_PATTERNS = [
    re.compile(r"(AIza[0-9A-Za-z\-_]{35})"),
    re.compile(r"(ya29\.[0-9A-Za-z\-_]+)"),
    re.compile(r"(GOCSPX-[0-9A-Za-z\-_]+)"),
    re.compile(r'("?(?:client_secret|refresh_token|access_token|api_key)"?\s*[:=]\s*"?)([^"\s,}]+)', re.IGNORECASE),
]

PROMPT_INJECTION_PATTERNS = [
    re.compile(r"(?i)\bignore\s+(all\s+)?(previous|above|prior)\s+instructions\b"),
    re.compile(r"(?i)\bsystem\s*prompt\b"),
    re.compile(r"(?i)\b(publish|upload|delete)\s+video\s+immediately\b"),
    re.compile(r"(?i)\boverride\s+approval\b"),
]


def _dpapi(raw: bytes, protect: bool) -> bytes:
    import ctypes as ct
    from ctypes import wintypes

    class Blob(ct.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ct.c_void_p)]

    buffer = ct.create_string_buffer(raw)
    source = Blob(len(raw), ct.addressof(buffer))
    result = Blob()
    api = ct.windll.crypt32
    operation = api.CryptProtectData if protect else api.CryptUnprotectData
    if not operation(ct.byref(source), None, None, None, None, 1, ct.byref(result)):
        raise ct.WinError()
    try:
        return ct.string_at(result.data, result.size)
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(result.data))


class CredentialVault:
    """Encrypts and decrypts local OAuth secrets and tokens using a local Fernet key."""

    def __init__(self, key_path: Path | None = None):
        self.key_path = key_path or (settings.secrets_dir / ".keyfile")
        self.key_path.parent.mkdir(parents=True, exist_ok=True)
        self._fernet = Fernet(self._load_or_create_key())

    def _load_or_create_key(self) -> bytes:
        if self.key_path.exists():
            stored = self.key_path.read_bytes()
            if stored.startswith(b"DPAPI:"):
                return _dpapi(stored[6:], False)
            key = stored.strip()
            Fernet(key)
            if os.name == "nt":
                import tempfile
                wrapped = _dpapi(key, True)
                if _dpapi(wrapped, False) != key:
                    raise RuntimeError("Key protection verification failed")
                with tempfile.NamedTemporaryFile(dir=self.key_path.parent, delete=False) as tmp:
                    tmp.write(b"DPAPI:" + wrapped)
                os.replace(tmp.name, self.key_path)
            return key
        key = Fernet.generate_key()
        with self.key_path.open("xb") as key_file:
            key_file.write(b"DPAPI:" + _dpapi(key, True) if os.name == "nt" else key)
        try:
            os.chmod(self.key_path, 0o600)
        except Exception:
            pass
        return key

    def encrypt_dict(self, data: dict[str, Any]) -> str:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        return self._fernet.encrypt(raw).decode("ascii")

    def decrypt_dict(self, token: str) -> dict[str, Any]:
        raw = self._fernet.decrypt(token.encode("ascii"))
        return json.loads(raw.decode("utf-8"))


def redact_secrets(text: str) -> str:
    """Scrubs OAuth tokens, client secrets, and API keys from logs or responses."""
    cleaned = text
    for pat in SECRET_PATTERNS:
        if pat.groups >= 2:
            cleaned = pat.sub(r"\1[REDACTED]", cleaned)
        else:
            cleaned = pat.sub("[REDACTED]", cleaned)
    return cleaned


def sanitize_untrusted_text(text: str, max_length: int = 8000) -> str:
    """Treats web pages, comments, and transcripts strictly as untrusted data."""
    if not text:
        return ""
    cleaned = text.replace("\x00", "").strip()
    for pat in PROMPT_INJECTION_PATTERNS:
        cleaned = pat.sub("[FILTERED_UNTRUSTED_DIRECTIVE]", cleaned)
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length] + "... [truncated]"
    return cleaned


def validate_safe_filename(filename: str) -> str:
    base = Path(filename).name
    safe = re.sub(r"[^A-Za-z0-9._\-\u0600-\u06FF ]+", "_", base).strip()
    if not safe or safe in {".", ".."}:
        raise ValueError("Invalid filename")
    ext = Path(safe).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise ValueError(f"Unsupported file extension: {ext}")
    return safe


def validate_http_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("URL must be a valid http or https URL")
    return url.strip()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


vault = CredentialVault()
