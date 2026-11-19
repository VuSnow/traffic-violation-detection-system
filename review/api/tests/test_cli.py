from tvd_review.accounts.service import authenticate
from tvd_review.cli import main

ACCOUNTS = """\
accounts:
  - username: truongphong
    password: mat-khau-truong-phong
    full_name: Nguyễn Văn A
    title: Trưởng phòng
    unit: Phòng CSGT (giả lập)
    role: authority
  - username: canbo
    password: mat-khau-can-bo
    full_name: Trần Thị B
    title: Cán bộ
    unit: Phòng CSGT (giả lập)
    role: officer
"""


def write(tmp_path, text):
    path = tmp_path / "accounts.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_create_accounts_creates_each_account_once(settings, monkeypatch, tmp_path, capsys, db, hasher):
    monkeypatch.setenv("REVIEW_DATABASE_URL", settings.database_url)
    path = write(tmp_path, ACCOUNTS)
    assert main(["create-accounts", str(path)]) == 0
    assert main(["create-accounts", str(path)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "created truongphong (authority)",
        "created canbo (officer)",
        "skipped truongphong: already exists",
        "skipped canbo: already exists",
    ]
    assert authenticate(db, hasher, "canbo", "mat-khau-can-bo") is not None


def test_a_username_twice_in_the_file_is_created_once(settings, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("REVIEW_DATABASE_URL", settings.database_url)
    path = write(tmp_path, ACCOUNTS.replace("username: canbo", "username: truongphong"))
    assert main(["create-accounts", str(path)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "created truongphong (authority)",
        "skipped truongphong: already exists",
    ]


def test_a_wrong_file_is_refused_with_its_reason(settings, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("REVIEW_DATABASE_URL", settings.database_url)
    path = write(tmp_path, ACCOUNTS.replace("role: officer", "role: admin"))
    assert main(["create-accounts", str(path)]) == 2
    error = capsys.readouterr().err
    assert str(path) in error and "role" in error
