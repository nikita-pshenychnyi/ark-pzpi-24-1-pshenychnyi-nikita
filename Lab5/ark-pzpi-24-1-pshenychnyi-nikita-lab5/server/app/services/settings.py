"""System settings with default values; stored in the 'settings' table."""
from sqlalchemy.orm import Session

from ..models import Setting

DEFAULT_SETTINGS = {
    "min_case_temperature_c": "-20",
    "max_case_temperature_c": "45",
    "default_locale": "uk",
    "units": "metric",
    "time_zone": "Europe/Kyiv",
}


def read_settings(db: Session) -> dict[str, str]:
    """All settings: stored values override the defaults."""
    settings = dict(DEFAULT_SETTINGS)
    settings.update({row.key: row.value for row in db.query(Setting).all()})
    return settings


def write_settings(db: Session, changes: dict[str, str]) -> dict[str, str]:
    """Save changed settings and return the full set."""
    for key, value in changes.items():
        db.merge(Setting(key=key, value=str(value)))
    db.commit()
    return read_settings(db)


def temperature_range(db: Session) -> tuple[float, float]:
    """Allowed case temperature range in degrees Celsius."""
    settings = read_settings(db)
    return (float(settings["min_case_temperature_c"]),
            float(settings["max_case_temperature_c"]))
