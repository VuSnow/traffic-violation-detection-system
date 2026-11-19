import pytest

from tvd_review.plates import format_plate, is_vietnamese_plate, normalize_plate, plate_error


def test_a_plate_is_normalised_to_upper_case_letters_and_digits():
    assert normalize_plate(" 30a-123.45 ") == "30A12345"


@pytest.mark.parametrize("text", ["30a-123.45", "AB123", "ABCDEF123456"])
def test_five_to_twelve_letters_or_digits_are_accepted(text):
    assert plate_error(text) is None


@pytest.mark.parametrize("text, error", [(" -. ", "A plate is needed"), ("30-A.1", "A plate has 5 to 12 letters or digits"),
                                         ("30A1234567890", "A plate has 5 to 12 letters or digits")])
def test_other_plates_are_refused_with_the_reason(text, error):
    assert plate_error(text) == error


@pytest.mark.parametrize("text, vietnamese", [("30A12345", True), ("51LD12345", True), ("29B112345", True), ("AB123", False), ("3A12345", False)])
def test_vietnamese_plates_are_recognised(text, vietnamese):
    assert is_vietnamese_plate(text) is vietnamese


@pytest.mark.parametrize("text, written", [("30A12345", "30A-123.45"), ("30A1234", "30A-1234"), ("51LD12345", "51LD-123.45"),
                                           ("29B112345", "29B1-123.45"), ("AB123", "AB123")])
def test_plates_are_written_as_people_write_them(text, written):
    assert format_plate(text) == written
