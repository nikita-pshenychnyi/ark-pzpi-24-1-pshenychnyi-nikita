"""Business logic of the IoT client: processing of sensor data on the device.

The module uses only the core language, so it runs both in MicroPython on ESP32
and in CPython (emulation mode and tests).
"""

LED_GREEN = "green"    # kit is complete, temperature is normal
LED_YELLOW = "yellow"  # kit is complete, but the case is overheated or frozen
LED_RED = "red"        # some modules are missing


def exponential_moving_average(previous, value, alpha):
    """Smooth a noisy sensor value: s = alpha * x + (1 - alpha) * s_prev."""
    if previous is None:
        return value
    return alpha * value + (1 - alpha) * previous


def median_of_three(window):
    """Median of the last three raw values; removes single spikes of the sensor."""
    if len(window) < 3:
        return window[-1]
    return sorted(window[-3:])[1]


class TemperatureFilter:
    """Median filter against spikes followed by exponential smoothing."""

    def __init__(self, alpha):
        self.alpha = alpha
        self.window = []
        self.value = None

    def update(self, raw_value):
        """Process a new raw value and return the filtered temperature."""
        self.window.append(raw_value)
        if len(self.window) > 3:
            self.window.pop(0)
        self.value = exponential_moving_average(
            self.value, median_of_three(self.window), self.alpha)
        return round(self.value, 2)


class HysteresisAlarm:
    """Temperature alarm with hysteresis, so it does not flicker near the limit."""

    def __init__(self, min_c, max_c, hysteresis_c):
        self.min_c = min_c
        self.max_c = max_c
        self.hysteresis_c = hysteresis_c
        self.active = False

    def update(self, temperature_c):
        """Turn the alarm on outside [min, max], off only inside [min + h, max - h]."""
        if temperature_c > self.max_c or temperature_c < self.min_c:
            self.active = True
        elif (self.min_c + self.hysteresis_c <= temperature_c
              <= self.max_c - self.hysteresis_c):
            self.active = False
        return self.active


class ExposureCounter:
    """Thermal exposure: degree-minutes spent above the allowed maximum."""

    def __init__(self, max_c):
        self.max_c = max_c
        self.degree_minutes = 0.0

    def add(self, temperature_c, interval_s):
        """Add (t - max) * dt for one measurement interval if the case is overheated."""
        if temperature_c > self.max_c:
            self.degree_minutes += (temperature_c - self.max_c) * interval_s / 60
        return round(self.degree_minutes, 2)


def stable_tags(scan_rounds, threshold):
    """NFC tags read in at least `threshold` of the scan rounds (debouncing of reads)."""
    counts = {}
    for round_uids in scan_rounds:
        for uid in set(round_uids):
            counts[uid] = counts.get(uid, 0) + 1
    return sorted(uid for uid, count in counts.items() if count >= threshold)


def compare_with_plan(planned_uids, present_uids):
    """Missing and unknown tags and completeness in percent (same formula as the server)."""
    present = set(present_uids)
    missing = [uid for uid in planned_uids if uid not in present]
    unknown = sorted(present - set(planned_uids))
    if planned_uids:
        percent = round((len(planned_uids) - len(missing)) / len(planned_uids) * 100, 1)
    else:
        percent = 100.0
    return {"missing": missing, "unknown": unknown, "completeness_percent": percent}


def choose_led(missing_count, alarm_active):
    """Colour of the status LED of the case."""
    if missing_count:
        return LED_RED
    return LED_YELLOW if alarm_active else LED_GREEN


class ReadingBuffer:
    """Ring buffer of readings for work without network; the oldest are dropped when full."""

    def __init__(self, capacity):
        self.capacity = capacity
        self.items = []
        self.dropped = 0

    def push(self, reading):
        if len(self.items) >= self.capacity:
            self.items.pop(0)
            self.dropped += 1
        self.items.append(reading)

    def take(self, count):
        """Remove and return up to `count` oldest readings."""
        batch = self.items[:count]
        self.items = self.items[count:]
        return batch

    def __len__(self):
        return len(self.items)


def aggregate(readings, group_size):
    """Compress readings: mean temperature and minimum module count per group."""
    result = []
    for start in range(0, len(readings), group_size):
        group = readings[start:start + group_size]
        mean_c = sum(r["temperature_c"] for r in group) / len(group)
        result.append({
            "temperature_c": round(mean_c, 2),
            "modules_present": min(r["modules_present"] for r in group),
            "recorded_at": group[-1]["recorded_at"],
        })
    return result
