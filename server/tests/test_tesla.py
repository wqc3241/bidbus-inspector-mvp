"""Tesla Vehicle Condition Report: the inspector's seller link and the report section (app/tesla.py), with the Tesla report service faked."""
import pytest
from conftest import PASS
from test_reports import make

from app import config, tesla

REPORT = {
    "read_at": "2026-12-02T20:00:00Z", "authorized_on": "2026-12-02", "odometer_miles": 15720, "software_version": "2025.44.3",
    "battery_level": 78, "range_miles": 241, "charge_limit": 80, "battery_health": 91.5, "battery_capacity_kwh": 69.2,
    "full_self_driving": "Active", "model_and_trim": "Model Y Long Range", "autopilot_hardware": "Hardware 4",
    "vehicle_details": [{"label": "Model year", "value": "2023"}, {"label": "Trim", "value": "Long Range Dual Motor All-Wheel Drive"},
                        {"label": "Exterior color", "value": "Pearl White Multi-Coat"}],
    "features": [f"Feature {i}" for i in range(1, 11)],
    "warranties": [{"name": "Basic Vehicle Limited Warranty", "end_date": "2027-03-11", "end_miles": 50000, "expired": False},
                   {"name": "Used Vehicle Limited Warranty", "not_started": True, "expired": False, "coverage_years": 1, "coverage_miles": 10000,
                    "begins_after_name": "Basic Vehicle Limited Warranty"},
                   {"name": "Roadside", "end_date": "2025-01-01", "end_miles": 50000, "expired": True}],
    "service_visits": [{"date": "2023-05-16", "type": "Service center", "work_items": ["Brake Fluid Check", "Filter - Cabin (Remove & Replace)"]},
                       {"date": "2023-02-10", "type": "Mobile service", "work_items": ["Tire Rotation"]},
                       {"date": "2022-11-09", "type": "Body shop", "work_items": [f"Line {i}" for i in range(1, 9)]},
                       {"date": "2022-08-20", "type": "Collision partner", "work_items": []}],
    "vin": "7SAYGDEE5NF000422",
}


@pytest.fixture
def service(monkeypatch):
    calls, state = [], {"status": "none"}
    monkeypatch.setattr(config, "TESLA_REPORT_URL", "https://tesla.example")
    monkeypatch.setattr(config, "TESLA_REPORT_KEY", "k")
    tesla._cache.clear()

    def create(name, vin):
        calls.append((name, vin))
        return {"id": "a" * 16, "url": "https://tesla.example/i/" + "b" * 48}

    def result(rid, fresh=False):
        assert rid == "a" * 16
        return dict(state)
    monkeypatch.setattr(tesla, "create_link", create)
    monkeypatch.setattr(tesla, "result", result)
    return calls, state


def test_link_made_once_and_status(client, service):
    calls, state = service
    iid = "0b6d2c2e-5d0e-4a39-9b33-1f3c3b0a9d11"
    r = client.post(f"/api/inspections/{iid}/tesla-link", json={"name": "2022 Tesla Model Y", "vin": "7saygdee5nf000422"}, headers=PASS)
    assert r.status_code == 200 and r.json() == {"url": "https://tesla.example/i/" + "b" * 48, "status": "none"}
    assert calls == [("2022 Tesla Model Y", "7SAYGDEE5NF000422")]
    state.update(status="reading")
    assert client.post(f"/api/inspections/{iid}/tesla-link", json={"name": "x"}, headers=PASS).json()["status"] == "reading"
    assert len(calls) == 1  # the same link again
    state.update(status="failed", failure_code="wrong_account")
    assert client.get(f"/api/inspections/{iid}/tesla-link", headers=PASS).json() == {"url": "https://tesla.example/i/" + "b" * 48, "status": "failed", "failure_code": "wrong_account"}
    assert client.get(f"/api/inspections/{iid}/tesla-link").status_code == 401
    assert client.get("/api/inspections/0b6d2c2e-0000-4a39-9b33-1f3c3b0a9d11/tesla-link", headers=PASS).status_code == 404


def test_not_set_up(client):
    assert client.post("/api/inspections/abc/tesla-link", json={}, headers=PASS).status_code == 404


def test_reports_show_the_reading(client, service):
    _, state = service
    token, iid = make("tesla-model-y")
    assert "Vehicle Health Status" not in client.get(f"/r/{token}/dealer").text  # no link
    client.post(f"/api/inspections/{iid}/tesla-link", json={"name": "Tesla"}, headers=PASS)
    state.update(status="reading")
    assert "Vehicle Health Status" not in client.get(f"/r/{token}/dealer").text
    state.clear()
    state.update(status="connected", report=REPORT)
    dealer, seller = client.get(f"/r/{token}/dealer").text, client.get(f"/r/{token}/seller").text
    assert "<h2>Vehicle Health Status</h2>" in dealer and "<b>Vehicle Condition Report</b>" in seller
    for page in (dealer, seller):
        assert "read on Dec 2, 2026, the day the seller authorized the check" in page
        assert "15,720 mi" in page and "91.5%" in page and "69.2 kWh" in page and "Hardware 4" in page
        assert "Pearl White Multi-Coat" in page and "Feature 10" in page
        assert "Ends Mar 11, 2027" in page and "34,280" in page and "Not started" in page and "Starts after Basic Vehicle Limited Warranty ends" in page
        assert "Ended Jan 1, 2025" in page and "Service history · 4 visits" in page and "Show all" in page and "Line 8" in page
        assert "Tire pressure" not in page
    assert "not a guarantee" in dealer and "guarantee" not in seller.lower()


def test_report_without_the_service(client, service, monkeypatch):
    _, state = service
    token, iid = make("tesla-model-y")
    client.post(f"/api/inspections/{iid}/tesla-link", json={}, headers=PASS)

    def down(rid, fresh=False):
        raise tesla.TeslaError("down")
    monkeypatch.setattr(tesla, "result", down)
    r = client.get(f"/r/{token}/dealer")
    assert r.status_code == 200 and "Vehicle Health Status" not in r.text


def test_cache_drops_old_readings(monkeypatch):
    tesla._cache.clear()
    monkeypatch.setattr(tesla, "_call", lambda method, path, **kw: {"status": "connected", "report": REPORT})
    tesla.result("a" * 16)
    tesla._cache["a" * 16] = (tesla._cache["a" * 16][0] - tesla.CACHE_S - 1, tesla._cache["a" * 16][1])
    tesla.result("b" * 16)
    assert list(tesla._cache) == ["b" * 16]
