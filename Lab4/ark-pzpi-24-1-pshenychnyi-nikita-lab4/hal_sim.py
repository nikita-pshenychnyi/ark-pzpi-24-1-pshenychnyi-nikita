"""Emulated hardware of the case for running the IoT client on a PC."""
import random


class SimulatedHardware:
    """Temperature sensor, NFC reader, status LED and Wi-Fi state of the case."""

    def __init__(self, seed=1):
        self.random = random.Random(seed)
        self.temperature_c = 21.0
        self.noise_c = 0.3
        self.next_spike_c = None
        self.tags = set()
        self.read_probability = 0.85  # a tag is sometimes not read in one round
        self.online = True
        self.led = "off"

    def read_temperature(self):
        """Current temperature with sensor noise; a planned spike is returned once."""
        if self.next_spike_c is not None:
            value, self.next_spike_c = self.next_spike_c, None
            return value
        return round(self.temperature_c + self.random.uniform(-self.noise_c, self.noise_c), 2)

    def read_tags(self):
        """One round of the NFC reader: each tag in the case is read with some probability."""
        return sorted(uid for uid in self.tags if self.random.random() < self.read_probability)

    def set_led(self, colour):
        self.led = colour

    def is_online(self):
        return self.online
