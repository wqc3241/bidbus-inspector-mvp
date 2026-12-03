"""Tesla Vehicle Condition Report for a Tesla inspection, through the Tesla report service
(wqc3241/bidbus-tesla-report-prototype, seller site). The service holds the Tesla app, the seller's sign-in and the read;
this server asks it for one seller link per inspection and reads the result for the reports. Nothing from Tesla is
stored here: the reports ask the service each time (it deletes a reading 30 days after the read)."""
import logging
import time
from datetime import date, datetime
from zoneinfo import ZoneInfo

import httpx

from . import config

log = logging.getLogger(__name__)
PACIFIC = ZoneInfo("America/Los_Angeles")
_cache: dict[str, tuple[float, dict]] = {}
CACHE_S = 20


class TeslaError(Exception):
    pass


def enabled() -> bool:
    return bool(config.TESLA_REPORT_URL and config.TESLA_REPORT_KEY)


def _call(method: str, path: str, **kw) -> dict:
    try:
        r = httpx.request(method, f"{config.TESLA_REPORT_URL}{path}", headers={"x-internal-key": config.TESLA_REPORT_KEY}, timeout=8, **kw)
    except httpx.HTTPError as e:
        raise TeslaError(f"Tesla report service not reached: {type(e).__name__}") from e
    if r.status_code != 200:
        raise TeslaError(f"Tesla report service answered {r.status_code}")
    return r.json()


def create_link(name: str, vin: str | None) -> dict:
    """{id, url}: a new seller link; with a 17-character VIN only that car is read"""
    return _call("POST", "/internal/inspection-link", json={"name": name, "vin": vin or ""})


def result(record_id: str, fresh: bool = False) -> dict:
    """{status: none | reading | connected | failed, failure_code?, report?}"""
    t = time.monotonic()
    for k in [k for k, (at, _) in _cache.items() if t - at >= CACHE_S]:  # expired entries go, so readings are not kept in memory
        _cache.pop(k, None)
    hit = _cache.get(record_id)
    if hit and not fresh:
        return hit[1]
    out = _call("GET", f"/internal/inspection/{record_id}")
    _cache[record_id] = (time.monotonic(), out)
    return out


# ---------- the report section (layout of the dealer site's Vehicle Health Status card) ----------

def _day(d: str | None) -> str | None:
    try:
        x = date.fromisoformat(d or "")
    except ValueError:
        return None
    return f"{x:%b} {x.day}, {x.year}"


def _months_left(end: str, today: date) -> int | None:
    try:
        e = date.fromisoformat(end)
    except (TypeError, ValueError):
        return None
    return max((e.year - today.year) * 12 + e.month - today.month - (1 if e.day < today.day else 0), 0)


def _warranty(w: dict, odometer, today: date) -> dict:
    """one warranty as two figures, Months left and Miles left, each with a small line under it"""
    if w.get("not_started"):
        cover = " or ".join(x for x in (
            f"{w['coverage_years']} {'year' if w['coverage_years'] == 1 else 'years'}" if w.get("coverage_years") is not None else "",
            f"{w['coverage_miles']:,} mi" if w.get("coverage_miles") is not None else "") if x)
        start = f"Starts after {w['begins_after_name']} ends" if w.get("begins_after_name") else "Starts later"
        return {"name": w.get("name"), "cells": [("Months left", "Not started", start, False), ("Miles left", "Not started", cover, False)]}
    cells = []
    if w.get("expired"):
        cells.append(("Months left", "Expired", f"Ended {_day(w.get('end_date')) or ''}".strip(), True))
        if w.get("end_miles") is not None:
            cells.append(("Miles left", "Expired", f"Ended at {w['end_miles']:,} mi", True))
        elif w.get("unlimited_miles"):
            cells.append(("Miles left", "Expired", "No mileage limit", True))
    else:
        m = _months_left(w.get("end_date"), today)
        if m is not None:
            cells.append(("Months left", str(m), f"Ends {_day(w['end_date'])}", False))
        if w.get("unlimited_miles"):
            cells.append(("Miles left", "Unlimited", "No mileage limit", False))
        elif odometer is not None and w.get("end_miles") is not None:
            cells.append(("Miles left", f"{max(w['end_miles'] - odometer, 0):,}", f"Ends at {w['end_miles']:,} mi", False))
    return {"name": w.get("name"), "cells": cells}


def section(r: dict | None) -> dict | None:
    """what the report pages show from the service's report (the dealer payload), or None"""
    if not r:
        return None
    has = lambda v: v is not None and v != ""  # noqa: E731
    pct = lambda v: f"{v}%" if has(v) else None  # noqa: E731
    details = r.get("vehicle_details") or []
    top = [("Odometer", f"{r['odometer_miles']:,} mi" if has(r.get("odometer_miles")) else None), ("Software version", r.get("software_version")),
           ("Battery level", pct(r.get("battery_level"))), ("Range at this level", f"{r['range_miles']} mi" if has(r.get("range_miles")) else None),
           ("Charge limit", pct(r.get("charge_limit"))), ("Battery health", pct(r.get("battery_health"))),
           ("Usable battery capacity", f"{r['battery_capacity_kwh']} kWh" if has(r.get("battery_capacity_kwh")) else None),
           ("Autopilot hardware", r.get("autopilot_hardware")), ("Full Self-Driving Capability", r.get("full_self_driving"))]
    if not details:
        top += [("Trim", r.get("model_and_trim")), ("Wheels", r.get("wheels"))]
    today = datetime.now(PACIFIC).date()
    visits = [{"date": _day(v.get("date")) or v.get("date"), "type": v.get("type"), "work": v.get("work_items") or []} for v in r.get("service_visits") or []]
    return {"source": _day(r.get("authorized_on")), "top": [(k, v) for k, v in top if has(v)],
            "built": [(d["label"], d["value"]) for d in details], "features": r.get("features") or [],
            "warranties": [_warranty(w, r.get("odometer_miles"), today) for w in r.get("warranties") or []], "visits": visits,
            # the latest 3 visits with up to 6 lines each, and one Show all for the whole list
            "fold": len(visits) > 3 or any(len(v["work"]) > 6 for v in visits[:3])}
