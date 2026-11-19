def approved(make_case, **fields):
    return make_case(status="approved", plate="TEST1234", plate_source="ocr", **fields)


def owner_of(client, case):
    return client.get(f"/api/cases/{case.id}/owner")


def test_the_owner_of_a_registered_plate_is_found_with_the_fine_rule(client, logged_authority, make_case, make_vehicle, fine_rules):
    case = approved(make_case)
    make_vehicle("TEST1234", "car")
    body = owner_of(client, case).json()
    assert (body["plate"], body["found"], body["warnings"]) == ("TEST1234", True, [])
    assert body["owner"] == {
        "full_name": "Lê Văn Chủ", "date_of_birth": "1985-03-12", "id_number": "001085000001",
        "address": "Số 1 đường Thử, phường Trung Tâm, Thành phố Demo", "phone": "0912 345 678", "email": "chu1@example.com",
    }
    assert body["vehicle"] == {"plate": "TEST1234", "plate_display": "TEST1234", "vehicle_type": "car", "brand": "Toyota", "model": "Vios", "color": "Trắng"}
    assert (body["fine_rule"]["provision"], body["fine_rule"]["default_amount"]) == ("Điểm b khoản 9 Điều 6 Nghị định 168/2024/NĐ-CP", 19_000_000)


def test_a_plate_not_registered_is_not_found(client, logged_authority, make_case, fine_rules):
    assert owner_of(client, approved(make_case)).json() == {
        "plate": "TEST1234", "found": False, "owner": None, "vehicle": None, "fine_rule": None, "warnings": [],
    }


def test_the_registers_vehicle_type_decides_the_rule(client, logged_authority, make_case, make_vehicle, fine_rules):
    case = approved(make_case, vehicle_class="car")
    make_vehicle("TEST1234", "truck")
    body = owner_of(client, case).json()
    assert body["warnings"] == ["vehicle_type_mismatch"]
    assert (body["fine_rule"]["vehicle_category"], body["fine_rule"]["min_amount"]) == ("car", 18_000_000)


def test_a_motorcycle_going_the_wrong_way_has_the_motorcycle_rule(client, logged_authority, make_case, make_vehicle, fine_rules):
    case = approved(make_case, violation_type="wrong_way", vehicle_class="motorcycle")
    make_vehicle("TEST1234", "motorcycle")
    rule = owner_of(client, case).json()["fine_rule"]
    assert (rule["provision"], rule["min_amount"], rule["max_amount"]) == ("Khoản 7 Điều 7 Nghị định 168/2024/NĐ-CP", 4_000_000, 6_000_000)


def test_a_missing_fine_rule_is_said(client, logged_authority, make_case, make_vehicle):
    case = approved(make_case)
    make_vehicle("TEST1234", "car")
    body = owner_of(client, case).json()
    assert (body["found"], body["fine_rule"], body["warnings"]) == (True, None, ["no_fine_rule"])


def test_a_pending_case_has_no_owner_to_look_up(client, logged_authority, make_case):
    assert owner_of(client, make_case()).status_code == 409
