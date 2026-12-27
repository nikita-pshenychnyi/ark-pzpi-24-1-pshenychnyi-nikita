"""IoT client of the kit case: measuring, kit scan, buffering and data exchange."""
import time

import logic
from api_client import ServerError, ServerUnavailable


def utc_timestamp():
    """Current UTC time in ISO 8601 (works in MicroPython, which has no datetime)."""
    year, month, day, hour, minute, second = time.gmtime()[:6]
    return "{:04d}-{:02d}-{:02d}T{:02d}:{:02d}:{:02d}Z".format(
        year, month, day, hour, minute, second)


class CaseDevice:
    """Device logic independent of the hardware: the hardware object is injected."""

    def __init__(self, config, hardware, client, clock=utc_timestamp):
        self.config = config
        self.hardware = hardware
        self.client = client
        self.clock = clock
        self.buffer = logic.ReadingBuffer(config.get("buffer_capacity"))
        self.pending_return = None
        self.last_scan = None
        self.apply_settings()

    def apply_settings(self):
        """Rebuild the processing objects after the settings have changed."""
        get = self.config.get
        self.filter = logic.TemperatureFilter(get("ema_alpha"))
        self.alarm = logic.HysteresisAlarm(get("min_case_temperature_c"),
                                           get("max_case_temperature_c"), get("hysteresis_c"))
        self.exposure = logic.ExposureCounter(get("max_case_temperature_c"))
        self.buffer.capacity = get("buffer_capacity")

    def sync(self):
        """Download the kit plan and the temperature range; offline the cached ones are used."""
        if not self.hardware.is_online():
            return {"synced": False, "reason": "offline"}
        try:
            self.config.apply_server_config(self.client.fetch_config())
        except ServerUnavailable as error:
            return {"synced": False, "reason": str(error)}
        self.config.save()
        self.apply_settings()
        return {"synced": True, "planned_uids": self.config.get("planned_uids"),
                "range_c": [self.config.get("min_case_temperature_c"),
                            self.config.get("max_case_temperature_c")]}

    def measure(self):
        """One measurement cycle: filter, alarm, exposure, buffer, status LED."""
        raw_c = self.hardware.read_temperature()
        temperature_c = self.filter.update(raw_c)
        alarm = self.alarm.update(temperature_c)
        exposure = self.exposure.add(temperature_c, self.config.get("sample_interval_s"))
        modules_present = len(self.hardware.read_tags())
        self.buffer.push({"temperature_c": temperature_c,
                          "modules_present": modules_present,
                          "recorded_at": self.clock()})
        self.update_led(alarm)
        return {"raw_c": raw_c, "filtered_c": temperature_c, "alarm": alarm,
                "exposure_degree_minutes": exposure, "buffered": len(self.buffer)}

    def scan(self):
        """Several reading rounds of NFC tags; only stable tags are counted."""
        rounds = [self.hardware.read_tags() for _ in range(self.config.get("scan_rounds"))]
        present = logic.stable_tags(rounds, self.config.get("scan_threshold"))
        result = logic.compare_with_plan(self.config.get("planned_uids"), present)
        result["present"] = present
        self.last_scan = result
        self.update_led(self.alarm.active)
        return result

    def report_return(self):
        """Return check: local result at once, server result when the network is up."""
        local = self.scan()
        temperature_c = self.filter.value if self.filter.value is not None \
            else self.hardware.read_temperature()
        self.pending_return = (local["present"], round(temperature_c, 2))
        return {"local": local, "server": self.send_pending_return()}

    def flush(self):
        """Send buffered readings (aggregated) and a pending return check."""
        if not self.hardware.is_online():
            return {"sent": 0, "buffered": len(self.buffer), "reason": "offline"}
        batch = self.buffer.take(len(self.buffer))
        readings = logic.aggregate(batch, self.config.get("aggregate_group"))
        sent = 0
        try:
            if readings:
                sent = self.client.upload_readings(readings)["accepted"]
        except ServerUnavailable as error:
            self.buffer.items = batch + self.buffer.items
            return {"sent": 0, "buffered": len(self.buffer), "reason": str(error)}
        return {"sent": sent, "from_raw": len(batch), "buffered": len(self.buffer),
                "return": self.send_pending_return()}

    def send_pending_return(self):
        """Send the stored return check; it stays pending while the server is unreachable."""
        if self.pending_return is None:
            return None
        if not self.hardware.is_online():
            return {"pending": True, "reason": "offline"}
        uids, temperature_c = self.pending_return
        try:
            result = self.client.report_return(uids, temperature_c)
        except ServerUnavailable as error:
            return {"pending": True, "reason": str(error)}
        except ServerError as error:
            result = {"error": error.status, "detail": error.detail}
        self.pending_return = None
        return result

    def update_led(self, alarm):
        missing = len(self.last_scan["missing"]) if self.last_scan else 0
        self.hardware.set_led(logic.choose_led(missing, alarm))

    def status(self):
        return {"device_id": self.config.get("device_id"), "kit_id": self.config.get("kit_id"),
                "online": self.hardware.is_online(), "led": self.hardware.led,
                "temperature_c": self.filter.value, "alarm": self.alarm.active,
                "exposure_degree_minutes": round(self.exposure.degree_minutes, 2),
                "buffered": len(self.buffer), "dropped": self.buffer.dropped,
                "pending_return": self.pending_return is not None}
