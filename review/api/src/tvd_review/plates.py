"""Plates are compared normalised: upper case, letters and digits only (design, Section 8.2). The rules are the web
app's (frontend/src/lib/plates.ts), so that the interface refuses what the API refuses."""

from __future__ import annotations

import re

MIN_LENGTH, MAX_LENGTH = 5, 12
# Province (2 digits), series, then 4 or 5 digits. A car's series is 1 or 2 letters (30A, 51LD); a motorcycle's is a
# letter and a digit (29B1). The car form is tried first.
CAR = re.compile(r"^(\d{2})([A-Z]{1,2})(\d{4,5})$")
MOTORCYCLE = re.compile(r"^(\d{2})([A-Z]\d)(\d{4,5})$")


def normalize_plate(text: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def plate_error(text: str) -> str | None:
    """Why a typed plate cannot be accepted, or None."""
    plate = normalize_plate(text)
    if not plate:
        return "A plate is needed"
    if not MIN_LENGTH <= len(plate) <= MAX_LENGTH:
        return f"A plate has {MIN_LENGTH} to {MAX_LENGTH} letters or digits"
    return None


def is_vietnamese_plate(text: str) -> bool:
    plate = normalize_plate(text)
    return bool(CAR.match(plate) or MOTORCYCLE.match(plate))


def format_plate(text: str) -> str:
    """The written form (30A-123.45), or the plate unchanged when it is not Vietnamese."""
    plate = normalize_plate(text)
    match = CAR.match(plate) or MOTORCYCLE.match(plate)
    if not match:
        return plate
    province, series, number = match.groups()
    digits = f"{number[:3]}.{number[3:]}" if len(number) == 5 else number
    return f"{province}{series}-{digits}"
