"""Settings of the IoT client: defaults, validation, storage in config.json."""
import json

CONFIG_FILE = "config.json"

DEFAULTS = {
    "device_id": "case-001",
    "kit_id": 1,
    "server_url": "http://127.0.0.1:8000",
    "ca_file": "",  # certificate of the server for HTTPS (self-signed in deployment)
    "device_token": "device-dev-token",
    "wifi_ssid": "",
    "wifi_password": "",
    "language": "uk",
    "sample_interval_s": 60,
    "ema_alpha": 0.3,
    "hysteresis_c": 2.0,
    "min_case_temperature_c": -20.0,
    "max_case_temperature_c": 45.0,
    "buffer_capacity": 500,
    "aggregate_group": 5,
    "scan_rounds": 3,
    "scan_threshold": 2,
    "planned_uids": [],
}

# key -> (type, minimum, maximum); None means "no limit"
RULES = {
    "kit_id": (int, 1, None),
    "sample_interval_s": (int, 5, 3600),
    "ema_alpha": (float, 0.01, 1.0),
    "hysteresis_c": (float, 0.0, 10.0),
    "min_case_temperature_c": (float, -60.0, 100.0),
    "max_case_temperature_c": (float, -60.0, 100.0),
    "buffer_capacity": (int, 10, 5000),
    "aggregate_group": (int, 1, 60),
    "scan_rounds": (int, 1, 10),
    "scan_threshold": (int, 1, 10),
}
CHOICES = {"language": ("uk", "en")}
SECRET_KEYS = ("device_token", "wifi_password")


class ConfigError(Exception):
    """Raised for an unknown key or a value out of the allowed range."""


class DeviceConfig:
    """Current settings of the device with validation of every change."""

    def __init__(self, values=None, path=CONFIG_FILE):
        self.path = path
        self.values = dict(DEFAULTS)
        for key, value in (values or {}).items():
            self.set(key, value)

    @classmethod
    def load(cls, path=CONFIG_FILE):
        """Read settings from a JSON file; missing file means default settings."""
        try:
            with open(path) as file:
                return cls(json.load(file), path)
        except OSError:
            return cls(None, path)

    def save(self):
        with open(self.path, "w") as file:
            json.dump(self.values, file)

    def get(self, key):
        return self.values[key]

    def set(self, key, value):
        """Change one setting after type and range checks."""
        if key not in DEFAULTS:
            raise ConfigError("unknown setting: " + key)
        if key in RULES:
            value = convert(key, value)
        elif key in CHOICES and value not in CHOICES[key]:
            raise ConfigError(key + " must be one of " + ", ".join(CHOICES[key]))
        self.update({key: value})

    def update(self, changes):
        """Apply already converted values together, only if the result is consistent."""
        candidate = dict(self.values)
        candidate.update(changes)
        if candidate["scan_threshold"] > candidate["scan_rounds"]:
            raise ConfigError("scan_threshold must not exceed scan_rounds")
        if candidate["min_case_temperature_c"] >= candidate["max_case_temperature_c"]:
            raise ConfigError("min_case_temperature_c must be less than max")
        self.values = candidate

    def apply_server_config(self, server_config):
        """Take the kit plan and the temperature range received from the server."""
        self.update({
            "planned_uids": [str(uid) for uid in server_config["planned_uids"]],
            "min_case_temperature_c": convert(
                "min_case_temperature_c", server_config["min_case_temperature_c"]),
            "max_case_temperature_c": convert(
                "max_case_temperature_c", server_config["max_case_temperature_c"]),
        })

    def public_view(self):
        """Settings for display: secrets are hidden."""
        return {key: ("***" if key in SECRET_KEYS and value else value)
                for key, value in self.values.items()}


def convert(key, value):
    """Convert a value (also a string typed in the console) and check its range."""
    value_type, minimum, maximum = RULES[key]
    try:
        value = value_type(value)
    except (TypeError, ValueError):
        raise ConfigError(key + " must be " + value_type.__name__)
    if minimum is not None and value < minimum or maximum is not None and value > maximum:
        raise ConfigError("{} must be in [{}, {}]".format(key, minimum, maximum))
    return value
