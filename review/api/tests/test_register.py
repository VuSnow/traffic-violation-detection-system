import pytest

from tvd_review.cli import main
from tvd_review.plates import format_plate, is_vietnamese_plate
from tvd_review.registry.generator import generate_register, read_test_plates, write_register
from tvd_review.registry.service import SqlVehicleRegistry


def plates_file(tmp_path, text):
    path = tmp_path / "test_plates.csv"
    path.write_text(text, encoding="utf-8")
    return path


def test_the_same_seed_gives_the_same_register():
    assert generate_register(20, seed=7) == generate_register(20, seed=7)
    assert generate_register(20, seed=7) != generate_register(20, seed=8)


def test_about_seven_vehicles_in_ten_are_motorcycles():
    types = [entry.vehicle_type for entry in generate_register(300, seed=2026)]
    assert 0.6 <= types.count("motorcycle") / len(types) <= 0.8
    assert {"car", "truck", "bus"} <= set(types)


def test_generated_plates_are_vietnamese_and_unique():
    plates = [entry.plate for entry in generate_register(300, seed=2026)]
    assert len(set(plates)) == 300
    assert all(is_vietnamese_plate(plate) for plate in plates)


def test_generated_people_are_fictitious_and_well_formed():
    for entry in generate_register(50, seed=2026):
        assert entry.email.endswith("@example.com")
        assert len(entry.id_number) == 12 and entry.id_number.isdigit()
        assert entry.phone.startswith("09")
        assert entry.full_name and entry.address
        assert 1951 <= entry.date_of_birth.year <= 2006


def test_the_test_plates_come_first(tmp_path):
    test_plates = read_test_plates(plates_file(tmp_path, "plate,vehicle_type\ntest-1234,car\nTEST5678,motorcycle\n"))
    entries = generate_register(5, seed=1, test_plates=test_plates)
    assert [(entry.plate, entry.vehicle_type) for entry in entries[:2]] == [("TEST1234", "car"), ("TEST5678", "motorcycle")]
    assert len(entries) == 7


def test_a_wrong_test_plates_file_is_refused_with_its_line(tmp_path):
    with pytest.raises(ValueError, match="line 3"):
        read_test_plates(plates_file(tmp_path, "plate,vehicle_type\nTEST1234,car\nAB,car\n"))


def test_writing_twice_adds_nothing_and_the_registry_finds_any_written_form(db):
    entries = generate_register(10, seed=3)
    assert write_register(db, entries) == 10
    assert write_register(db, entries) == 0
    vehicle = SqlVehicleRegistry(db).find(format_plate(entries[0].plate).lower())
    assert (vehicle.plate, vehicle.owner.full_name) == (entries[0].plate, entries[0].full_name)
    assert SqlVehicleRegistry(db).find("NOPLATE1") is None


def test_the_generate_register_command_adds_the_test_plates(settings, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("REVIEW_DATABASE_URL", settings.database_url)
    path = plates_file(tmp_path, "plate,vehicle_type\nTEST1234,car\n")
    assert main(["generate-register", "--count", "5", "--test-plates", str(path)]) == 0
    assert capsys.readouterr().out.strip() == "added 6 vehicles (1 test plates, seed 2026)"
