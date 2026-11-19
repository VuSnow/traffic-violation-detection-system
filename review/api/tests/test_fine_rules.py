import pytest
from pydantic import ValidationError
from sqlalchemy import select

from conftest import FINE_RULES_FILE
from tvd_review.accounts.models import Role
from tvd_review.cli import main
from tvd_review.decisions.models import FineRule
from tvd_review.decisions.rules import FineRuleEntry, FineRulesFile, default_amount, legal_bases, load_fine_rules, rule_for, vehicle_category


def entry(**fields):
    values = dict(violation_type="red_light", vehicle_category="car", provision="Điều thử", description="Hành vi thử", min_amount=1000, max_amount=3000)
    return FineRuleEntry(**{**values, **fields})


def test_the_projects_rules_and_bases_are_loaded(db, fine_rules):
    assert len(db.scalars(select(FineRule)).all()) == 4
    bases = legal_bases(db)
    assert len(bases) == 3
    assert bases[0].startswith("Căn cứ Luật Xử lý vi phạm hành chính")


def test_loading_again_updates_the_rules_and_replaces_the_bases(db, fine_rules):
    assert load_fine_rules(db, FineRulesFile(legal_bases=["Căn cứ thử;"], rules=[entry()])) == ["updated red_light car", "legal bases: 1"]
    db.expire_all()
    assert rule_for(db, "red_light", "car").provision == "Điều thử"
    assert legal_bases(db) == ["Căn cứ thử;"]


def test_a_range_upside_down_is_refused():
    with pytest.raises(ValidationError, match="min_amount"):
        entry(min_amount=3000, max_amount=1000)


@pytest.mark.parametrize("vehicle, category", [("car", "car"), ("bus", "car"), ("truck", "car"), ("motorcycle", "motorcycle"), ("bicycle", None)])
def test_vehicles_fall_in_the_categories_of_the_rules(vehicle, category):
    assert vehicle_category(vehicle) == category


def test_the_default_amount_is_the_middle_of_the_range(db, fine_rules):
    assert default_amount(rule_for(db, "red_light", "truck")) == 19_000_000
    assert default_amount(rule_for(db, "wrong_way", "motorcycle")) == 5_000_000
    assert rule_for(db, "red_light", "bicycle") is None


def test_the_authority_reads_the_rules(client, make_account, log_in, fine_rules):
    make_account(Role.AUTHORITY, username="truongphong")
    log_in("truongphong")
    rules = client.get("/api/fine-rules").json()
    assert [(rule["violation_type"], rule["vehicle_category"], rule["default_amount"]) for rule in rules] == [
        ("red_light", "car", 19_000_000), ("red_light", "motorcycle", 5_000_000),
        ("wrong_way", "car", 19_000_000), ("wrong_way", "motorcycle", 5_000_000),
    ]


def test_the_load_fine_rules_command_reads_the_projects_file(settings, monkeypatch, capsys):
    monkeypatch.setenv("REVIEW_DATABASE_URL", settings.database_url)
    assert main(["load-fine-rules", str(FINE_RULES_FILE)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "added red_light car", "added red_light motorcycle", "added wrong_way car", "added wrong_way motorcycle", "legal bases: 3",
    ]
