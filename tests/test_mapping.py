from app.api import normalize_date, suggest_mapping


def test_alias_rules_map_known_headers():
    columns = ["Tracking Number", "Origin", "Destination", "Ship Date", "Delivered At", "Status"]
    assert suggest_mapping(columns) == {
        "shipment_id": "Tracking Number",
        "origin": "Origin",
        "destination": "Destination",
        "ship_date": "Ship Date",
        "delivered_at": "Delivered At",
        "status": "Status",
    }


def test_normalize_date_accepts_supported_formats():
    assert normalize_date("2026-10-20") == "2026-10-20"
    assert normalize_date("20/10/2026") == "2026-10-20"
    assert normalize_date("20-10-2026") == "2026-10-20"


def test_normalize_date_rejects_unknown_format():
    assert normalize_date("October 20, 2026") is None
