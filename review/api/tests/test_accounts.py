from tvd_review.accounts.models import Role
from tvd_review.accounts.service import authenticate, create_account, find_account


def test_an_account_is_stored_with_a_hashed_password(db, hasher):
    user = create_account(
        db, hasher, username="truongphong", password="mat-khau-dung", full_name="Nguyễn Văn A",
        title="Trưởng phòng", unit="Phòng CSGT (giả lập)", role=Role.AUTHORITY,
    )
    db.commit()
    stored = find_account(db, "truongphong")
    assert stored is not None and stored.id == user.id
    assert stored.role == Role.AUTHORITY
    assert stored.password_hash != "mat-khau-dung"


def test_the_right_password_authenticates(db, hasher, make_account):
    make_account(username="canbo")
    user = authenticate(db, hasher, "canbo", "mat-khau-thu-nghiem")
    assert user is not None and user.username == "canbo"


def test_a_wrong_password_or_an_unknown_name_does_not(db, hasher, make_account):
    make_account(username="canbo")
    assert authenticate(db, hasher, "canbo", "mat-khau-sai") is None
    assert authenticate(db, hasher, "khong-co-ai", "mat-khau-thu-nghiem") is None
