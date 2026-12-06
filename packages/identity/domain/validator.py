"""NIST Password Validator."""

from __future__ import annotations

import re
from typing import Pattern

NIST_PASSWORD_PATTERN: Pattern[str] = re.compile(
    r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*#?&])[A-Za-z\d@$!%*#?&]{8,}$"
)


def validate_nist_password(password: str) -> bool:
    """Validate password against NIST guidelines."""
    return bool(NIST_PASSWORD_PATTERN.match(password))
