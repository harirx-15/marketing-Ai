from __future__ import annotations

import re
import uuid
from pathlib import Path
from fastapi import HTTPException, status


ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls", ".json"}
PII_COLUMN_KEYWORDS = {
    "email", "e-mail", "phone", "mobile", "telephone", "contact_number",
    "address", "street", "ssn", "passport", "lead_name", "customer_name",
    "full_name", "first_name", "last_name", "name",
}


def validate_upload_extension(filename: str) -> str:
    if not filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must have a valid filename.",
        )
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Allowed formats: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )
    return ext


def generate_safe_filename(original_filename: str, workspace_id: int) -> str:
    ext = validate_upload_extension(original_filename)
    stem = Path(original_filename).stem
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", stem).strip("_")[:48] or "dataset"
    token = uuid.uuid4().hex[:12]
    return f"ws_{workspace_id}_{safe_stem}_{token}{ext}"


def resolve_safe_path(base_dir: Path, target_path: Path) -> Path:
    base_resolved = base_dir.resolve()
    target_resolved = target_path.resolve()
    try:
        target_resolved.relative_to(base_resolved)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file path outside controlled storage directory.",
        ) from exc
    return target_resolved


def is_pii_column(column_name: str) -> bool:
    norm = re.sub(r"[^a-z0-9]+", "_", column_name.lower()).strip("_")
    return norm in PII_COLUMN_KEYWORDS or any(
        kw in norm for kw in ("email", "phone", "mobile", "address", "ssn")
    )


def mask_sensitive_summary(text: str) -> str:
    """Redact obvious email/phone patterns before logging or sending externally."""
    text = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[REDACTED_EMAIL]", text)
    text = re.sub(r"\+?\d[\d\s\-()]{7,}\d", "[REDACTED_PHONE]", text)
    return text
