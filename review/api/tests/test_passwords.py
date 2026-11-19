from tvd_review.accounts.passwords import Argon2PasswordHasher


def test_a_hash_hides_the_password_and_verifies_it():
    hasher = Argon2PasswordHasher()
    hashed = hasher.hash("mat-khau-dung")
    assert "mat-khau-dung" not in hashed
    assert hashed.startswith("$argon2id$")
    assert hasher.verify("mat-khau-dung", hashed)


def test_a_wrong_password_does_not_verify():
    hasher = Argon2PasswordHasher()
    assert not hasher.verify("mat-khau-sai", hasher.hash("mat-khau-dung"))


def test_the_same_password_hashes_differently_each_time():
    hasher = Argon2PasswordHasher()
    assert hasher.hash("mat-khau") != hasher.hash("mat-khau")
