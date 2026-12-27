"""Tests of the business logic (data processing) of the IoT client."""
import pytest

import logic
from config import ConfigError, DeviceConfig


def test_filter_removes_spike_and_smooths():
    temperature_filter = logic.TemperatureFilter(alpha=0.5)
    values = [temperature_filter.update(v) for v in (20.0, 20.0, 80.0, 20.0)]
    assert values == [20.0, 20.0, 20.0, 20.0]  # single spike 80 °C is ignored
    assert temperature_filter.update(30.0) == 25.0  # median(80, 20, 30) = 30, EMA -> 25
    assert logic.exponential_moving_average(20.0, 30.0, 0.3) == pytest.approx(23.0)


def test_hysteresis_alarm():
    alarm = logic.HysteresisAlarm(min_c=-20, max_c=45, hysteresis_c=2)
    assert alarm.update(46) is True
    assert alarm.update(44) is True    # still inside the hysteresis band
    assert alarm.update(42.9) is False
    assert alarm.update(-21) is True


def test_exposure_in_degree_minutes():
    counter = logic.ExposureCounter(max_c=45)
    counter.add(50, 60)                 # 5 °C above for 1 minute
    assert counter.add(47, 120) == 9.0  # + 2 °C for 2 minutes


def test_stable_tags_and_plan_comparison():
    rounds = [["A", "B"], ["A"], ["A", "B", "X"]]
    assert logic.stable_tags(rounds, threshold=2) == ["A", "B"]
    result = logic.compare_with_plan(["A", "B", "C"], ["A", "B", "X"])
    assert result == {"missing": ["C"], "unknown": ["X"], "completeness_percent": 66.7}
    assert logic.compare_with_plan([], [])["completeness_percent"] == 100.0


def test_led_choice():
    assert logic.choose_led(1, False) == logic.LED_RED
    assert logic.choose_led(0, True) == logic.LED_YELLOW
    assert logic.choose_led(0, False) == logic.LED_GREEN


def test_ring_buffer_and_aggregation():
    buffer = logic.ReadingBuffer(capacity=3)
    for i in range(5):
        buffer.push({"temperature_c": 20 + i, "modules_present": 3 - i % 2,
                     "recorded_at": str(i)})
    assert len(buffer) == 3 and buffer.dropped == 2
    groups = logic.aggregate(buffer.take(3), group_size=2)
    assert groups == [{"temperature_c": 22.5, "modules_present": 2, "recorded_at": "3"},
                      {"temperature_c": 24.0, "modules_present": 3, "recorded_at": "4"}]


def test_config_validation(tmp_path):
    config = DeviceConfig(path=str(tmp_path / "config.json"))
    config.set("ema_alpha", "0.5")
    assert config.get("ema_alpha") == 0.5
    with pytest.raises(ConfigError):
        config.set("ema_alpha", "2")
    with pytest.raises(ConfigError):
        config.set("scan_threshold", 5)  # more than scan_rounds = 3
    with pytest.raises(ConfigError):
        config.set("language", "de")
    with pytest.raises(ConfigError):
        config.set("color", "red")
    config.save()
    assert DeviceConfig.load(config.path).get("ema_alpha") == 0.5
    assert config.public_view()["device_token"] == "***"
