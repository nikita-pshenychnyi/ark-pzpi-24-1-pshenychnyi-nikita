"""Localization (uk/en) and internationalization helpers: units and time zones."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

SUPPORTED_LOCALES = ("uk", "en")
DEFAULT_LOCALE = "uk"

MESSAGES = {
    "uk": {
        "kit_complete": "Комплект {code} повернуто повністю ({percent}%).",
        "kit_missing": "У комплекті {code} відсутні модулі: {modules}. "
                       "Відповідальний за видачу: {person}, експедиція «{expedition}».",
        "temperature_bad": "Температура кейса {temperature} поза допустимим діапазоном.",
        "kit_not_ready": "Комплект {code} не можна видати: статус «{status}».",
        "already_returned": "Видачу {checkout_id} вже закрито.",
        "forbidden": "Потрібен токен адміністратора.",
    },
    "en": {
        "kit_complete": "Kit {code} has been returned in full ({percent}%).",
        "kit_missing": "Kit {code} is missing modules: {modules}. "
                       "Issued to: {person}, expedition \"{expedition}\".",
        "temperature_bad": "Case temperature {temperature} is out of the allowed range.",
        "kit_not_ready": "Kit {code} cannot be issued: status \"{status}\".",
        "already_returned": "Checkout {checkout_id} is already closed.",
        "forbidden": "Administrator token is required.",
    },
}


def pick_locale(accept_language: str | None) -> str:
    """Choose a supported locale from the Accept-Language header (e.g. 'en-US,en;q=0.9')."""
    for part in (accept_language or "").split(","):
        language = part.split(";")[0].strip().lower()[:2]
        if language in SUPPORTED_LOCALES:
            return language
    return DEFAULT_LOCALE


def translate(key: str, locale: str, **values) -> str:
    """Localized message by key; falls back to the default locale."""
    catalog = MESSAGES.get(locale, MESSAGES[DEFAULT_LOCALE])
    return catalog[key].format(**values)


def celsius_to_fahrenheit(temperature_c: float) -> float:
    """Convert a temperature from the metric to the US customary system."""
    return round(temperature_c * 9 / 5 + 32, 1)


def format_temperature(temperature_c: float, units: str) -> str:
    """Temperature with its unit sign: metric (°C) or imperial (°F)."""
    if units == "imperial":
        return f"{celsius_to_fahrenheit(temperature_c)} °F"
    return f"{round(temperature_c, 1)} °C"


def to_local_time(moment: datetime, time_zone: str) -> str:
    """Convert a UTC timestamp to local time of the given IANA time zone (ISO 8601)."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(ZoneInfo(time_zone)).isoformat(timespec="minutes")
