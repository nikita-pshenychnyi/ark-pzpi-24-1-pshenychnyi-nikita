"""Mathematical processing of stored data: return statistics, temperature, loss risk."""
import statistics
from collections import Counter
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import i18n
from ..crud import Repository
from ..models import Checkout, Discrepancy, Kit, Module, SensorReading
from .settings import read_settings, temperature_range

SECONDS_PER_HOUR = 3600
MIN_TREND_SPAN_HOURS = 1  # a shorter series gives a meaningless slope


def return_statistics(db: Session) -> dict:
    """Share of full returns, mean and median return time, number of lost modules."""
    closed = list(db.scalars(select(Checkout).where(Checkout.returned_at.is_not(None))))
    with_losses = {row.checkout_id for row in db.scalars(
        select(Discrepancy).where(Discrepancy.kind == "missing"))}
    durations = [hours_between(c.issued_at, c.returned_at) for c in closed]
    full_returns = sum(1 for c in closed if c.id not in with_losses)
    lost_modules = db.query(Discrepancy).filter(Discrepancy.kind == "missing").count()
    return {
        "closed_checkouts": len(closed),
        "full_return_rate_percent": percent(full_returns, len(closed)),
        "mean_return_hours": round(statistics.fmean(durations), 2) if durations else None,
        "median_return_hours": round(statistics.median(durations), 2) if durations else None,
        "lost_modules": lost_modules,
    }


def temperature_statistics(db: Session, kit_id: int, units: str | None = None) -> dict:
    """Descriptive statistics and linear trend of the case temperature of one kit."""
    Repository(Kit).get(db, kit_id)
    readings = list(db.scalars(select(SensorReading).where(SensorReading.kit_id == kit_id)
                               .order_by(SensorReading.recorded_at)))
    units = units or read_settings(db)["units"]
    values = [r.temperature_c for r in readings]
    if not values:
        return {"kit_id": kit_id, "count": 0, "units": units}
    min_c, max_c = temperature_range(db)
    out_of_range = sum(1 for value in values if not min_c <= value <= max_c)
    hours = [hours_between(readings[0].recorded_at, r.recorded_at) for r in readings]
    convert = i18n.celsius_to_fahrenheit if units == "imperial" else lambda v: round(v, 1)
    return {
        "kit_id": kit_id,
        "count": len(values),
        "units": units,
        "mean": convert(statistics.fmean(values)),
        "min": convert(min(values)),
        "max": convert(max(values)),
        "std_dev_c": round(statistics.pstdev(values), 2),
        "out_of_range": out_of_range,
        "out_of_range_percent": percent(out_of_range, len(values)),
        "trend_c_per_hour": (linear_trend(hours, values)
                             if hours[-1] >= MIN_TREND_SPAN_HOURS else None),
    }


def module_loss_risk(db: Session, top: int = 10) -> list[dict]:
    """Loss risk of each module: Laplace-smoothed share of issues that ended in loss."""
    issues = Counter()
    for checkout in db.scalars(select(Checkout)):
        for module in db.get(Kit, checkout.kit_id).modules:
            issues[module.id] += 1
    losses = Counter(row.module_id for row in db.scalars(
        select(Discrepancy).where(Discrepancy.kind == "missing")))
    ranking = []
    for module in db.scalars(select(Module)):
        risk = (losses[module.id] + 1) / (issues[module.id] + 2)
        ranking.append({"module_id": module.id, "nfc_uid": module.nfc_uid,
                        "issues": issues[module.id], "losses": losses[module.id],
                        "risk": round(risk, 3)})
    ranking.sort(key=lambda item: (-item["risk"], item["module_id"]))
    return ranking[:top]


def linear_trend(x_values: list[float], y_values: list[float]) -> float:
    """Slope of the least squares line y = a + b*x (0 when x does not vary)."""
    if len(x_values) < 2:
        return 0.0
    mean_x, mean_y = statistics.fmean(x_values), statistics.fmean(y_values)
    spread = sum((x - mean_x) ** 2 for x in x_values)
    if spread == 0:
        return 0.0
    covariance = sum((x - mean_x) * (y - mean_y) for x, y in zip(x_values, y_values))
    return round(covariance / spread, 3)


def hours_between(start: datetime, end: datetime) -> float:
    """Duration between two timestamps in hours (SQLite returns them without zone)."""
    return (as_utc(end) - as_utc(start)).total_seconds() / SECONDS_PER_HOUR


def as_utc(moment: datetime) -> datetime:
    """Treat a timestamp without zone as UTC (all timestamps are stored in UTC)."""
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def percent(part: int, whole: int) -> float:
    """Part of a whole in percent, rounded to 0.1 (0 for an empty whole)."""
    return round(part / whole * 100, 1) if whole else 0.0
