import pytest

from tvd_review.words import amount_in_words


@pytest.mark.parametrize(
    "amount, words",
    [
        (19_000_000, "Mười chín triệu đồng"),
        (4_500_000, "Bốn triệu năm trăm nghìn đồng"),
        (18_250_000, "Mười tám triệu hai trăm năm mươi nghìn đồng"),
        (5_105_000, "Năm triệu một trăm linh năm nghìn đồng"),
        (20_000_000, "Hai mươi triệu đồng"),
        (21_000_000, "Hai mươi mốt triệu đồng"),
        (15_000_000, "Mười lăm triệu đồng"),
    ],
)
def test_an_amount_is_written_in_vietnamese_words(amount, words):
    assert amount_in_words(amount) == words
