"""The simulated register (design, Section 8.4): owners with Vietnamese names and addresses (Faker, vi_VN),
fictitious ID numbers, mobile numbers and emails on example.com (a domain reserved for examples, so that no real
person is ever addressed), and their vehicles, about 70% motorcycles. A seed makes it the same every time. The test
videos' plates, read from a local file, come first."""

from __future__ import annotations

import csv
import random
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from faker import Faker
from sqlalchemy import select
from sqlalchemy.orm import Session

from tvd_review.plates import format_plate, normalize_plate, plate_error
from tvd_review.registry.models import Owner, Vehicle

VEHICLE_TYPES = ("car", "bus", "truck", "motorcycle")
PROVINCES = ["29", "30", "31", "36", "43", "47", "49", "51", "59", "60", "61", "65", "72", "92"]
SERIES_LETTERS = "ABCDEFGHKLMNPSTUVXZ"
MODELS = {
    "car": [("Toyota", "Vios"), ("Toyota", "Corolla Cross"), ("Hyundai", "Accent"), ("Kia", "Morning"), ("Mazda", "CX-5"),
            ("Honda", "City"), ("VinFast", "VF 5"), ("Mitsubishi", "Xpander"), ("Ford", "Ranger")],
    "truck": [("Hino", "300 Series"), ("Isuzu", "QKR"), ("Hyundai", "Mighty")],
    "bus": [("Thaco", "Town"), ("Hyundai", "County")],
    "motorcycle": [("Honda", "Wave Alpha"), ("Honda", "Vision"), ("Honda", "Air Blade"), ("Yamaha", "Exciter"),
                   ("Yamaha", "Sirius"), ("Suzuki", "Raider"), ("Piaggio", "Liberty"), ("VinFast", "Feliz S")],
}
COLORS = ["Trắng", "Đen", "Bạc", "Đỏ", "Xanh dương", "Xám", "Vàng", "Nâu"]
OLDEST = date(1951, 1, 1)  # born between 1951 and 2005: from 20 to 75 years old in 2026


@dataclass(frozen=True)
class RegisterEntry:
    full_name: str
    date_of_birth: date
    id_number: str
    address: str
    phone: str
    email: str
    plate: str
    vehicle_type: str
    brand: str
    model: str
    color: str


def ascii_name(name: str) -> str:
    """'Lê Văn Chủ' becomes 'le.van.chu', for an email address."""
    text = unicodedata.normalize("NFKD", name.replace("Đ", "D").replace("đ", "d"))
    return ".".join("".join(c for c in text if not unicodedata.combining(c)).lower().split())


def read_test_plates(path: Path) -> list[tuple[str, str]]:
    """The rows of a CSV with the columns plate and vehicle_type. Its plates are real: the file stays in review/local/."""
    with path.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    plates = []
    for line, row in enumerate(rows, start=2):
        plate, vehicle_type = row.get("plate") or "", (row.get("vehicle_type") or "").strip()
        if plate_error(plate) or vehicle_type not in VEHICLE_TYPES:
            raise ValueError(f"{path}, line {line}: a plate of 5 to 12 letters or digits, and a vehicle_type among {', '.join(VEHICLE_TYPES)}")
        plates.append((normalize_plate(plate), vehicle_type))
    return plates


def generate_register(count: int, seed: int, test_plates: Sequence[tuple[str, str]] = ()) -> list[RegisterEntry]:
    """The test plates' vehicles, then ``count`` generated ones, each with its owner. The same seed gives the same
    register, on any day: nothing depends on today's date."""
    fake = Faker("vi_VN")
    fake.seed_instance(seed)
    rng = random.Random(seed)
    used = {plate for plate, _ in test_plates}
    entries = [_entry(fake, rng, plate, vehicle_type) for plate, vehicle_type in test_plates]
    while len(entries) < len(test_plates) + count:
        vehicle_type = "motorcycle" if rng.random() < 0.7 else rng.choices(("car", "truck", "bus"), weights=(8, 1, 1))[0]
        plate = _plate(rng, vehicle_type)
        if plate not in used:
            used.add(plate)
            entries.append(_entry(fake, rng, plate, vehicle_type))
    return entries


def _plate(rng: random.Random, vehicle_type: str) -> str:
    series = rng.choice(SERIES_LETTERS)
    if vehicle_type == "motorcycle":
        series += str(rng.randint(1, 9))
    return f"{rng.choice(PROVINCES)}{series}{rng.randint(0, 99999):05d}"


def _entry(fake: Faker, rng: random.Random, plate: str, vehicle_type: str) -> RegisterEntry:
    name = fake.name()
    born = OLDEST + timedelta(days=rng.randint(0, 55 * 365))
    century_and_sex = (0 if born.year < 2000 else 2) + rng.randint(0, 1)  # the digit after the province, as on ID cards
    brand, model = rng.choice(MODELS[vehicle_type])
    return RegisterEntry(
        full_name=name, date_of_birth=born,
        id_number=f"{rng.randint(1, 96):03d}{century_and_sex}{born.year % 100:02d}{rng.randint(0, 999999):06d}",
        address=fake.address().replace("\n", ", "),
        phone=f"09{rng.randint(0, 99):02d} {rng.randint(0, 999):03d} {rng.randint(0, 999):03d}",
        email=f"{ascii_name(name)}{rng.randint(1, 999)}@example.com",
        plate=plate, vehicle_type=vehicle_type, brand=brand, model=model, color=rng.choice(COLORS),
    )


def write_register(db: Session, entries: Sequence[RegisterEntry]) -> int:
    """Adds the entries whose plate (and owner's ID number) are not registered yet, so a second run adds nothing.
    Returns how many were added."""
    plates = set(db.scalars(select(Vehicle.plate)))
    id_numbers = set(db.scalars(select(Owner.id_number)))
    added = 0
    for entry in entries:
        if entry.plate in plates or entry.id_number in id_numbers:
            continue
        owner = Owner(
            full_name=entry.full_name, date_of_birth=entry.date_of_birth, id_number=entry.id_number,
            address=entry.address, phone=entry.phone, email=entry.email,
        )
        db.add(Vehicle(
            plate=entry.plate, plate_display=format_plate(entry.plate), vehicle_type=entry.vehicle_type,
            brand=entry.brand, model=entry.model, color=entry.color, owner=owner,
        ))
        plates.add(entry.plate)
        id_numbers.add(entry.id_number)
        added += 1
    db.commit()
    return added
