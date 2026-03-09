"""Validation helpers for route and model inputs."""
from datetime import datetime


def sanitize_text(value, max_len=120):
    """Normalize text input safely."""
    if value is None:
        return ''
    clean = str(value).strip()
    if len(clean) > max_len:
        clean = clean[:max_len]
    return clean


def parse_positive_int(value, default=1, minimum=1, maximum=100):
    """Parse integer value in range."""
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(parsed, maximum))


def parse_non_negative_float(value, default=0.0, maximum=1_000_000.0):
    """Parse float value in range."""
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(parsed, maximum))


def is_valid_iso_date(date_str):
    """Validate YYYY-MM-DD date format."""
    if not date_str:
        return False
    try:
        datetime.strptime(date_str, '%Y-%m-%d')
        return True
    except (ValueError, TypeError):
        return False
